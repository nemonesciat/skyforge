// ---------- the 3D world view ----------
// One place the way the game lays it out (every thing's mesh at its position, turn and scale, textured from the
// game's archives), and the hands to change it, with the Workshop's controls: right-drag to look, WASD to fly,
// click to select (Shift or Ctrl adds or takes away), drag anywhere for a box, the handles to move and turn one thing or
// several.
// Game units, Z up. It knows nothing of the server: app.js hands it things and listens for what the user did (W.on*).
const T = THREE;
const W = {scene: null, cam: null, ren: null, group: null, models: {}, mats: {}, tex: {}, yaw: 0, pitch: -0.3,
           keys: {}, byKey: new Map(), cell: null, token: 0, sel: [], gizmo: null, pivot: null, mode: 'translate',
           placing: null, show: {markers: false, removed: false}, hidden: new Set(), mouse: null, sprint: null,
           onSelect: () => {}, onMove: () => {}, onPlace: () => {}, onContext: () => {}, onOpen: () => {}};

// (priority: 'low' for what a cell draws, so the page's own requests (a Place, an Undo) are handed a connection first)
function api(path, priority){
  return fetch(path, priority ? {priority} : undefined).then(r => { if (!r.ok) throw new Error(path + ' ' + r.status); return r.json(); });
}

// ---------- what the view asks the server for (meshes, textures, people) ----------
// The browser opens only 6 connections to Skyforge, and a cell's hundreds of meshes once filled them in order, so a
// Place, an Undo or the cell asked again waited behind the whole cell (10.7 s in Castle Volkihar's hall, a minute in a
// big load order). Now they're asked for at low priority, 48 at a time (the browser keeps the next ones ready, so the
// page's own work never slows them), and the browser gives a free connection to anything of higher priority first:
// the page's requests, and what was just placed (urgent), which also goes to the front of what isn't asked yet.
// Textures come after every mesh still waiting (later): a cell's people's meshes, asked once their parts are known,
// once waited behind 318 textures in Castle Volkihar's hall.
const AQ = {active: 0, max: 48, urgent: [], waiting: [], later: [], byId: new Map()};
function aqNext(){
  while (AQ.active < AQ.max && (AQ.urgent.length || AQ.waiting.length || AQ.later.length)){
    const j = AQ.urgent.length ? AQ.urgent.shift() : AQ.waiting.length ? AQ.waiting.shift() : AQ.later.shift();
    AQ.byId.delete(j.id); AQ.active++;
    Promise.resolve().then(() => j.run(j.urgent ? 'high' : 'low')).then(j.done, j.fail).finally(() => { AQ.active--; aqNext(); });
  }
}
function asset(id, run, urgent, later){
  return new Promise((done, fail) => {
    const j = {id, run, done, fail, urgent: !!urgent}; AQ.byId.set(id, j);
    (urgent ? AQ.urgent : later ? AQ.later : AQ.waiting).push(j); aqNext();
  });
}
// (asked for again by something just placed: if it isn't asked yet, it goes to the front, asked at high priority)
function hurry(id){
  const j = AQ.byId.get(id); if (!j || j.urgent) return;
  for (const q of [AQ.waiting, AQ.later]){ const i = q.indexOf(j); if (i >= 0){ q.splice(i, 1); j.urgent = true; AQ.urgent.push(j); return; } }
}

// ---------- textures (the same file is fetched once) ----------
// (which way a normal map's green points in three's frame: the game's maps are drawn for its UVs as the meshes carry
// them, uploaded unflipped here; checked against a carved wall lit from one side)
const NM_Y = 1, NM_MOST = 512;
// (read with fetch so it can be asked at low priority: three's DDSLoader.load can't be told, its parse is used)
function ddsTexture(buf){
  const d = new T.DDSLoader().parse(buf, true);
  if (d.isCubemap) return null;
  const tex = new T.CompressedTexture();
  tex.image = {width: d.width, height: d.height};
  tex.mipmaps = d.mipmaps;
  if (d.mipmapCount === 1) tex.minFilter = T.LinearFilter;
  tex.format = d.format;
  tex.needsUpdate = true;
  return tex;
}
// (most: at most so many across: a normal map at 512, a quarter of the memory of the diffuse's 1024; Nightcaller
// Temple's 3,569 things grew the page by 167 MB with them at full size)
function texture(path, urgent, most){
  const key = most ? path + '|' + most : path;
  if (W.tex[key]){ if (urgent) hurry('t:' + key); return W.tex[key]; }
  W.tex[key] = asset('t:' + key, priority => fetch('/api/file?path=' + encodeURIComponent(path) + (most ? '&max=' + most : '') + (W.plainTex ? '&plain=1' : '') + (W.fresh ? '&r=' + W.fresh : ''), {priority})
    .then(r => r.ok ? r.arrayBuffer() : null).then(buf => {
      const tex = buf && ddsTexture(buf);
      if (!tex) return null;
      // a DDS whose mip chain stops early draws black in WebGL: keep only the top level then
      const full = Math.floor(Math.log2(Math.max(tex.image.width || 1, tex.image.height || 1))) + 1;
      if (!tex.mipmaps || tex.mipmaps.length < full){ tex.minFilter = T.LinearFilter; tex.generateMipmaps = false; if (tex.mipmaps) tex.mipmaps = tex.mipmaps.slice(0, 1); }
      tex.wrapS = tex.wrapT = T.RepeatWrapping;
      return tex;
    }).catch(() => null), urgent, true);
  return W.tex[key];
}

// (tint: [r, g, b] the texture is multiplied by, as the game's hair shader does with a person's hair colour)
// (urgent: for something just placed: its pictures go before the rest)
// (decal: drawn in front of the surface it lies on, as the game's decal shapes; at: the alpha test's threshold, 0..1)
// (nrm: its normal map (the texture set's x_n.dds): drawn lit per pixel with it, so carving and cracks take the light
// as in the game; without it they looked painted on (the owner, 7 Dec 2026). W.bump false: never, as before)
function material(tex, alpha, double, shaded, glow, tint, urgent, decal, at, nrm){
  if (nrm && (!tex || W.bump === false)) nrm = null;
  const k = tex + '|' + alpha + '|' + double + (shaded ? (shaded === 'a' ? '|ca' : '|c') : '') + (glow ? '|g' + glow : '') + (tint ? '|t' + tint.join(',') : '') + (decal ? '|d' : '') + (at ? '|at' + at : '') + (nrm ? '|n' + nrm : '');
  if (!tex && alpha === 'skin') return W.mats[k] = W.mats[k] || new T.MeshLambertMaterial({color: 0xc8a888});
  // (a shape drawn by the game's water shader (nif.py: Whiterun's canals and pools): see-through water, as the cells' own)
  if (alpha === 'water') return W.mats[k] = W.mats[k] || new T.MeshLambertMaterial({color: 0x335a6c, transparent: true,
    opacity: 0.8, depthWrite: false, side: T.DoubleSide});
  if (urgent){ if (tex) texture(tex, true); if (glow) texture(glow, true); }
  if (W.mats[k]) return W.mats[k];
  if (alpha === 'fx' || alpha === 'fx:mix'){
    // (an effect as the game blends it: light rays and glows as a soft added light; mist and smoke ('fx:mix', its
    // alpha property says so) see-through over what's behind. shaded 'a': colours with each corner's alpha, which
    // fades a mist card's edges out; without it its cards stacked into a solid grey sheet)
    const mix = alpha === 'fx:mix';
    const m = new T.MeshBasicMaterial({color: 0xffffff, transparent: true, opacity: mix ? 0.5 : 0.22, depthWrite: false,
                                       blending: mix ? T.NormalBlending : T.AdditiveBlending, side: T.DoubleSide,
                                       vertexColors: !!shaded});
    if (shaded === 'a') m.vertexAlphas = true;
    if (tex) m.userData.ready = texture(tex).then(t => { if (t){ m.map = t; m.needsUpdate = true; } });
    m.userData.fx = true;
    return W.mats[k] = m;
  }
  // plain sand colour until the texture arrives (and for the few shapes that have none)
  // (with a normal map: Phong, lit per pixel, a faint sheen; three's Lambert (r128) lights only the corners and takes
  // no normal map. The map's green points down the picture, as the game's (DirectX) maps do: NM_Y)
  const side = double || alpha === 'blend' ? T.DoubleSide : T.FrontSide;
  const m = nrm ? new T.MeshPhongMaterial({color: 0xb8a888, side, specular: 0x0c0c0c, shininess: 18})
                : new T.MeshLambertMaterial({color: 0xb8a888, side});
  if (nrm){
    if (urgent) texture(nrm, true, NM_MOST);
    m.normalScale = new T.Vector2(1, NM_Y);
    texture(nrm, false, NM_MOST).then(t => { if (t){ m.normalMap = t; m.needsUpdate = true; } });
  }
  if (shaded) m.vertexColors = true;          // (the shade baked into a model's corners: the game multiplies by it)
  if (shaded === 'a') m.vertexAlphas = true;  // (each corner's alpha: an overlay of dirt or moss fades out where it ends)
  if (alpha === 'test') m.alphaTest = at || 0.5;
  if (decal){ m.polygonOffset = true; m.polygonOffsetFactor = -1; m.polygonOffsetUnits = -4; }
  if (alpha === 'blend'){ m.transparent = true; m.depthWrite = false; if (!tex) m.opacity = 0.25; }
  // (ready: when its picture is on it, and tex: which, for the shelf's pictures: shelf.js hurries and waits for it)
  if (tex) m.userData.tex = tex;
  if (tex) m.userData.ready = texture(tex).then(t => { if (t){ m.map = t; if (tint) m.color.setRGB(tint[0], tint[1], tint[2]); else m.color.set(0xffffff); m.needsUpdate = true; } });
  if (glow){                                  // (lit by its glow picture as the game lights it: brighter at night, nightview.js)
    m.emissiveIntensity = W.glowLevel || 0.35; (W.glowMats = W.glowMats || []).push(m);
    texture(glow).then(t => { if (t){ m.emissiveMap = t; m.emissive.set(0xffffff); m.needsUpdate = true; } });
  }
  return W.mats[k] = m;
}

// ---------- meshes: built once per file, shared by every thing that uses it ----------
// (tex: a texture to use instead of the mesh's own, for a race's skin)
// (a request that fails is asked again, and if it never gets through it isn't remembered: that piece isn't left invisible for good)
function askMesh(path, tries, urgent, pose){
  // (&f: the mesh reply's form; raised when what the server sends changes, so the browser's 10-minute copies of the
  // old one aren't used: 2 = no NaN / Infinity, 1 Dec 2026, when a NaN in a mesh hid Whiterun's guard house;
  // 4 = overlays' corner alphas, decals and alpha thresholds, 6 Dec 2026; 5 = normal maps (nm), 7 Dec 2026;
  // 9 = the editor's marker boxes left out of models with shapes of their own, 12 Dec 2026)
  // (pose: a placed character's key @ its saved ragdoll pose's version: its skinned shapes bent to that pose)
  return asset('m:' + path + (pose ? '@' + pose : ''), priority => api('/api/mesh?v=' + encodeURIComponent(W.ver || '') + '&f=9' + (W.fresh ? '&r=' + W.fresh : '') + '&path=' + encodeURIComponent(path) + (pose ? '&pose=' + encodeURIComponent(pose) : ''), priority), urgent).catch(e => {
    if (tries <= 1) throw e;
    return new Promise(r => setTimeout(r, 400)).then(() => askMesh(path, tries - 1, urgent, pose));
  });
}

// (hair: a person's hair colour, for the shapes the mesh marks as hair (s.hair: the colour baked into it))
// (urgent: for something just placed: asked for before what the cell is still drawing)
function model(path, tex, hair, urgent, pose){
  const key = path + (tex ? '|' + tex : '') + (hair ? '|h' + hair.join(',') : '') + (pose ? '|p' + pose : '');
  if (W.models[key] && urgent) hurry('m:' + path + (pose ? '@' + pose : ''));
  if (!W.models[key]) W.models[key] = askMesh(path, 4, urgent, pose).then(d => {
    const parts = [];
    for (const s of d.shapes || []){
      if (tex) s.tex = tex;
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(s.p, 3));
      if (s.uv.length === s.p.length / 3 * 2) g.setAttribute('uv', new T.Float32BufferAttribute(s.uv, 2));
      let shaded = !!(s.c && s.c.length === s.p.length);
      if (s.a && s.a.length === s.p.length / 3){
        // (an effect's or an overlay's corners fade: colour and alpha together, white where it has no colours of its own)
        const rgba = new Float32Array(s.a.length * 4);
        for (let k = 0; k < s.a.length; k++){
          for (let j = 0; j < 3; j++) rgba[4 * k + j] = shaded ? s.c[3 * k + j] : 1;
          rgba[4 * k + 3] = s.a[k];
        }
        g.setAttribute('color', new T.BufferAttribute(rgba, 4));
        shaded = 'a';
      } else if (shaded) g.setAttribute('color', new T.Float32BufferAttribute(s.c, 3));
      if (s.alpha === 'fx' && s.fxb === 'mix') s.alpha = 'fx:mix';
      if (s.uvs) g.userData.uvs = s.uvs;           // (its texture's scroll, texture widths a second: animfx.js)
      g.setIndex(s.i);
      if (s.k != null) g.userData.k = s.k;        // (its place among the model's shapes: alternate textures name it so)
      g.computeVertexNormals();
      g.computeBoundingBox();
      parts.push([g, material(s.tex, s.alpha, s.double, shaded, s.glow, s.hair ? hair || s.hair : null, urgent, s.decal, s.at, s.nm), s.alpha === 'blend' || s.alpha === 'fx' || s.alpha === 'fx:mix' || s.alpha === 'water']);
    }
    return parts;
  }).catch(() => { delete W.models[key]; return []; });
  return W.models[key];
}

// a character or creature: every part of it (body, head, hair, apparel...), and how much bigger or smaller it is
// (the face's hair, brows and beard tinted with their hair colour; ACTOR_LOOKS: whose face each one wears)
const ACTOR_Q = {}, ACTOR_LOOKS = {};
async function actorModel(bkey, urgent, pose){
  // (pose: a placed character with a saved ragdoll pose (its key @ the pose's version): its own parts, bent to it)
  const qk = pose ? bkey + '@' + pose : bkey;
  if (ACTOR_Q[qk] && urgent) hurry('a:' + bkey);
  if (!ACTOR_Q[qk]) ACTOR_Q[qk] = asset('a:' + bkey, priority => api('/api/actor?key=' + encodeURIComponent(bkey), priority), urgent).then(async d => {
    ACTOR_LOOKS[qk] = d.looks || bkey;
    const lists = await Promise.all((d.parts || []).map(p => model(p.model, p.tex, p.face ? d.hair : null, urgent, pose)));
    return {parts: lists.flat(), scale: d.scale || 1};
  }).catch(() => ({parts: [], scale: 1}));
  return ACTOR_Q[qk];
}
// a character's looks changed (its hair colour): everyone drawn with that face is drawn again
function redrawActors(key){
  const hit = Object.keys(ACTOR_Q).filter(k => k === key || k.split('@')[0] === key || ACTOR_LOOKS[k] === key);
  for (const k of hit) delete ACTOR_Q[k];
  if (!hit.length) return;
  const keys = W.sel.map(x => x.userData.thing.key);
  for (const g of [...W.byKey.values()]){
    const t = g.userData.thing;
    if (!(t.actor || A_ACTORS.has(t.type)) || !hit.includes(t.bkey || t.key)) continue;
    if (keys.includes(t.key) && W.gizmo && W.gizmo.detach) W.gizmo.detach();   // (not left on a group taken out of the scene)
    W.group.remove(g); W.byKey.delete(t.key);
    addThing(t, W.token).then(() => { if (keys.includes(t.key)) select(keys); });
  }
}
// what stands in for a thing with nothing to draw: a post as tall as a person, so it can still be found and moved
const STANDIN = new T.CylinderGeometry(14, 14, 128, 10).rotateX(Math.PI / 2).translate(0, 0, 64);
const STANDIN_MAT = new T.MeshLambertMaterial({color: 0x7fa7d6, transparent: true, opacity: 0.55});
// a light with nothing of its own to draw: a small glowing bulb (the game shows nothing there, only its light)
const BULB = new T.SphereGeometry(7, 10, 8);
// a SpeedTree tree: two crossed planes with the picture the game shows of it from afar
const TREE_STANDIN = {};
function treeParts(tr){
  const k = tr.tex + '|' + tr.w + '|' + tr.h;
  if (!TREE_STANDIN[k]){
    const a = new T.PlaneGeometry(tr.w, tr.h).rotateX(Math.PI / 2).translate(0, 0, tr.h / 2);
    const b = a.clone().rotateZ(Math.PI / 2);
    for (const g of [a, b]) g.computeBoundingBox();
    const m = tr.tex ? material(tr.tex, 'test', true) : new T.MeshLambertMaterial({color: 0x6f7a4a, side: T.DoubleSide});
    TREE_STANDIN[k] = [[a, m, false], [b, m, false]];
  }
  return TREE_STANDIN[k];
}
async function thingParts(t, urgent){
  if (t.tree) return {parts: treeParts(t.tree), scale: 1};
  if (t.type === 'LIGH' && !t.model){
    const c = t.light ? t.light.color : [255, 230, 180];
    return {parts: [[BULB, new T.MeshBasicMaterial({color: new T.Color(c[0] / 255, c[1] / 255, c[2] / 255)}), false]], scale: 1};
  }
  if (t.box) return {parts: boxParts(t.box), scale: 1};
  if (t.actor || A_ACTORS.has(t.type)){
    const a = await actorModel(t.bkey || t.key, urgent, t.ragdoll ? t.key + '@' + t.ragdoll : null);
    return {parts: a.parts.length ? a.parts : [[STANDIN, STANDIN_MAT, false]], scale: a.scale};
  }
  const parts = await model(t.model, null, null, urgent);
  return {parts: t.alt ? altParts(parts, t.alt) : parts, scale: 1};
}
// a record's Alternate Textures (MODS) as the game draws them: the named shapes with another texture set's pictures
// (a look's buildings: looks.py). t.alt: [[shape place, diffuse, normal map]]
W.altMats = W.altMats || {};
function altParts(parts, alt){
  return parts.map(p => {
    const a = alt.find(x => x[0] === p[0].userData.k);
    if (!a || !p[1]) return p;
    const key = p[1].uuid + '|' + a[1];
    let c = W.altMats[key];
    if (!c){
      c = W.altMats[key] = p[1].clone();
      c.map = null; c.normalMap = null; c.color.set(0xb8a888);
      c.userData = Object.assign({}, p[1].userData, {tex: a[1]});
      c.userData.ready = texture(a[1]).then(t => { if (t){ c.map = t; c.color.set(0xffffff); c.needsUpdate = true; } });
      if (a[2] && c.isMeshPhongMaterial) texture(a[2], false, NM_MOST).then(t => { if (t){ c.normalMap = t; c.needsUpdate = true; } });
    }
    return [p[0], c].concat(p.slice(2));
  });
}
// a marker with no mesh, as the Creation Kit draws it: its primitive (XPRM half sizes; sphere: b[0] is the radius),
// see-through in its own colour (trigger boxes, collision, sound volumes)
const BOX_PARTS = {};
function boxParts(bx){
  const k = bx.b.join() + '|' + bx.shape + '|' + bx.color.join();
  if (!BOX_PARTS[k]){
    const b = bx.b.map(v => Math.max(1, Math.abs(v)));
    const geo = bx.shape === 2 ? new T.SphereGeometry(b[0], 16, 12) : new T.BoxGeometry(b[0] * 2, b[1] * 2, b[2] * 2);
    geo.computeBoundingBox();
    const mat = new T.MeshBasicMaterial({color: new T.Color(bx.color[0], bx.color[1], bx.color[2]), transparent: true,
      opacity: 0.22, depthWrite: false, side: T.FrontSide});    // (from inside one, the view and clicks go through it)
    BOX_PARTS[k] = [[geo, mat, true]];
  }
  return BOX_PARTS[k];
}
// (a see-through post shown at once for something just placed, until its own meshes are in)
function standinMesh(){ const m = new T.Mesh(STANDIN, STANDIN_MAT); m.userData.standin = true; return m; }
const A_ACTORS = new Set(['NPC_', 'CREA']);

// how far a model's underside is below its origin, so it can be stood on a surface
async function modelLift(path, item){
  if (item && A_ACTORS.has(item.type)) return 0;          // (characters and creatures: feet at 0)
  const parts = await model(path), b = new T.Box3();
  for (const [g] of parts) b.union(g.boundingBox);
  return b.isEmpty() ? 0 : -b.min.z;
}

// ---------- scene ----------
// the Render Window's renderer when the browser can't give WebGL: a blank canvas with the calls the page makes
function noGLRenderer(){
  const c = document.createElement('canvas'), none = () => {};
  return {domElement: c, render: none, setSize: (w, h) => { c.style.width = w + 'px'; c.style.height = h + 'px'; },
    setPixelRatio: none, setClearColor: none, getPixelRatio: () => 1, dispose: none, compile: none,
    info: {render: {calls: 0, triangles: 0}, memory: {}}, capabilities: {}, shadowMap: {}, outputEncoding: 0};
}
function noGLNote(){
  const box = W.box; if (!box || box.querySelector('.nogl')) return;
  const el = document.createElement('div');
  el.className = 'nogl';
  el.style.cssText = 'position:absolute;left:50%;bottom:44px;transform:translateX(-50%);width:440px;max-width:90%;padding:12px 14px;' +
    'background:var(--panel,#1b1814);border:1px solid var(--gold,#c9a45c);border-radius:8px;z-index:6;line-height:1.45';
  el.innerHTML = '<b>No 3D view</b><div style="opacity:.8;margin:6px 0 10px">This browser couldn\'t start WebGL, so the Render ' +
    'Window can\'t draw. Everything else works.</div>';
  const b = document.createElement('button');
  b.className = 'btn'; b.textContent = 'How to fix it';
  b.onclick = () => (typeof dialog === 'function' ? dialog({title: 'No 3D view', width: 520, buttons: [['OK', true, true]], body:
    '<p>Skyforge draws places with WebGL, and this browser refused it (' + String(W.noGL).replace(/</g, '&lt;') + ').</p><ul>' +
    '<li>Turn the browser\'s hardware acceleration on (Settings › System / Performance), then restart it.</li>' +
    '<li>Firefox: about:support shows WebGL\'s state; about:config <code>webgl.disabled</code> must be false (or set ' +
    '<code>webgl.force-enabled</code> true for a blocked driver). Chrome / Edge: chrome://gpu.</li>' +
    '<li>Linux: install your graphics driver\'s OpenGL / Mesa packages; under Wine, open the address in a Linux browser ' +
    'rather than one inside Wine, or run Skyforge from its source with skyforge.sh (LINUX.md on its GitHub page).</li>' +
    '<li>Then reload this page.</li></ul>'}) : null);
  el.appendChild(b);
  if (getComputedStyle(box).position === 'static') box.style.position = 'relative';
  box.appendChild(el);
}
function worldInit(box){
  W.box = box;
  // (a browser without WebGL, e.g. hardware acceleration off or a blocked driver: a tester on Linux, 4 Dec 2026. The
  // view's renderer threw at the top of app.js, which stopped there, and every later script failed on KEY_SHEET: the
  // whole page was dead. Now a stand-in that draws nothing, so menus, records and the rest still work; W.noGL says why.)
  try { W.ren = new T.WebGLRenderer({antialias: true}); }
  catch (e){ W.noGL = String(e && e.message || e); W.ren = noGLRenderer(); setTimeout(noGLNote, 0); }
  W.ren.setPixelRatio(window.devicePixelRatio);
  // (no S3TC in this graphics driver (software renderers, some Linux / Wine set-ups): DXT textures would draw black,
  // so the server decodes them too (a tester, 6 Dec 2026: trees, rocks and rugs black, other textures fine))
  try { W.plainTex = !W.noGL && !W.ren.extensions.get('WEBGL_compressed_texture_s3tc'); } catch (e){ W.plainTex = false; }
  W.ren.domElement.tabIndex = 0;              // (so the view can hold the keyboard: WASD while a search box was last used)
  W.ren.domElement.style.outline = 'none';
  box.appendChild(W.ren.domElement);
  W.scene = new T.Scene();
  W.scene.background = new T.Color(typeof thView3d === 'function' ? thView3d() : 0x0e0c0a);
  W.cam = new T.PerspectiveCamera(70, 1, 4, 60000);
  W.cam.up.set(0, 0, 1);
  W.scene.add(new T.HemisphereLight(0xfff1dd, 0x3a3428, 0.85));
  const sun = new T.DirectionalLight(0xffffff, 0.45); sun.position.set(0.4, -0.6, 1); W.scene.add(sun);
  W.lamp = new T.PointLight(0xffe2b0, 0.6, 3000); W.scene.add(W.lamp);
  W.hemi = W.scene.children.find(o => o.isHemisphereLight); W.sun = sun;
  // the game's lights: a fixed handful of point lights, given each moment to the lights nearest the camera (a fixed
  // number, so the shaders never have to be rebuilt; hundreds of live lights would bring the view to a crawl)
  W.pool = [];
  for (let i = 0; i < 12; i++){ const l = new T.PointLight(0xffffff, 0, 1, 2); W.scene.add(l); W.pool.push(l); }
  W.gameLight = true;
  W.outline = new T.Box3Helper(new T.Box3(), 0xf0cd87); W.outline.visible = false; W.scene.add(W.outline);
  W.outlines = [];                                         // (several selected: a box round each, so it shows which)
  W.pivot = new T.Object3D(); W.scene.add(W.pivot);
  W.gizmo = new T.TransformControls(W.cam, W.ren.domElement);
  W.gizmo.uniformScale = true;      // (a placed thing has one size, XSCL: no handles that look like stretching)
  W.gizmo.setSize(0.9);
  W.gizmo.addEventListener('mouseDown', gizmoStart);
  W.gizmo.addEventListener('dragging-changed', e => {
    W.dragging = e.value;
    if (e.value) return;
    // (snapped onto a vertex, an edge or a surface: it stays where it snapped, not landed again)
    const snapped = W.snapLast; if (W.snapEnd) W.snapEnd();
    if (W.cancelled){ W.cancelled = false; return; }
    if (W.mode === 'translate' && W.landAfter && W.dragAxis !== 'Z' && !snapped) landSelected();
    commitSelected(W.mode === 'rotate' ? 'Turn' : W.mode === 'scale' ? 'Scale' : 'Move');
  });
  W.gizmo.addEventListener('objectChange', gizmoFollow);
  W.scene.add(W.gizmo);
  W.boxEl = document.createElement('div');
  W.boxEl.style.cssText = 'position:absolute;border:1px dashed #d2a85a;background:#d2a85a1c;pointer-events:none;display:none;z-index:3';
  box.appendChild(W.boxEl);
  const size = () => { const w = box.clientWidth, h = box.clientHeight; W.ren.setSize(w, h); W.cam.aspect = w / Math.max(1, h); W.cam.updateProjectionMatrix(); };
  new ResizeObserver(size).observe(box); size();
  controls(W.ren.domElement);
  let last = performance.now();
  const frame = now => {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    move(dt);
    W.lamp.position.copy(W.cam.position);
    if (now - (W.lightsAt || 0) > 300){ W.lightsAt = now; assignLights(); }
    if (!W.paused && !W.renderOff) W.ren.render(W.scene, W.cam);   // (resting while the flat map shows, or the Render Window is off)
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
}

function dir(){ return new T.Vector3(Math.cos(W.pitch) * Math.cos(W.yaw), Math.cos(W.pitch) * Math.sin(W.yaw), Math.sin(W.pitch)); }
function look(){ const d = dir(); W.cam.lookAt(W.cam.position.clone().add(d)); return d; }

function move(dt){
  const k = W.keys;
  let speed = (k.shift ? 2400 : 700) * dt * (W.speed || 1);
  if (W.sprint && k[W.sprint]) speed *= 4;
  // (W and S go the way the view looks, up and down too, as the Workshop flies; A and D slide level)
  const f = dir(), r = new T.Vector3(Math.sin(W.yaw), -Math.cos(W.yaw), 0);
  const p = W.cam.position;
  if (k.w) p.addScaledVector(f, speed); if (k.s) p.addScaledVector(f, -speed);
  if (k.d) p.addScaledVector(r, speed); if (k.a) p.addScaledVector(r, -speed);
  if (k.e) p.z += speed; if (k.q) p.z -= speed;
  look();
}

function ray(e){
  const rect = W.ren.domElement.getBoundingClientRect(), r = new T.Raycaster();
  r.setFromCamera({x: (e.clientX - rect.left) / rect.width * 2 - 1, y: -(e.clientY - rect.top) / rect.height * 2 + 1}, W.cam);
  return r;
}

// The floor grid (View › Show › Grid; a tester, 8 Dec 2026: "the grid disappeared ... did I press any hotkey that
// disables grids?": it was only ever drawn in a nearly empty place, with no way to bring it back). 'auto' (the start):
// in a place with fewer than 8 things; 'on': always, on the place's lowest floor; 'off': never. Remembered.
W.gridMode = localStorage.getItem('skyforge-grid') || 'auto';
function gridDraw(){
  if (W.grid){ W.scene.remove(W.grid); W.grid = null; }
  const on = W.gridMode === 'on' || (W.gridMode === 'auto' && W.fewThings);
  if (!on || !W.scene) return;
  const step = typeof SNAPS !== 'undefined' && SNAPS.grid ? SNAPS.gstep : 128;     // (the toolbar's grid size)
  W.grid = new T.GridHelper(4096, Math.min(512, Math.round(4096 / step)), 0x8a6a35, 0x463c2e); W.grid.rotation.x = Math.PI / 2; W.grid.position.z = W.floorZ || 0;
  W.scene.add(W.grid);
}
function gridToggle(){
  W.gridMode = W.grid ? 'off' : 'on';
  localStorage.setItem('skyforge-grid', W.gridMode);
  gridDraw();
  if (typeof toast === 'function') toast(W.grid ? 'Grid shown' : 'Grid hidden', 'ok', 1500);
}

function visibleGroups(except){
  const skip = new Set([].concat(except || []));
  return W.group ? W.group.children.filter(g => g.visible && !skip.has(g)) : [];
}

// (locked kinds can't be clicked in the view: they're picked from the Objects list instead)
// (View › Select only my plugin's things: what the active plugin places or changes, saved ('mine') or not (a state))
function thingMine(t){ return !!(t && (t.mine || t.state === 'new' || t.state === 'moved' || t.state === 'removed')); }
function pickable(except){ return visibleGroups(except).filter(g => !(W.locked && W.locked.has(thingKind(g.userData.thing))) && (!W.mineOnly || thingMine(g.userData.thing))); }
function hitThing(e, except){
  const r = ray(e), lands = W.lands ? [...W.lands] : [];
  const hit = r.intersectObjects(pickable(except).concat(lands), true)[0];
  if (hit && lands.length){
    // (outside: the ground itself, to stand things on or to pick a spot)
    let o = hit.object; while (o && !o.userData.land) o = o.parent;
    if (o) return {group: null, point: hit.point, normal: hit.face ? hit.face.normal.clone().transformDirection(hit.object.matrixWorld) : new T.Vector3(0, 0, 1), floor: true, land: true};
  }
  if (!hit){
    // nothing there: the floor plane of the place (its lowest floor, or 0 in an empty one)
    const at = new T.Vector3();
    if (r.ray.intersectPlane(new T.Plane(new T.Vector3(0, 0, 1), -(W.floorZ || 0)), at) && at.distanceTo(W.cam.position) < 20000)
      return {group: null, point: at, normal: new T.Vector3(0, 0, 1), floor: true};
    return null;
  }
  let o = hit.object; while (o && !o.userData.thing) o = o.parent;
  return {group: o || null, point: hit.point, normal: hit.face ? hit.face.normal.clone().transformDirection(hit.object.matrixWorld) : null};
}

function typing(e){ const t = e.target; return t && (t.tagName === 'INPUT' && t.type !== 'checkbox' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable); }

// which way a key moves the camera: by where it sits on the keyboard, so it works in any layout
function moveKey(e){
  const c = {KeyW: 'w', KeyA: 'a', KeyS: 's', KeyD: 'd', KeyQ: 'q', KeyE: 'e'}[e.code];
  if (c) return c;
  const k = (e.key || '').toLowerCase();
  return k.length === 1 && 'wasdqe'.includes(k) ? k : null;
}

function selCenter(){
  const b = new T.Box3();
  for (const g of W.sel){ g.updateMatrixWorld(true); b.expandByObject(g); }
  if (b.isEmpty()) for (const g of W.sel) b.expandByPoint(g.position);
  return b.getCenter(new T.Vector3());
}

function controls(el){
  let drag = null;
  el.addEventListener('contextmenu', e => e.preventDefault());
  el.addEventListener('auxclick', e => { if (e.button === 1) e.preventDefault(); });
  // (the right button while a handle is dragged puts it back; a second button pressed sends no pointerdown, so: mousedown)
  addEventListener('mousedown', e => { if (e.button === 2 && W.dragging && !W.grabbing){ cancelDrag(); e.preventDefault(); } }, true);
  // (a canvas takes no focus without a tabindex: el.focus() did nothing, so a Position box or search box clicked
  // earlier kept the keys, and Delete edited that box instead of removing the thing: 22 Nov 2026, "pressed delete 10
  // times and it did nothing")
  if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
  el.style.outline = 'none';
  el.addEventListener('pointerdown', e => {
    const a = document.activeElement;
    if (a && a !== el && a !== document.body && a.blur) a.blur();
    el.focus({preventScroll: true});
    if (e.button === 1) e.preventDefault();
    if (e.button === 0 && (W.dragging || W.gizmo.axis)) return;           // using the handles
    if (e.button === 0 && !e.altKey && W.tool && W.tool.down(e)){          // a tool working on the ground (the Ground brush)
      drag = {b: 0, tool: true, x: e.clientX, y: e.clientY, moved: 0};
      try { el.setPointerCapture(e.pointerId); } catch (err) {}
      return;
    }
    drag = {b: e.button, x: e.clientX, y: e.clientY, x0: e.clientX, y0: e.clientY, moved: 0, alt: e.altKey, shift: e.shiftKey, ctrl: e.ctrlKey || e.metaKey};
    if (e.button === 1 && W.blenderMouse && W.blenderMouse() && !e.shiftKey){
      // (Blender's mouse, chosen in the View tab: the middle button circles what's selected, else what's under it;
      // with Ctrl it moves in and out; with Shift it slides, as the middle button always does otherwise)
      drag.orbit = !(e.ctrlKey || e.metaKey);
      drag.dolly = !drag.orbit;
      const h = W.sel.length ? null : (hitThing(e) || {}).point;
      // (what's under the mouse only when it's near: pointing at the far hills circled a spot 80,000 away)
      drag.pivot = W.sel.length ? selCenter() : h && h.distanceTo(W.cam.position) < 6000 ? h : W.cam.position.clone().addScaledVector(dir(), 800);
      drag.dist = W.cam.position.distanceTo(drag.pivot);
    } else if (e.button === 0 && e.altKey){
      drag.pivot = W.sel.length ? selCenter() : (hitThing(e) || {}).point || W.cam.position.clone().addScaledVector(dir(), 600);
      drag.dist = W.cam.position.distanceTo(drag.pivot);
    } else if (e.button === 0 && !W.placing){
      const h = hitThing(e);
      drag.hit = h && h.group;
      // A drag from anywhere draws a box to select with: outside there's hardly any empty space (in a town the ground
      // itself is road and pavement, which are things), and dragging a thing by its body never did anything.
      drag.box = true;
    }
    try { el.setPointerCapture(e.pointerId); } catch (err) {}
  });
  el.addEventListener('pointermove', e => {
    W.mouse = {clientX: e.clientX, clientY: e.clientY};
    if (W.placing) placeGhost(e);
    if (W.tool && W.tool.hover) W.tool.hover(e, !!(drag && drag.tool));
    if (drag && drag.tool){ W.tool.move(e); return; }
    if (!drag || W.dragging) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
    if (drag.b === 2){                                                  // right-drag: look around
      W.yaw -= dx * 0.005 * (W.look || 1); W.pitch = Math.max(-1.55, Math.min(1.55, W.pitch - dy * 0.005 * (W.look || 1) * (W.invertY ? -1 : 1)));
    } else if (drag.b === 1 && drag.dolly){                             // Blender's Ctrl+middle-drag: in and out
      const step = Math.max(8, drag.dist * 0.01);
      drag.dist = Math.max(16, drag.dist + dy * step);
      W.cam.position.copy(drag.pivot).addScaledVector(dir(), -drag.dist);
    } else if (drag.b === 1 && drag.orbit){                             // Blender's middle-drag: circle
      W.yaw -= dx * 0.005 * (W.look || 1); W.pitch = Math.max(-1.5, Math.min(1.5, W.pitch - dy * 0.005 * (W.look || 1) * (W.invertY ? -1 : 1)));
      W.cam.position.copy(drag.pivot).addScaledVector(dir(), -drag.dist);
    } else if (drag.b === 1){                                           // middle-drag: slide
      const s = (W.keys.shift ? 6 : 2), r = new T.Vector3(Math.sin(W.yaw), -Math.cos(W.yaw), 0), u = new T.Vector3().crossVectors(r, dir());
      W.cam.position.addScaledVector(r, -dx * s).addScaledVector(u, dy * s);
    } else if (drag.pivot){                                             // Alt+drag: circle what's selected
      W.yaw -= dx * 0.005 * (W.look || 1); W.pitch = Math.max(-1.5, Math.min(1.5, W.pitch - dy * 0.005 * (W.look || 1) * (W.invertY ? -1 : 1)));
      W.cam.position.copy(drag.pivot).addScaledVector(dir(), -drag.dist);
    } else if (drag.box && (drag.boxed || boxBig(drag, e))){
      drag.boxed = true;
      const r = W.box.getBoundingClientRect(), x = Math.min(drag.x0, e.clientX) - r.left, y = Math.min(drag.y0, e.clientY) - r.top;
      Object.assign(W.boxEl.style, {display: 'block', left: x + 'px', top: y + 'px', width: Math.abs(e.clientX - drag.x0) + 'px', height: Math.abs(e.clientY - drag.y0) + 'px'});
    }
  });
  el.addEventListener('pointerup', e => {
    const d = drag; drag = null;
    W.boxEl.style.display = 'none';
    if (!d) return;
    if (d.tool){ if (W.tool) W.tool.up(e); return; }
    if (d.b === 2 && d.moved <= 10){                      // (a right-click that wanders a little is still a click, not a look)
      if (W.placing) return stopPlacing();
      const h = hitThing(e);
      const key = h && h.group ? h.group.userData.thing.key : null;
      // (Shift or Ctrl: what's selected stays, and this one joins it)
      if (key && !W.sel.some(g => g.userData.thing.key === key)) select(d.shift || d.ctrl ? W.sel.map(g => g.userData.thing.key).concat(key) : [key]);
      return W.onContext(e, key, h && h.point);
    }
    if (d.b !== 0 || d.pivot) return;
    if (d.box && d.boxed) return boxSelect(d.x0, d.y0, e.clientX, e.clientY, d.ctrl ? 'take' : d.shift ? 'add' : '');
    if (d.moved > 12) return;                             // (a drag that wasn't a box: nothing; a hand that shook is still a click)
    if (W.placing) return placeAt(e);
    const key = d.hit ? d.hit.userData.thing.key : null;
    if ((d.shift || d.ctrl) && key){                      // Shift+click, Ctrl+click: this one joins what's selected, or leaves it
      const keys = W.sel.map(g => g.userData.thing.key);
      select(keys.includes(key) ? keys.filter(k => k !== key) : keys.concat(key));
    } else if (!d.shift && !d.ctrl) select(key ? [key] : []);
  });
  // (the button let go outside the window: no box left hanging)
  el.addEventListener('pointercancel', () => { drag = null; W.boxEl.style.display = 'none'; });
  el.addEventListener('dblclick', e => { const h = hitThing(e); if (h && h.group) W.onOpen(h.group.userData.thing.key); });
  el.addEventListener('wheel', e => {
    e.preventDefault();
    if (W.placing) return placeWheel(e);                                // (placing: the wheel works on what's being placed)
    // (the right button held, looking round: the wheel sets how fast the camera flies, as the free camera's does (a
    // tester, 11 Dec 2026: "the ability to tune camera speed on View Camera like Free Camera"); the same speed as
    // Preferences › Camera speed, kept)
    // (Preferences › Right + wheel: 'move' keeps the wheel flying the camera as before; a tester, 12 Dec 2026:
    // "i'm used to right click scroll to look at the object")
    if (drag && drag.b === 2 && (e.buttons & 2) && !(typeof HP !== 'undefined' && HP.rwheel === 'move')){
      drag.moved += 100;                                                // (letting go is no longer a right-click: no menu)
      const up = e.deltaY < 0, v = W.speed || 1;
      W.speed = Math.max(0.05, Math.min(8, Math.round((up ? v * 1.25 : v / 1.25) * 100) / 100));
      if (typeof HP !== 'undefined'){ HP.speed = W.speed; hpSave(); }
      if (typeof viewHint === 'function') viewHint('Camera speed ' + W.speed + '× · the wheel while the right button is held (Preferences › Right + wheel)', 1500);
      return;
    }
    W.cam.position.addScaledVector(dir(), -Math.sign(e.deltaY) * (W.keys.shift ? 800 : 200) * (W.speed || 1) * (W.zoom || 1));
  }, {passive: false});
  addEventListener('keydown', e => {                                    // (heard first: Esc while a handle is dragged puts it back)
    if (e.key === 'Escape' && W.dragging && !W.grabbing){ cancelDrag(); e.preventDefault(); e.stopImmediatePropagation(); }   // (G/R's own: grab.js)
  }, true);
  addEventListener('keydown', e => {                                    // (heard first: R turns the piece, not the tool)
    if (W.placing && !typing(e) && W.box.offsetParent && placeKey(e)){ e.preventDefault(); e.stopPropagation(); }
  }, true);
  // things dragged in from the Place panel land where they're dropped
  el.addEventListener('dragover', e => { if (e.dataTransfer.types.includes('text/x-folab')) e.preventDefault(); });
  el.addEventListener('drop', async e => {
    const key = e.dataTransfer.getData('text/x-folab'); if (!key) return;
    e.preventDefault(); el.focus();
    W.onDropItem(key, e);
  });
  addEventListener('keydown', e => {
    if (typing(e) || !W.box.offsetParent) return;
    const mv = moveKey(e);
    // (E over a handle or while moving a thing is Snap to edges (snap.js), not flying up: a tester, 8 Dec 2026)
    const onHandle = W.sel.length && (W.dragging || W.grabbing || (W.gizmo && W.gizmo.axis));
    if (mv === 'e' && onHandle){ W.keys.e = false; return; }
    if (mv && !e.ctrlKey && !e.altKey && !e.metaKey){
      // a move key tapped twice and held: sprint until it's let go
      if (!e.repeat && !W.keys[mv] && performance.now() - ((W.upAt || {})[mv] || 0) < 320) W.sprint = mv;
      W.keys[mv] = true; e.preventDefault();
    }
    if (e.key === 'Shift') W.keys.shift = true;
    if (e.key === 'Escape') W.keys = {};
  });
  // letting go of a key always stops it (heard first, before anything else can swallow it)
  addEventListener('keyup', e => {
    const mv = moveKey(e);
    if (mv){ W.keys[mv] = false; if (W.sprint === mv) W.sprint = null; (W.upAt = W.upAt || {})[mv] = performance.now(); }
    if (e.key === 'Shift') W.keys.shift = false;
    if (e.key === 'Meta' || e.key === 'OS') W.keys = {};
  }, true);
  const stop = () => { W.keys = {}; W.sprint = null; };
  addEventListener('blur', stop);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  addEventListener('mousemove', e => { if (W.keys.shift && !e.shiftKey) W.keys.shift = false; }, true);
}

// a point's place on the screen: the usual camera's, or in the Terrain view the pane's (pane 'plan' or 'persp'; left
// out: the pane under the last mouse position). {x, y, behind}
function screenOf(p, pane){
  if (typeof TERRV !== 'undefined' && TERRV.on && TERRV.cam) return tvScreenOf(p, pane);
  const v = p.clone().project(W.cam), r = W.ren.domElement.getBoundingClientRect();
  return {x: r.left + (v.x + 1) / 2 * r.width, y: r.top + (1 - v.y) / 2 * r.height, behind: v.z > 1};
}
// a drag is a box once it's 5 pixels each way (less is a click with a shaky hand)
function boxBig(d, e){ return Math.abs(e.clientX - d.x0) >= 5 && Math.abs(e.clientY - d.y0) >= 5; }

// Everything whose middle is inside the box and that can be seen from here: not what's hidden, locked against clicks,
// or behind something (outside, a box drawn along a street would otherwise take the whole town behind the houses).
// how: '' these and nothing else, 'add' these as well (Shift), 'take' these out of what's selected (Ctrl).
function boxSelect(x0, y0, x1, y1, how){
  const r = W.ren.domElement.getBoundingClientRect();
  const lo = [Math.min(x0, x1), Math.min(y0, y1)], hi = [Math.max(x0, x1), Math.max(y0, y1)];
  const cand = [], can = new Set(pickable());
  // (in the Terrain view: the pane the box was drawn in; its plan looks straight down)
  const pane = typeof TERRV !== 'undefined' && TERRV.on ? tvPaneAt(x0) : null, flat = pane === 'plan';
  // (every thing's box, worked out once: what's in the rectangle, and what may stand in front of it)
  const all = visibleGroups().map(g => { const b = new T.Box3().setFromObject(g); return {g, b, empty: b.isEmpty()}; });
  for (const o of W.lands || []) all.push({g: o, b: new T.Box3().setFromObject(o), land: true});
  for (const o of all){
    if (o.land || !can.has(o.g)) continue;
    const c = o.empty ? o.g.position.clone() : o.b.getCenter(new T.Vector3());
    const sc = screenOf(c, pane);
    if (sc.behind) continue;                                      // behind the camera
    const sx = sc.x, sy = sc.y;
    if (sx >= lo[0] && sx <= hi[0] && sy >= lo[1] && sy <= hi[1]) cand.push([o, c]);
  }
  const rc = new T.Raycaster(), d = new T.Vector3();
  const clear = (o, pt) => {                                      // nothing between the eye and this point of it
    const eye = flat ? new T.Vector3(pt.x, pt.y, pt.z + 60000) : W.cam.position;
    const far = d.copy(pt).sub(eye).length(); if (far < 1) return true;
    rc.set(eye, d.divideScalar(far)); rc.near = 0; rc.far = far - 2;
    // (what last hid something is tried first: a wall that hides one thing mostly hides its neighbours too)
    if (last && last !== o && rc.ray.intersectsBox(last.b) && rc.intersectObject(last.g, true).length) return false;
    for (const x of all){
      if (x === o || x === last || x.empty || !rc.ray.intersectsBox(x.b)) continue;
      if (rc.intersectObject(x.g, true).length){ last = x; return false; }
    }
    return true;
  };
  let last = null;
  const seen = ([o, c]) => {
    if (clear(o, c)) return true;
    if (o.empty) return false;
    // (its middle is hidden: its top, then the middles of its sides)
    const h = o.b.getSize(new T.Vector3()).multiplyScalar(0.45);
    for (const [x, y, z] of [[0, 0, 1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]])
      if (clear(o, new T.Vector3(c.x + x * h.x, c.y + y * h.y, c.z + z * h.z))) return true;
    return false;
  };
  const inBox = cand.filter(seen).map(([o]) => o.g.userData.thing.key), hid = cand.length - inBox.length;
  const was = W.sel.map(g => g.userData.thing.key);
  let keys = inBox;
  if (how === 'add') keys = was.concat(inBox.filter(k => !was.includes(k)));
  if (how === 'take'){ const out = new Set(inBox); keys = was.filter(k => !out.has(k)); }
  if (W.onNote){
    if (!inBox.length) W.onNote('Nothing you can see inside the box' + (W.mineOnly ? ' (only your plugin\'s things can be picked now: P switches that off).'
      : W.locked && W.locked.size ? ' (some kinds can\'t be picked now: View › Picking…, or the / key).' : '.'));
    else if (hid && how !== 'take') W.onNote(`${inBox.length} selected. ${hid} more behind other things were left: a box takes what you can see.`);
  }
  if (!inBox.length && how) return;
  select(keys);
}

// a handle let go of with Esc or the right button: everything back where it was, and nothing for Undo to keep
function cancelDrag(){
  if (!W.dragging || !W.dragFrom) return;
  const s = new T.Vector3();
  W.sel.forEach((g, i) => {
    if (!W.dragFrom.each[i]) return;
    W.dragFrom.each[i].decompose(g.position, g.quaternion, s); g.scale.copy(s);
  });
  if (W.sel.length > 1) W.dragFrom.pivot.decompose(W.pivot.position, W.pivot.quaternion, s);
  W.cancelled = true;
  W.gizmo.dragging = false; W.gizmo.axis = null;              // (tells the handles the drag is over: see dragging-changed)
  refreshSel();
  if (W.onNote) W.onNote('Put back.');
}

// ---------- the game's lights ----------
function assignLights(){
  const on = W.gameLight, cam = W.cam.position, list = [];
  if (on && W.group) for (const g of W.group.children){
    const t = g.userData.thing, L = t.light;
    if (!L || L.off || L.negative || !L.radius || t.state === 'removed') continue;
    const d = g.position.distanceTo(cam) - L.radius;
    list.push([d, g, L]);
  }
  list.sort((a, b) => a[0] - b[0]);
  W.pool.forEach((l, i) => {
    const e = list[i];
    if (!e){ l.intensity = 0; l.userData.L = null; return; }
    const [, g, L] = e;
    l.position.copy(g.position);
    l.color.setRGB(L.color[0] / 255, L.color[1] / 255, L.color[2] / 255);
    // (brightness by the light's fade, its base's plus the placement's own offset: the game's placed lights come to about
    // 2 in the middle, so 2 keeps the old look and the rest are brighter or dimmer than it, as in the game)
    l.distance = L.radius * 1.2; l.decay = 1.2; l.intensity = 1.6 * Math.max(0.15, Math.min(3, (L.fade === undefined ? 2 : L.fade) / 2));
    l.userData.L = L; l.userData.base = l.intensity; l.userData.at = g.position;     // (animfx.js: flicker, pulse)
  });
  // with the game's light on, the room is lit mostly by its own lights
  // (outside, the sun lights everything)
  // (white: skyview.js lays the weather's colours over them after, when the sky is shown)
  if (W.outdoors){ W.hemi.color.set(0xffffff); W.hemi.groundColor.set(0x3a3428); W.sun.color.set(0xffffff);
    W.hemi.intensity = 0.62; W.sun.intensity = 0.85; W.lamp.intensity = 0; return; }
  // an interior with the game's lights: its own ambient and directional light (cellprops.js cpLook: its lighting, its
  // template's parts laid in), a faint lamp at the eye only so nothing is wholly black to edit
  const C = on && W.cellLook;
  if (C){
    W.hemi.color.copy(C.sky); W.hemi.groundColor.copy(C.ground); W.hemi.intensity = C.amb;
    W.sun.color.copy(C.sun); W.sun.intensity = C.sunI; W.sun.position.copy(C.dir);
    W.lamp.intensity = 0.06;
    return;
  }
  // the flat editor light (View › The game's lights off), or an interior without lighting of its own
  W.hemi.color.set(0xffffff); W.hemi.groundColor.set(0x3a3428); W.sun.color.set(0xffffff); W.sun.position.set(0.4, -0.6, 1);
  W.hemi.intensity = on ? 0.35 : 0.85; W.sun.intensity = on ? 0.15 : 0.45; W.lamp.intensity = on ? 0.15 : 0.6;
}
function setGameLight(on){ W.gameLight = on; assignLights(); }

// ---------- things ----------
function setTransform(g, t){
  g.position.set(t.p[0], t.p[1], t.p[2]);
  g.rotation.set(-t.p[3], -t.p[4], -t.p[5], 'XYZ');      // the game turns the other way round each axis
  g.scale.setScalar((t.s || 1) * (g.userData.bodyScale || 1));
}

// what kind of thing it is, for the View panel's switches
function thingKind(t){
  if (t.marker) return 'markers';
  if (t.fx) return 'effects';
  if (t.tree) return 'scenery';
  const m = (t.model || '').toLowerCase();
  if (t.type === 'NPC_') return 'people';
  if (t.type === 'CREA') return 'creatures';
  if (t.type === 'DOOR') return 'doors';
  if (t.type === 'CONT') return 'containers';
  if (t.type === 'LIGH') return 'lights';
  if (['WEAP', 'ARMO', 'MISC', 'ALCH', 'AMMO', 'BOOK', 'NOTE', 'KEYM', 'CHIP', 'CMNY', 'IMOD', 'CCRD'].includes(t.type)) return 'items';
  if (['FURN', 'ACTI', 'TERM', 'TACT'].includes(t.type)) return 'furniture';
  if (m.includes('\\landscape\\') || m.includes('\\trees\\') || m.includes('\\plants\\') || /bush|shrub|rock|tumbleweed|yucca|cactus/.test(m)) return 'scenery';
  return 'buildings';
}
function thingVisible(t){
  if (t.fx && !t.marker && !W.show.fx) return false;      // (the editor's marker meshes are effect-shaded: markers go by Markers)
  if (W.show.kinds && W.show.kinds[thingKind(t)] === false && thingKind(t) !== 'markers') return false;
  if (W.show.onlyMine && !t.state) return false;
  // (markers: all of them with M, and each kind on its own, View › Markers: markers.js)
  return (!t.marker || (W.show.markers && !(W.show.mk && t.mk && W.show.mk[t.mk] === false)))
    && (t.state !== 'removed' || W.show.removed) && !W.hidden.has(t.key);
}

// one part of a thing as the scene draws it. See-through parts come after the solid ones (order 1). Outside, effects
// (mist, cloud, smoke) come after the ground too: its painted layers take 1 up to 8 and the water 2 (outside.js), and
// drawn later they covered the mist lying over them, so only rocks showed it (Black Marsh, 12 Dec 2026). Still under
// what's laid over the view: the navmesh, region and cell borders (9 and up), handles (999)
const FX_ORDER = 8.5;
function partMesh([geo, mat, blend]){
  const m = new T.Mesh(geo, mat);
  if (W.outdoors && mat.userData && mat.userData.fx) m.renderOrder = FX_ORDER;
  else if (blend) m.renderOrder = 1;
  return m;
}

// (W.drawing: how many things were asked to be drawn and how many are in, for the page's "Drawing n of m"; a fresh
// count starts once everything asked for is in)
W.drawing = {n: 0, of: 0};
// (urgent: just placed, pasted, brought back by an undo: a stand-in shows at once and its meshes go first)
async function addThing(t, token, urgent){
  const g = new T.Group();
  g.userData.thing = t;
  setTransform(g, t);
  g.visible = thingVisible(t);
  W.group.add(g);
  W.byKey.set(t.key, g);
  // (ready once its meshes are in: what measures it, like Drop down, waits for that)
  let ready; g.userData.ready = new Promise(r => { ready = r; });
  if (urgent) g.add(standinMesh());
  const count = W.drawing; count.of++;
  let got;
  try { got = await thingParts(t, urgent); } finally { count.n++; }
  const {parts, scale} = got;
  for (const m of [...g.children]) if (m.userData.standin) g.remove(m);
  if (token !== W.token || !g.parent){ ready(); return g; }
  if (scale !== 1){ g.userData.bodyScale = scale; setTransform(g, t); }
  // (made only of effects, smoke, fire, sparks: an Effects thing, shown only when Effects is on)
  if (parts.length && parts.every(p => p[1].userData && p[1].userData.fx)){ t.fx = true; g.visible = thingVisible(t); }
  for (const p of parts) g.add(partMesh(p));
  ready();
  if (t.state === 'removed') ghostly(g, true);
  if (W.sel.includes(g)) refreshSel();
  return g;
}

// a removed thing, when shown, is drawn see-through red
const REMOVED_MAT = new T.MeshBasicMaterial({color: 0xe0705b, transparent: true, opacity: 0.25, depthWrite: false});
function ghostly(g, on){
  g.traverse(m => { if (!m.isMesh) return; if (on){ m.userData.mat = m.userData.mat || m.material; m.material = REMOVED_MAT; } else if (m.userData.mat) m.material = m.userData.mat; });
}

function updateThing(t){
  const g = W.byKey.get(t.key);
  if (!g) return addThing(t, W.token, true);
  if (g.userData.thing.bkey !== t.bkey || (g.userData.thing.ragdoll || '') !== (t.ragdoll || '')){
    // swapped for another thing (or a character given another ragdoll pose): drawn again, still selected if it was
    const wasSel = W.sel.includes(g), keys = W.sel.map(x => x.userData.thing.key);
    W.group.remove(g); W.byKey.delete(t.key);
    return addThing(t, W.token, true).then(n => { if (wasSel) select(keys); return n; });
  }
  const was = g.userData.thing.state;
  g.userData.thing = t;
  setTransform(g, t);
  g.visible = thingVisible(t);
  if ((was === 'removed') !== (t.state === 'removed')) ghostly(g, t.state === 'removed');
  if (W.sel.includes(g)){ if (!g.visible) select(W.sel.filter(x => x !== g).map(x => x.userData.thing.key)); else refreshSel(); }
}

function dropThing(key){
  const g = W.byKey.get(key);
  if (!g) return;
  if (W.sel.includes(g)) select(W.sel.filter(x => x !== g).map(x => x.userData.thing.key));
  W.group.remove(g); W.byKey.delete(key);
}

// ---------- a cell ----------
async function openCell(c, onProgress, at){
  const token = ++W.token;
  select([]);
  if (W.group) W.scene.remove(W.group);
  W.group = new T.Group(); W.scene.add(W.group);
  W.byKey = new Map();
  W.hidden = new Set();
  W.cell = c;
  W.drawing = {n: 0, of: 0};
  const zs =c.things.filter(t => !t.marker).map(t => t.p[2]);
  W.floorZ = zs.length ? Math.min(...zs) : 0;
  W.fewThings = c.things.filter(t => !t.marker).length < 8;
  gridDraw();
  standAt(at || arrival(c));
  let done = 0;
  await Promise.all(c.things.map(t => addThing(t, token).then(() => { done++; if (onProgress && token === W.token) onProgress(done, c.things.length); })));
}

// where to stand on opening a place: where the game's console "coc" would put you (its arrival marker), else beside
// the thing nearest the middle of the place
function arrival(c){
  const a = ['COCMarkerHeading', 'XMarkerHeading'].map(b => c.things.find(t => t.base === b)).find(Boolean);
  if (a) return {p: a.p, facing: true};
  const solid = c.things.filter(t => !t.marker && t.type === 'STAT');
  if (!solid.length) return null;
  const mid = new T.Box3().setFromPoints(solid.map(t => new T.Vector3(t.p[0], t.p[1], t.p[2]))).getCenter(new T.Vector3());
  const d = t => mid.distanceToSquared(new T.Vector3(t.p[0], t.p[1], t.p[2]));
  return {p: solid.reduce((b, t) => d(t) < d(b) ? t : b).p};
}
function standAt(at){
  if (!at){ W.cam.position.set(-600, -600, 400); W.yaw = Math.PI / 4; W.pitch = -0.4; return; }
  W.cam.position.set(at.p[0], at.p[1], at.p[2] + 120);
  W.yaw = Math.PI / 2 - (at.facing ? at.p[5] : 0); W.pitch = -0.1;
}

// the cell again as the server now has it (after an undo, say): move, add and drop what differs
function syncCell(things){
  const seen = new Set();
  // (what the view learnt itself, that a thing is only effects, isn't a difference from the server's copy)
  const same = (a, b) => JSON.stringify(Object.assign({}, a, {fx: undefined})) === JSON.stringify(Object.assign({}, b, {fx: undefined}));
  for (const t of things){
    seen.add(t.key); const g = W.byKey.get(t.key);
    if (!g || !same(g.userData.thing, t)) updateThing(t);
  }
  for (const k of [...W.byKey.keys()]) if (!seen.has(k)) dropThing(k);
}

function setShow(what, on){
  W.show[what] = on;
  restyle();
}
function restyle(){
  for (const g of W.byKey.values()) g.visible = thingVisible(g.userData.thing);
  const keep = W.sel.filter(g => g.visible);
  if (keep.length !== W.sel.length) select(keep.map(g => g.userData.thing.key));
}
function hideKeys(keys){ for (const k of keys) W.hidden.add(k); restyle(); }
function showHidden(){ W.hidden.clear(); restyle(); }

// ---------- selection ----------
function selThings(){ return W.sel.map(g => g.userData.thing); }

const OUTLINES = 400;                                       // (past this many, one box round them all)
function refreshSel(){
  const each = W.sel.length > 1 && W.sel.length <= OUTLINES ? W.sel.length : 0;
  while (W.outlines.length < each){ const h = new T.Box3Helper(new T.Box3(), 0xf0cd87); W.scene.add(h); W.outlines.push(h); }
  W.outlines.forEach((h, i) => { h.visible = i < each; });
  if (!W.sel.length){ W.outline.visible = false; return; }
  const b = new T.Box3(), gb = new T.Box3();
  W.sel.forEach((g, i) => {
    g.updateMatrixWorld(true); gb.setFromObject(g);
    if (gb.isEmpty()) gb.setFromCenterAndSize(g.position, new T.Vector3(16, 16, 16));
    b.union(gb);
    if (each) W.outlines[i].box.copy(gb);
  });
  W.outline.box.copy(b); W.outline.visible = !each;
}

function select(keys){
  if (!Array.isArray(keys)) keys = keys ? [keys] : [];
  W.sel = keys.map(k => W.byKey.get(k)).filter(g => g && g.visible);
  W.gizmo.detach();
  if (W.sel.length === 1) W.gizmo.attach(W.sel[0]);
  else if (W.sel.length > 1){
    // several: one set of handles in their middle
    W.pivot.position.copy(W.pivotAt ? W.pivotAt() : selCenter()); W.pivot.rotation.set(0, 0, 0); W.pivot.updateMatrixWorld(true);
    W.gizmo.attach(W.pivot);
  }
  refreshSel();
  W.onSelect(selThings());
}

function gizmoStart(){
  W.pivot.updateMatrixWorld(true);
  W.dragAxis = W.gizmo.axis; W.cancelled = false;
  snapPrepare();
  W.dragFrom = {pivot: W.pivot.matrixWorld.clone(), each: W.sel.map(g => { g.updateMatrixWorld(true); return g.matrixWorld.clone(); })};
  if (W.snapStart) W.snapStart();                              // (vertices, edges, surfaces: snap.js)
}

// ---------- snapping pieces together ----------
// While something is dragged, it slides the last few units into place against the pieces round it: edge to edge,
// sides lined up, standing on top or level at the bottom (the boxes the meshes fill, as they turn). The nearest of
// those within SNAP units wins on each axis.
const SNAP = 24;
// a piece's kit: its mesh's folder below meshes\ (Dungeons\Vault\HallSmall, Architecture\Strip\..., ...)
function kitOf(model){ const parts = (model || '').toLowerCase().split('\\'); parts.pop(); return parts.slice(1, 3).join('\\'); }
function snapPrepare(){
  W.snapBoxes = null;
  if (!W.snapPieces || W.mode !== 'translate' || !W.sel.length) return;
  if (W.gizmo && W.gizmo.snapFrame && W.gridSnap > 0) return;     // (Snap to reference's grid wins: the two would fight)
  const sel = new T.Box3(); for (const g of W.sel){ g.updateMatrixWorld(true); sel.union(new T.Box3().setFromObject(g)); }
  if (sel.isEmpty()) return;
  const near = sel.clone().expandByScalar(1024), mine = new Set(W.sel);
  W.snapBoxes = []; W.snapKin = [];
  const turn = g => ((g.rotation.z % (Math.PI / 2)) + Math.PI / 2) % (Math.PI / 2);
  const myTurn = turn(W.sel[0]), myKit = W.sel[0].userData.thing.type === 'STAT' ? kitOf(W.sel[0].userData.thing.model) : null;
  for (const g of visibleGroups()){
    if (mine.has(g) || g.userData.thing.marker || g.userData.thing.actor) continue;
    const b = new T.Box3().setFromObject(g);
    if (!b.isEmpty() && b.intersectsBox(near)){
      W.snapBoxes.push(b);
      // (a piece of the same kit, turned the same way: its mesh in the same folder, and kit-piece size; kit pieces join
      // on a 128-unit step from each other. Furniture and clutter stand anywhere, so they don't count)
      const t = g.userData.thing, sz = b.getSize(new T.Vector3());
      if (t.type === 'STAT' && kitOf(t.model) === myKit && Math.max(sz.x, sz.y) >= KIT_STEP && Math.abs(turn(g) - myTurn) < 0.01)
        W.snapKin.push(g.position.clone());
    }
  }
}
const KIT_STEP = 128;
function snapOffset(sel){
  const best = {x: null, y: null, z: null};
  const consider = (axis, d) => { if (Math.abs(d) <= SNAP && (best[axis] === null || Math.abs(d) < Math.abs(best[axis]))) best[axis] = d; };
  // first: a whole kit step from a piece turned the same way (where kit pieces join), on each axis
  const p = (W.sel.length > 1 ? W.pivot : W.sel[0]).position;
  for (const k of W.snapKin || []){
    for (const axis of ['x', 'y']){
      const d = p[axis] - k[axis], step = Math.round(d / KIT_STEP) * KIT_STEP;
      consider(axis, step - d);
    }
    if (Math.abs(p.z - k.z) <= SNAP) consider('z', k.z - p.z);
  }
  if (best.x !== null || best.y !== null) return best;
  const lap = (b, a1, a2) => b.min[a1] < sel.max[a1] + SNAP && b.max[a1] > sel.min[a1] - SNAP && b.min[a2] < sel.max[a2] + SNAP && b.max[a2] > sel.min[a2] - SNAP;
  for (const b of W.snapBoxes){
    for (const [axis, o1, o2] of [['x', 'y', 'z'], ['y', 'x', 'z'], ['z', 'x', 'y']]){
      if (!lap(b, o1, o2)) continue;                 // (only pieces beside it on that axis)
      consider(axis, b.max[axis] - sel.min[axis]);    // against its far side
      consider(axis, b.min[axis] - sel.max[axis]);    // against its near side
      consider(axis, b.min[axis] - sel.min[axis]);    // sides level
      consider(axis, b.max[axis] - sel.max[axis]);
    }
  }
  return best;
}
function snapApply(){
  if (!W.snapBoxes || !W.snapBoxes.length || !W.dragging) return;
  const sel = new T.Box3(); for (const g of W.sel){ g.updateMatrixWorld(true); sel.union(new T.Box3().setFromObject(g)); }
  const o = snapOffset(sel), d = new T.Vector3(o.x || 0, o.y || 0, o.z || 0);
  if (!d.lengthSq()) return;
  const target = W.sel.length > 1 ? W.pivot : W.sel[0];
  target.position.add(d);
  if (W.sel.length > 1){ W.pivot.updateMatrixWorld(true); }
  W.snapped = true;
  // (say so: a jump nobody explains is a jump nobody can turn off)
  const h = document.getElementById('hint');
  if (h && !W.placing){
    h.textContent = 'Lined up with a piece beside it. Switch off "Line up with pieces" in the toolbar to move freely.';
    h.classList.add('on'); clearTimeout(W.snapHintTimer);
    W.snapHintTimer = setTimeout(() => { if (!W.placing) h.classList.remove('on'); }, 2500);
  }
}

// several selected: each follows the handles, turning round their middle
function gizmoFollow(){
  if (W.mode === 'scale' && W.sel.length === 1){
    // the game sizes a thing evenly: whichever handle was pulled, all three follow it
    const g = W.sel[0], b = g.userData.bodyScale || 1, was = (g.userData.thing.s || 1) * b;
    const v = [g.scale.x, g.scale.y, g.scale.z].reduce((m, x) => Math.abs(x - was) > Math.abs(m - was) ? x : m, was);
    let n = v / b;
    if (typeof SNAPS !== 'undefined' && SNAPS.scale && SNAPS.sstep > 0) n = Math.max(SNAPS.sstep, Math.round(n / SNAPS.sstep) * SNAPS.sstep);   // (scale snap)
    g.scale.setScalar(Math.max(0.01 * b, Math.min(10 * b, n * b)));
    refreshSel(); return;
  }
  // (snapping to vertices, edges or surfaces, when asked for, places it instead of lining up with pieces: snap.js)
  const own = W.mode === 'translate' && W.dragging && W.snapMove ? W.snapMove() : false;
  if (!own && W.sel.length === 1 && W.snapBoxes) snapApply();
  if (!own && W.sel.length > 1 && W.snapBoxes && W.dragFrom) snapApply();
  if (W.sel.length > 1 && W.dragFrom){
    W.pivot.updateMatrixWorld(true);
    const delta = W.pivot.matrixWorld.clone().multiply(new T.Matrix4().copy(W.dragFrom.pivot).invert()), s = new T.Vector3();
    if (W.mode === 'rotate' && W.pivotEach && W.pivotEach()){
      // (Individual origins: the turn the handles made, given to each where it stands; nothing swings round)
      const dq = new T.Quaternion().setFromRotationMatrix(delta), p0 = new T.Vector3(), q0 = new T.Quaternion();
      W.sel.forEach((g, i) => { W.dragFrom.each[i].decompose(p0, q0, s); g.position.copy(p0); g.quaternion.copy(dq).multiply(q0); });
    } else W.sel.forEach((g, i) => { new T.Matrix4().multiplyMatrices(delta, W.dragFrom.each[i]).decompose(g.position, g.quaternion, s); });
  }
  refreshSel();
}

function setMode(m){
  W.mode = m; W.gizmo.setMode(m);
  // (scaling several at once isn't something a ref can hold together: one at a time)
  if (m === 'scale' && W.sel.length > 1) select([W.sel[0].userData.thing.key]);
}
function setSnap(grid, angle){
  W.gridSnap = grid;
  W.gizmo.setTranslationSnap(grid > 0 ? grid : null);
  W.gizmo.setRotationSnap(angle > 0 ? angle * Math.PI / 180 : null);
}

// a thing's position as the game writes it
function gameP(g){
  return [g.position.x, g.position.y, g.position.z, -g.rotation.x, -g.rotation.y, -g.rotation.z].map(v => Math.round(v * 10000) / 10000);
}

function commitSelected(label){
  const moves = [];
  for (const g of W.sel){
    const t = g.userData.thing, p = gameP(g);
    const s = Math.round(g.scale.x / (g.userData.bodyScale || 1) * 1000) / 1000;
    if (W.mode === 'scale' && Math.abs(s - (t.s || 1)) > 1e-3) moves.push([t, p, s]);
    else if (!p.every((v, i) => Math.abs(v - t.p[i]) < 1e-4)) moves.push([t, p]);
  }
  if (W.sel.length > 1){ W.pivot.position.copy(W.pivotAt ? W.pivotAt() : selCenter()); W.pivot.rotation.set(0, 0, 0); }
  if (moves.length) W.onMove(moves, label);
}

function focusSel(){
  if (!W.sel.length) return;
  const b = new T.Box3(); for (const g of W.sel) b.expandByObject(g);
  const c = b.getCenter(new T.Vector3()), r = Math.max(120, b.getSize(new T.Vector3()).length());
  W.cam.position.copy(c).addScaledVector(dir(), -r * 1.1);
}

// where g would sit if set down on whatever is under it (outside, the ground too); null when there's nothing below.
// fromTop: looking down from its top rather than its underside, so a thing moved over a table lands on the table.
// The box round what's drawn, from its own points, not from each part's box turned with it (a tester, 6 Dec 2026: a
// tent leaned with the ground landed by "the bottom of the boundary of the object", floating: a tilted part's turned
// box reaches below the mesh). Effects and markers' stand-ins left out when the thing has a real mesh too.
function meshBox(g){
  g.updateMatrixWorld(true);
  const box = new T.Box3(), v = new T.Vector3();
  g.traverse(o => {
    if (!o.isMesh || !o.visible || !o.geometry) return;
    const p = o.geometry.getAttribute('position'); if (!p) return;
    const step = p.count > 60000 ? Math.ceil(p.count / 60000) : 1;      // (a huge mesh sampled: still its shape)
    for (let i = 0; i < p.count; i += step){ v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld); box.expandByPoint(v); }
  });
  return box.isEmpty() ? new T.Box3().setFromObject(g) : box;
}
// Where a thing meets what it stands on: its lowest points, one for each part of its footprint (a table's four feet,
// a log's whole underside, a leaned thing's downhill edge). A plant stands on its own origin, the foot of its stem,
// whatever its leaves and roots reach. (A tester, 13 Dec 2026: "the more bound box is bigger the more not accurate
// the snap to the ground is": the box's lowest corner had been set on the ground under the box's MIDDLE, so a wide
// thing on a slope, leaned or not, hung in the air by the slope times half its width.)
function footPoints(g, box){
  const b = box || meshBox(g), t = g.userData.thing;
  if (t && (t.type === 'TREE' || t.type === 'FLOR' || /[\\/](plants|trees)[\\/]/i.test(t.model || ''))){
    const o = g.getWorldPosition(new T.Vector3());
    if (o.z >= b.min.z - 1 && o.z <= b.max.z) return [o];
  }
  const lim = b.min.z + Math.max(2, (b.max.z - b.min.z) * 0.03), v = new T.Vector3(), low = new Map();
  const sx = Math.max(1, (b.max.x - b.min.x) / 4), sy = Math.max(1, (b.max.y - b.min.y) / 4);
  g.traverse(o => {
    if (!o.isMesh || !o.visible || !o.geometry) return;
    const p = o.geometry.getAttribute('position'); if (!p) return;
    const step = p.count > 60000 ? Math.ceil(p.count / 60000) : 1;
    for (let i = 0; i < p.count; i += step){
      v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
      if (v.z > lim) continue;
      const k = Math.min(3, Math.floor((v.x - b.min.x) / sx)) + ',' + Math.min(3, Math.floor((v.y - b.min.y) / sy));
      const had = low.get(k);
      if (!had || v.z < had.z) low.set(k, v.clone());
    }
  });
  return low.size ? [...low.values()] : [new T.Vector3((b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2, b.min.z)];
}
// How far up (or down) g has to go to rest on targets: each foot point onto the surface under it, and of those the
// low quarter taken, so most of its foot is on or a little in the ground and none of it hangs well clear (level
// ground: all the same). null: nothing below.
function restRise(g, targets, box, fromTop){
  const b = box || meshBox(g), ds = [];
  for (const p of footPoints(g, b)){
    const hit = new T.Raycaster(new T.Vector3(p.x, p.y, (fromTop ? b.max.z : p.z) + 2), new T.Vector3(0, 0, -1), 0, 20000).intersectObjects(targets, true)[0];
    if (hit) ds.push(hit.point.z - p.z);
  }
  if (!ds.length) return null;
  ds.sort((x, y) => x - y);
  return ds[Math.floor((ds.length - 1) * 0.25)];
}
function dropDown(g, fromTop){
  g.updateMatrixWorld(true);
  const b = meshBox(g);
  if (b.isEmpty()) return null;
  const rise = restRise(g, visibleGroups(W.sel).concat(W.lands ? [...W.lands] : []), b, fromTop);
  return rise === null ? null : g.position.z + rise;
}

// "Land on what's below": after a move, what was moved comes to rest. Several keep their places to each other: they
// all come down (or up) by what the lowest of them needs.
function landSelected(){
  if (!W.sel.length) return;
  let low = null, lz = Infinity;
  const b = new T.Box3();
  for (const g of W.sel){ const m = meshBox(g); if (!m.isEmpty() && m.min.z < lz){ lz = m.min.z; low = g; } }
  if (!low) return;
  const z = dropDown(low, true); if (z === null) return;
  const dz = z - low.position.z;
  if (Math.abs(dz) < 0.05) return;
  for (const g of W.sel) g.position.z += dz;
  refreshSel();
}

// the surface under the mouse (or the middle of the view): for pasting and dropping things in
function pointUnder(e){
  const h = e ? hitThing(e, W.sel) : null;
  if (h) return h.point;
  const r = new T.Raycaster(W.cam.position, dir()), hit = r.intersectObjects(visibleGroups(), true)[0];
  return hit ? hit.point : W.cam.position.clone().addScaledVector(dir(), 300);
}

// ---------- doors: where you arrive ----------
// The game puts a door's arrival point in front of it on the room's side (every door that leads somewhere, a few
// steps out, facing into the room). Tried both ways out of the door's thin side: the one with floor below and nothing
// in the way, and the more open of the two when both are.
function arrivalFor(g){
  g.updateMatrixWorld(true);
  const b = new T.Box3().setFromObject(g), c = b.getCenter(new T.Vector3()), size = b.getSize(new T.Vector3());
  const n = size.x < size.y ? new T.Vector3(1, 0, 0) : new T.Vector3(0, 1, 0);
  const others = visibleGroups(g), mid = new T.Vector3(c.x, c.y, b.min.z + 60);
  let best = null;
  for (const sign of [1, -1]){
    const d = n.clone().multiplyScalar(sign), spot = mid.clone().addScaledVector(d, 80);
    const blocked = new T.Raycaster(mid, d, 0, 80).intersectObjects(others, true)[0];
    const floor = new T.Raycaster(spot, new T.Vector3(0, 0, -1), 0, 200).intersectObjects(others, true)[0];
    const open = (new T.Raycaster(mid, d, 0, 600).intersectObjects(others, true)[0] || {distance: 600}).distance;
    const score = (blocked ? 0 : 2) + (floor ? 2 : 0) + open / 600;
    if (!best || score > best.score) best = {score, d, z: floor ? floor.point.z : b.min.z, spot};
  }
  const heading = Math.atan2(best.d.x, best.d.y);                 // the game's: 0 is north, turning clockwise
  return [best.spot.x, best.spot.y, best.z, 0, 0, Math.round(heading * 10000) / 10000].map(v => Math.round(v * 10000) / 10000);
}

// ---------- placing new things ----------
// (item: one thing to place; or a prefab, {prefab: name, items: [{base, p (from the group's middle), s, model, type}]})
// While placing: the wheel turns it (by the Angle setting, Shift 1°), R a quarter turn, Ctrl+wheel or [ ] its size, Alt+wheel or
// Page Up/Down its height, 0 puts all that back. The turn stays for the next thing (a run of pieces usually faces one way);
// size and height go back to normal with each new thing picked.
W.place = {yaw: 0, scale: 1, raise: 0};
function placeHint(){
  const it = W.placing; if (!it) return;
  const P = W.place, deg = Math.round(P.yaw * 180 / Math.PI * 10) / 10, h = document.getElementById('hint');
  const now = [`${deg}°`];
  if (P.scale !== 1) now.push(`size ${P.scale}`);
  if (P.raise) now.push(`${P.raise > 0 ? 'up' : 'down'} ${Math.abs(P.raise)}`);
  h.innerHTML = `<b>${esc(it.edid || it.prefab || it.name || 'Placing')}</b> · ${now.join(' · ')}<br><small><kbd>Click</kbd> put it down · <kbd>Wheel</kbd> turn (<kbd>Shift</kbd> 1°) · <kbd>R</kbd> 90° · <kbd>Ctrl+wheel</kbd> size · <kbd>Alt+wheel</kbd> height · <kbd>0</kbd> reset · <kbd>Esc</kbd> stop</small>`;
  h.classList.add('on');
}
function placeShape(){
  if (W.ghost){
    W.ghost.rotation.set(0, 0, -W.place.yaw);
    W.ghost.scale.setScalar(W.ghostScale * W.place.scale);
    if (W.mouse) placeGhost(W.mouse);
  }
  placeHint();
}
function placeTurn(deg){ const T2 = 2 * Math.PI; W.place.yaw = (((W.place.yaw + deg * Math.PI / 180) % T2) + T2) % T2; placeShape(); }
function placeSize(times){ W.place.scale = Math.max(0.1, Math.min(10, Math.round(W.place.scale * times * 100) / 100)); placeShape(); }
function placeRaise(by){ W.place.raise += by; placeShape(); }
function placeWheel(e){
  const d = e.deltaY || e.deltaX, up = d < 0 ? 1 : -1;       // (with Shift held, the browser reports the wheel as sideways)
  if (e.ctrlKey) return placeSize(up > 0 ? 1.1 : 1 / 1.1);
  if (e.altKey) return placeRaise(up * (e.shiftKey ? 1 : 8));
  placeTurn(up * (e.shiftKey ? 1 : (SNAPS_TURN() || 15)));
}
function placeKey(e){
  if (e.ctrlKey || e.metaKey || e.altKey) return false;
  const k = e.key.toLowerCase();
  if (k === 'r'){ if (!e.repeat) placeTurn(e.shiftKey ? -90 : 90); return true; }
  if (k === ']'){ placeSize(1.1); return true; }
  if (k === '['){ placeSize(1 / 1.1); return true; }
  if (e.key === 'PageUp'){ placeRaise(e.shiftKey ? 1 : 8); return true; }
  if (e.key === 'PageDown'){ placeRaise(e.shiftKey ? -1 : -8); return true; }
  if (k === '0'){ W.place = {yaw: 0, scale: 1, raise: 0}; placeShape(); return true; }
  return false;
}

async function startPlacing(item){
  W.placing = item;
  W.place.scale = 1; W.place.raise = 0;
  placeHint();
  select([]);
  if (W.ghost) W.scene.remove(W.ghost);
  W.ghost = null;
  const g = new T.Group();
  // (in hand at once as a stand-in post while its meshes come, ahead of anything the cell is still drawing)
  const post = standinMesh(); post.raycast = () => {};
  const early = new T.Group(); early.add(post); early.visible = false;
  W.ghost = early; W.ghostLift = 0; W.ghostScale = 1; W.scene.add(early); placeShape();
  if (item.items){
    for (const it of item.items){
      const {parts, scale} = await thingParts({...it, bkey: it.base, key: it.base}, true);
      const sub = new T.Group();
      for (const p of parts) sub.add(partMesh(p));
      sub.position.set(it.p[0], it.p[1], it.p[2]); sub.rotation.set(-it.p[3], -it.p[4], -it.p[5], 'XYZ'); sub.scale.setScalar((it.s || 1) * scale);
      g.add(sub);
    }
    W.ghostLift = 0;                                // (a prefab keeps its lowest point at its origin)
    W.ghostScale = 1;
  } else {
    const {parts, scale} = await thingParts(item, true);
    for (const p of parts) g.add(partMesh(p));
    W.ghostScale = scale;
    W.ghostLift = await modelLift(item.model, item);
  }
  if (W.placing !== item || W.ghost !== early) return;
  g.traverse(m => { if (m.isMesh) m.raycast = () => {}; });
  g.position.copy(early.position); g.visible = early.visible;
  W.scene.remove(early);
  W.ghost = g; W.scene.add(g);
  placeShape();
}

function stopPlacing(){
  W.placing = null;
  const h = document.getElementById('hint'); if (h) h.classList.remove('on');
  if (W.ghost){ W.scene.remove(W.ghost); W.ghost = null; }
  W.onPlace(null);
}

function placeGhost(e){
  if (!W.ghost) return;
  const hit = hitThing(e);
  if (!hit){ W.ghost.visible = false; return; }
  const grid = W.gridSnap || 0, s = v => grid ? Math.round(v / grid) * grid : v;
  let x = s(hit.point.x), y = s(hit.point.y);
  const f = W.gizmo && W.gizmo.snapFrame;
  if (grid && f){                       // (Snap to reference: the grid laid out from that placement, turned as it is)
    const v = new T.Vector3(hit.point.x, hit.point.y, 0).sub(new T.Vector3(f.origin.x, f.origin.y, 0)).applyQuaternion(f.quaternion.clone().invert());
    v.x = s(v.x); v.y = s(v.y); v.z = 0;
    v.applyQuaternion(f.quaternion); x = v.x + f.origin.x; y = v.y + f.origin.y;
  }
  W.ghost.position.set(x, y, hit.point.z + (hit.normal && hit.normal.z > 0.5 ? W.ghostLift * W.place.scale : 0) + W.place.raise);
  W.ghost.visible = true;
}

function placeAt(e){
  placeGhost(e);
  if (!W.ghost || !W.ghost.visible) return;
  const p = W.ghost.position;
  W.onPlace(W.placing, [Math.round(p.x * 100) / 100, Math.round(p.y * 100) / 100, Math.round(p.z * 100) / 100, 0, 0, Math.round(W.place.yaw * 10000) / 10000], W.place.scale);
}

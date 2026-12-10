// ---------- Spots and lights on a made model (Model Maker and Import a model; the owner, 10 Dec 2026) ----------
// Where a person sits, sleeps or leans (furniture spots), where a Light record's light sits (the light point: the mesh's
// AttachLight) and parts that shine by themselves (glow spots: eyes, runes, embers; painted into a glow map). Pick one
// of the buttons, then click on the model; each one is a row below with its numbers. modelfit.py makes them; Make it
// then makes Furniture (with spots) or a Light (with a light point) instead of a Static, unless Record says otherwise.
const MODF = {tool: '', drawn: null, down: null};
const MODF_TOOLS = [['sit', 'Sit', 'Click where a person sits: they face the way the arrow shows'],
  ['sleep', 'Sleep', 'Click where a person lies: their head toward the arrow\'s back'],
  ['lean', 'Lean', 'Click where a person leans with their back'],
  ['light', 'Light', 'Click where the light shines from (one a model): Make it makes a Light record'],
  ['glow', 'Glow', 'Click a part that shines by itself (eyes, runes, embers)']];
const MODF_SIDES = [['front', 'Front'], ['behind', 'Behind'], ['left', 'Left'], ['right', 'Right']];
const MODF_KIND_NAME = {STAT: 'Static', FURN: 'Furniture', LIGH: 'Light'};

// (the fit of what's open: Import's settings or Model Maker's recipe)
function modfFit(){
  const o = MODI.info ? MODI.opts : MODM.recipe;
  if (!o) return {};
  o.fit = o.fit || {};
  return o.fit;
}
function modfAuto(){ const f = modfFit(); return f.spots && f.spots.length ? 'FURN' : f.lights && f.lights.length ? 'LIGH' : 'STAT'; }
function modfKind(){ return MODM.rkind || modfAuto(); }
// (glow spots change the model's look: it's made again; the rest only change what's drawn over it)
function modfChanged(look){
  if (look) (MODI.info ? modiAsk : () => modmAsk(true))();
  modfDraw();
  const s = document.querySelector('#mmk .mm-side');
  if (s) modfSection(s);
}
const modfHex = c => '#' + (c || [255, 255, 255]).map(x => (+x).toString(16).padStart(2, '0')).join('');
const modfRgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));

function modfHtml(){
  const f = modfFit(), n = v => `<input type="number" step="1" value="${Math.round(v)}"`;
  const xyz = (g, i, p) => ['X', 'Y', 'Z'].map((a, k) => `<label title="Units ${['east', 'north', 'up'][k]}"><span>${a}</span>${n(p[k])} data-mf="${g}:${i}:p${k}"></label>`).join('');
  const row = (g, i, title, body) => `<div class="mf-row" data-mfrow="${g}:${i}"><div class="mf-top"><b>${title}</b>${xyz(g, i, f[g][i].p)}` +
    `<button class="ib" data-mfx="${g}:${i}" title="Take it away">${icon('x')}</button></div><div class="mf-more">${body}</div></div>`;
  const rows = [];
  (f.spots || []).forEach((s, i) => rows.push(row('spots', i, `${i + 1}. ` + {sit: 'Sit', sleep: 'Sleep', lean: 'Lean'}[s.kind],
    `<label title="Which way they face: degrees, turning clockwise from the model's back (0) seen from above"><span>Facing</span>` +
    `<input type="number" step="15" value="${Math.round(s.facing || 0)}" data-mf="spots:${i}:facing">°</label>` +
    `<span class="mf-sides" title="Sides they get on and off from">${MODF_SIDES.map(([k, l]) =>
      `<label><input type="checkbox" data-mfs="${i}:${k}"${(s.sides || ['front']).includes(k) ? ' checked' : ''}>${l}</label>`).join('')}</span>`)));
  (f.lights || []).forEach((s, i) => rows.push(row('lights', i, 'Light',
    `<label title="The light's colour"><span>Colour</span><input type="color" value="${modfHex(s.colour || [255, 200, 140])}" data-mf="lights:${i}:colour"></label>` +
    `<label title="How far it reaches, in units"><span>Radius</span><input type="number" step="16" min="16" max="4096" value="${s.radius || 300}" data-mf="lights:${i}:radius"></label>`)));
  (f.glows || []).forEach((s, i) => rows.push(row('glows', i, 'Glow',
    `<label title="The glow's colour"><span>Colour</span><input type="color" value="${modfHex(s.colour || [255, 120, 40])}" data-mf="glows:${i}:colour"></label>` +
    `<label title="How far round the point the surface shines, in units"><span>Size</span><input type="number" step="1" min="1" max="400" value="${s.size || 6}" data-mf="glows:${i}:size"></label>` +
    `<label title="How bright it shines (the game's glow multiple)"><span>Bright</span><input type="number" step="0.5" min="0.5" max="10" value="${s.bright || 2}" data-mf="glows:${i}:bright"></label>`)));
  const tools = MODF_TOOLS.map(([id, l, tip]) => `<button class="${MODF.tool === id ? 'on' : ''}" data-mft="${id}" title="${esc(tip)}"${id === 'light' && (f.lights || []).length ? ' disabled' : ''}>${l}</button>`).join('');
  return `<div class="mm-h">Spots and lights</div><div class="mm-tools mf-tools">${tools}</div>` +
    (MODF.tool ? `<p class="note">${esc((MODF_TOOLS.find(t => t[0] === MODF.tool) || [0, 0, ''])[2])} · Esc stops.</p>` : '') +
    `<div class="mf-list">${rows.join('')}</div>`;
}
function modfRecordHtml(){
  const k = MODM.record ? modfKind() : '';
  return `<label class="gb-row" title="The record Make it makes for the model: Furniture when it has spots, a Light when it has a light point, else a Static">` +
    `<span>Record</span><select data-mf="record">` + [['STAT', 'Static'], ['FURN', 'Furniture'], ['LIGH', 'Light'], ['', 'None']].map(([v, l]) =>
      `<option value="${v}"${v === k ? ' selected' : ''}>${l}${v && v !== 'STAT' && v === modfAuto() && !MODM.rkind ? (v === 'FURN' ? ' (it has spots)' : ' (it has a light)') : ''}</option>`).join('') + `</select></label>`;
}
// (the section drawn again in place: the side keeps its scroll and the rest of its fields)
function modfSection(side){
  const box = side.querySelector('.mf-box');
  if (!box) return;
  box.innerHTML = modfHtml();
  const rec = side.querySelector('.mf-rec');
  if (rec) rec.innerHTML = modfRecordHtml();
  modfWire(side);
}
function modfWire(side){
  const f = modfFit();
  for (const b of side.querySelectorAll('[data-mft]')) b.onclick = () => { MODF.tool = MODF.tool === b.dataset.mft ? '' : b.dataset.mft; modfSection(side); modfDraw(); };
  for (const b of side.querySelectorAll('[data-mfx]')) b.onclick = () => {
    const [g, i] = b.dataset.mfx.split(':');
    f[g].splice(+i, 1);
    if (!f[g].length) delete f[g];
    modfChanged(g === 'glows');
  };
  for (const inp of side.querySelectorAll('input[data-mf]')) inp.onchange = () => {
    const [g, i, k] = inp.dataset.mf.split(':'), it = f[g][+i];
    if (k.startsWith('p')){ const v = +inp.value; if (isFinite(v)) it.p[+k[1]] = v; }
    else if (k === 'colour') it.colour = modfRgb(inp.value);
    else { const v = +inp.value; if (isFinite(v)) it[k] = v; }
    modfChanged(g === 'glows');
  };
  for (const c of side.querySelectorAll('[data-mfs]')) c.onchange = () => {
    const [i, k] = c.dataset.mfs.split(':'), s = f.spots[+i];
    const set = new Set(s.sides || ['front']);
    c.checked ? set.add(k) : set.delete(k);
    if (!set.size){ c.checked = true; return toast('A spot needs a side to get on from', 'err'); }
    s.sides = MODF_SIDES.map(x => x[0]).filter(x => set.has(x));
    modfDraw();
  };
  const sel = side.querySelector('select[data-mf=record]');
  if (sel) sel.onchange = () => { MODM.record = !!sel.value; MODM.rkind = sel.value && sel.value !== modfAuto() ? sel.value : ''; };
  for (const i of side.querySelectorAll('.mf-box input, .mf-rec select')) i.addEventListener('keydown', e => e.stopPropagation());
}

// ---------- in the view: spots as a seat disc and an arrow, the light as a bulb that lights the model, glows as rings ----------
function modfDraw(){
  if (!MODMV.scene) return;
  if (MODF.drawn){ MODMV.scene.remove(MODF.drawn); MODF.drawn.traverse(x => { if (x.geometry) x.geometry.dispose(); }); MODF.drawn = null; }
  const f = modfFit(), g = new T.Group();
  // (markers sized to the model: a skull's light point isn't as big as its eye)
  const b = MODM.last && MODM.last.bounds, k = b ? Math.min(1, Math.max(0.15, Math.max(b[3] - b[0], b[4] - b[1], b[5] - b[2]) / 200)) : 1;
  const gold = new T.MeshBasicMaterial({color: 0xffd27a, depthTest: false, transparent: true, opacity: 0.9});
  (f.spots || []).forEach((s, i) => {
    const h = T.MathUtils.degToRad(s.facing || 0), dir = new T.Vector3(Math.sin(h), Math.cos(h), 0);
    const disc = new T.Mesh(new T.RingGeometry(9 * k, 12 * k, 28), gold);
    disc.position.set(...s.p); disc.renderOrder = 20; g.add(disc);
    const arrow = new T.ArrowHelper(dir, new T.Vector3(...s.p).add(new T.Vector3(0, 0, 1)), (s.kind === 'sleep' ? 60 : 34) * k, 0xffd27a, 12 * k, 9 * k);
    arrow.traverse(x => { if (x.material){ x.material.depthTest = false; x.renderOrder = 21; } });
    g.add(arrow);
  });
  (f.lights || []).forEach(s => {
    const c = new T.Color(...(s.colour || [255, 200, 140]).map(x => x / 255));
    const bulb = new T.Mesh(new T.SphereGeometry(2 * k, 12, 8), new T.MeshBasicMaterial({color: c, depthTest: false}));
    bulb.position.set(...s.p); bulb.renderOrder = 20; g.add(bulb);
    const l = new T.PointLight(c, 1.6, s.radius || 300, 1.4); l.position.set(...s.p); g.add(l);
  });
  // (a glow spot's reach is drawn only while Glow is chosen: otherwise the glow itself is what's seen)
  if (MODF.tool === 'glow') (f.glows || []).forEach(s => {
    const ring = new T.Mesh(new T.SphereGeometry(Math.max(1, s.size || 6), 14, 10),
      new T.MeshBasicMaterial({color: new T.Color(...(s.colour || [255, 120, 40]).map(x => x / 255)), wireframe: true, transparent: true, opacity: 0.35, depthTest: false}));
    ring.position.set(...s.p); ring.renderOrder = 20; g.add(ring);
  });
  MODF.drawn = g;
  MODMV.scene.add(g);
  modmDraw();
}

// (a click on the model with a button chosen puts one there)
function modfPlace(e){
  const h = modmHit(e);
  if (!h) return toast('Click on the model', 'err');
  const f = modfFit(), p = h.point.toArray().map(x => Math.round(x * 10) / 10), t = MODF.tool;
  if (['sit', 'sleep', 'lean'].includes(t)){
    // (facing the camera, a quarter turn at a time: the usual way a seat is looked at while making it)
    const c = MODMV.cam.position, a = Math.atan2(c.x - p[0], c.y - p[1]) * 180 / Math.PI;
    (f.spots = f.spots || []).push({p, kind: t, facing: ((Math.round(a / 90) * 90) % 360 + 360) % 360, sides: ['front']});
    modfChanged(false);
  } else if (t === 'light'){
    f.lights = [{p, colour: [255, 200, 140], radius: 300}];
    MODF.tool = '';
    modfChanged(false);
  } else if (t === 'glow'){
    const last = (f.glows || []).slice(-1)[0];
    (f.glows = f.glows || []).push({p, size: last ? last.size : 6, colour: last ? last.colour.slice() : [255, 120, 40], bright: last ? last.bright : 2});
    modfChanged(true);
  }
}

(() => {
  // (the view's clicks: with a button chosen, a click (not a drag) puts one there; dragging still turns the view)
  const init = modmViewInit;
  modmViewInit = function(cv){
    init(cv);
    if (cv.dataset.mf) return;
    cv.dataset.mf = '1';
    cv.addEventListener('pointerdown', e => {
      MODF.down = MODF.tool && e.button === 0 ? [e.clientX, e.clientY] : null;
      if (MODF.down){ MODF.was = MODM.tool; MODM.tool = 'orbit'; }      // (a drag turns the view: nothing sculpted)
    }, true);
    cv.addEventListener('pointerup', e => {
      const d = MODF.down; MODF.down = null;
      if (!d) return;
      MODM.tool = MODF.was;
      if (Math.hypot(e.clientX - d[0], e.clientY - d[1]) < 5) modfPlace(e);
    }, true);
  };
  const scene = modmScene;
  modmScene = function(){
    const r = scene.apply(this, arguments);
    // (glow at full strength here: the Render Window dims glow by day, but this view shows what the glow map does)
    if (MODMV.model && MODM.last) MODMV.model.children.forEach((m, i) => {
      const sh = MODM.last.shapes[i];
      if (sh && sh.glow && m.material && !m.userData.hull){ m.material.emissiveIntensity = 1;          // (its own material: a preview's glow map has a path of its own)
        texture(sh.glow).then(() => modmDraw()); }
    });
    modfDraw();
    return r;
  };
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && MODF.tool && document.querySelector('#mmk.on')){
      MODF.tool = ''; const s = document.querySelector('#mmk .mm-side'); if (s) modfSection(s); modfDraw();
      e.stopPropagation();
    }
  }, true);
  const css = document.createElement('style');
  css.textContent = `#mmk .mf-tools button{min-width:0}
  #mmk .mf-row{border:1px solid var(--line);border-radius:4px;padding:4px 6px;margin:4px 0}
  #mmk .mf-top{display:flex;align-items:center;gap:4px}#mmk .mf-top b{flex:1;min-width:0;white-space:nowrap}
  #mmk .mf-top label,#mmk .mf-more label{display:flex;align-items:center;gap:2px}
  #mmk .mf-top input[type=number]{width:52px}#mmk .mf-more{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:3px}
  #mmk .mf-more input[type=number]{width:56px}#mmk .mf-more input[type=color]{width:34px;height:20px;padding:0}
  #mmk .mf-sides{display:flex;gap:6px}#mmk .mf-sides label{gap:2px}`;
  document.head.appendChild(css);
})();

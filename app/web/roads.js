// ---------- Road along a line (6 Dec 2026; roadserve.py, POST /api/road) ----------
// World › Road along a line… (Shift+U, right-click › Tools): click points on the ground in the Render Window, then
// Preview (the pieces' outlines drawn on the ground, nothing changed) and Lay: the game's own road pieces along the
// line, turned and pitched as the game lays them, the ground bedded under them, plants under the stone taken up,
// boardwalks over shallow water, one Undo. Path paints the ground with a dirt path and stones along it instead.
// Bench (slopeserve.py, POST /api/ground/path) only shapes the ground: a level-across bench along the line at an even
// grade, cut and banked, the game's cliff rocks on faces past ~35 degrees. Switchbacks: a way too steep zigzags up.
const RD = {pts: [], on: false, kind: 'road', look: 'auto', follow: true, grade: 20, wade: 160, width: 320, bench: 972, zig: true, plan: null,
            line: null, marks: null, outline: null, busy: false};
const rdBox = document.createElement('div');
rdBox.className = 'rd';
panel('roads', 'Road along a line', 'map', rdBox, []);
{
  const st = document.createElement('style');
  st.textContent = `
.rd{display:flex;flex-direction:column;gap:7px;padding:8px;min-height:0}
.rd-set{display:grid;grid-template-columns:118px 1fr;gap:5px 8px;align-items:center}
.rd-set label{color:var(--muted)}
.rd-set input[type=number]{width:72px}
.rd-acts{display:flex;gap:6px;flex-wrap:nowrap}
.rd-acts .on{border-color:var(--accent);color:var(--accent)}
.rd-sum{min-height:54px;color:var(--muted);font-size:12px;line-height:1.45}
.rd-sum b{color:var(--fg);font-weight:600}
`;
  document.head.appendChild(st);
}

function rdDraw(){
  const sel = (cls, v, opts) => `<select class="${cls}">` + opts.map(([k, l]) => `<option value="${k}"${k === v ? ' selected' : ''}>${l}</option>`).join('') + '</select>';
  rdBox.innerHTML = '<div class="rd-set">' +
    `<label title="Road: the game's road pieces, the ground bedded under them. Path: the ground painted as a dirt path, with stones along it. Bench: only the ground, cut and banked level across along the line at an even slope, rock on faces too steep to leave bare">Kind</label>${sel('rd-kind', RD.kind, [['road', 'Road'], ['path', 'Path'], ['bench', 'Bench (ground only)']])}` +
    `<label title="Which of the game's road pieces: Auto takes what the game's roads near the line are made of">Look</label>${sel('rd-look', RD.look, [['auto', 'Auto'], ['stone', 'Stone'], ['snow', 'Snow'], ['reach', 'Reach dirt'], ['rift', 'Rift dirt']])}` +
    `<label title="Find a way over the ground between the points: round steep slopes, deep water and buildings. Off: along the points as clicked">Follow the ground</label><input type="checkbox" class="rd-follow"${RD.follow ? ' checked' : ''}>` +
    `<label title="The steepest the road climbs, rise over run in percent (20 is about 11 degrees; the game's roads seldom pass 20)">Steepest %</label><input type="number" class="rd-grade" min="3" max="60" step="1" value="${RD.grade}">` +
    `<label title="Water this deep or less is crossed on boardwalks, as Morthal's; deeper is gone round">Boardwalk depth</label><input type="number" class="rd-wade" min="0" max="2000" step="10" value="${RD.wade}">` +
    (RD.kind === 'bench' ? `<label title="The bench's width (a road piece is 972)">Bench width</label><input type="number" class="rd-bench" min="64" max="4096" step="16" value="${RD.bench}">`
      : `<label title="A path's width">Path width</label><input type="number" class="rd-width" min="128" max="1500" step="16" value="${RD.width}">`) +
    `<label title="A way steeper than Steepest % even when gone round zigzags up: legs at that slope, level turns, cut into the hill, rock on faces too steep to leave bare">Switchbacks</label><input type="checkbox" class="rd-zig"${RD.zig ? ' checked' : ''}>` +
    '</div><div class="rd-acts">' +
    `<button class="rd-draw${RD.on ? ' on' : ''}" title="Click points on the ground in the Render Window (Backspace takes the last one back, Esc stops)">${icon('map')} Points</button>` +
    '<button class="rd-clear" title="Forget the points">Clear</button>' +
    `<button class="rd-prev" title="Work it out and draw where the pieces go: nothing changes"${RD.pts.length < 2 || RD.busy ? ' disabled' : ''}>Preview</button>` +
    `<button class="rd-lay" title="Lay it: one Undo"${RD.pts.length < 2 || RD.busy ? ' disabled' : ''}>Lay</button></div>` +
    `<div class="rd-sum">${rdSummary()}</div>`;
  const on = (c, ev, f) => { const el = rdBox.querySelector(c); if (el) el[ev] = f; };
  on('.rd-kind', 'onchange', e => { RD.kind = e.target.value; rdForget(); });
  on('.rd-look', 'onchange', e => { RD.look = e.target.value; rdForget(); });
  on('.rd-follow', 'onchange', e => { RD.follow = e.target.checked; rdForget(); });
  on('.rd-grade', 'onchange', e => { RD.grade = Math.max(3, Math.min(60, +e.target.value || 20)); rdForget(); });
  on('.rd-wade', 'onchange', e => { RD.wade = Math.max(0, Math.min(2000, +e.target.value || 0)); rdForget(); });
  on('.rd-width', 'onchange', e => { RD.width = Math.max(128, Math.min(1500, +e.target.value || 320)); rdForget(); });
  on('.rd-bench', 'onchange', e => { RD.bench = Math.max(64, Math.min(4096, +e.target.value || 972)); rdForget(); });
  on('.rd-zig', 'onchange', e => { RD.zig = e.target.checked; rdForget(); });
  on('.rd-draw', 'onclick', () => rdPointing(!RD.on));
  on('.rd-clear', 'onclick', () => { RD.pts = []; rdForget(); rdLine(); });
  on('.rd-prev', 'onclick', () => rdGo(true));
  on('.rd-lay', 'onclick', () => rdGo(false));
}
function rdSummary(){
  if (RD.busy) return 'Working it out…';
  const p = RD.plan;
  if (!p) return RD.pts.length < 2 ? (RD.pts.length ? '1 point: click the next one.' : 'Click Points, then points on the ground.')
    : RD.pts.length + ' points. Preview shows where the pieces go.';
  const bits = [`<b>${(p.length / 4096).toFixed(1)} cells</b> long`];
  if (p.grade !== undefined && p.pieces === undefined){
    bits.push(`grade <b>${Math.round(p.grade * 100)}%</b>`, `cut <b>${p.most_cut}</b>`, `fill <b>${p.most_fill}</b>`);
    if (p.walls) bits.push(`<b>${p.walls}</b> rocks on steep faces`);
    let s = bits.join(', ') + '.';
    if (p.warning) s += ' ' + esc(p.warning);
    return s;
  }
  if (p.switchback_turns) bits.push(`<b>${p.switchback_turns}</b> switchback turns`);
  if (p.walls) bits.push(`<b>${p.walls}</b> rocks on steep faces`);
  if (p.pieces) bits.push(`<b>${p.pieces}</b> road pieces`);
  if (p.boardwalks) bits.push(`<b>${p.boardwalks}</b> boardwalks`);
  if (p.chunks) bits.push(`<b>${p.chunks}</b> stones`);
  bits.push(`steepest <b>${Math.round(p.steepest * 100)}%</b>`, `${p.look}`);
  let s = bits.join(', ') + '.';
  if (p.cleared) s += ` ${p.cleared} plants taken up.`;
  if (p.in_the_way_count) s += ` <span title="${esc((p.in_the_way || []).map(t => t.what).join(', '))}">${p.in_the_way_count} things in the way</span>.`;
  if (p.crosses_road_pieces) s += ` Crosses ${p.crosses_road_pieces} road pieces already there.`;
  if (p.not_placed) s += ` ${p.not_placed} pieces fall where there's no cell.`;
  return s;
}
function rdForget(){ RD.plan = null; rdOutline(); rdDraw(); }
function rdPointing(on){
  RD.on = !!on;
  if (RD.on){
    if (!OUT.world){ RD.on = false; toast('Open a place outside first: roads go on the ground'); }
    else toast('Click points on the ground (Backspace: the last one back, Esc: stop)');
  }
  rdDraw();
}
// (the points and the line between them, on the ground)
function rdLine(){
  if (RD.line){ W.scene.remove(RD.line); RD.line.geometry.dispose(); RD.line = null; }
  if (RD.marks){ W.scene.remove(RD.marks); RD.marks.geometry.dispose(); RD.marks = null; }
  if (!RD.pts.length || !W.scene) return;
  const pos = RD.pts.flatMap(p => [p[0], p[1], p[2] + 24]);
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  RD.line = new T.Line(g, new T.LineBasicMaterial({color: 0xffd27a, depthTest: false, transparent: true, opacity: 0.95}));
  RD.line.renderOrder = 10; W.scene.add(RD.line);
  const mg = new T.BufferGeometry(); mg.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  RD.marks = new T.Points(mg, new T.PointsMaterial({color: 0xffd27a, size: 9, sizeAttenuation: false, depthTest: false}));
  RD.marks.renderOrder = 11; W.scene.add(RD.marks);
}
// (Preview: each piece's outline on the ground; boardwalks and stones as their own)
function rdOutline(){
  if (RD.outline){ W.scene.remove(RD.outline); RD.outline.geometry.dispose(); RD.outline = null; }
  const p = RD.plan; if (!p || !W.scene) return;
  const seg = [];
  for (const q of p.plan || []){
    const [x, y, z, , , rz] = q.p;
    const c = Math.cos(rz), s = Math.sin(rz);
    // (a road runs along its own +Y, a boardwalk along +X; world = (lx c + ly s, -lx s + ly c))
    const hw = q.kind === 'walk' ? 405 : q.kind === 'chunk' ? 80 : q.kind === 'wall' ? 400 * (q.s || 1) : 486, hl = q.kind === 'walk' ? 120 : q.kind === 'chunk' ? 80 : q.kind === 'wall' ? 400 * (q.s || 1) : q.edid.includes('Long') ? 1024 : 512;
    const pts = [[-hw, -hl], [hw, -hl], [hw, hl], [-hw, hl]].map(([lx, ly]) => [x + lx * c + ly * s, y - lx * s + ly * c, z + 30]);
    for (let i = 0; i < 4; i++) seg.push(...pts[i], ...pts[(i + 1) % 4]);
  }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(seg, 3));
  RD.outline = new T.LineSegments(g, new T.LineBasicMaterial({color: 0x7ad0ff, depthTest: false, transparent: true, opacity: 0.85}));
  RD.outline.renderOrder = 10; W.scene.add(RD.outline);
}
async function rdGo(preview){
  if (RD.pts.length < 2 || RD.busy) return;
  if (!OUT.world){ toast('Open a place outside first'); return; }
  RD.busy = true; rdDraw();
  const bench = RD.kind === 'bench';
  const body = bench ? {world: OUT.world, points: RD.pts.map(p => [Math.round(p[0]), Math.round(p[1])]), width: RD.bench, preview}
    : {world: OUT.world, points: RD.pts.map(p => [Math.round(p[0]), Math.round(p[1])]), kind: RD.kind, look: RD.look,
       follow: RD.follow, max_grade: RD.grade / 100, wade: RD.wade, width: RD.width, switchbacks: RD.zig, preview};
  busyStart(bench ? (preview ? 'Working out the bench' : 'Shaping the ground') : preview ? 'Working out the road' : 'Laying the road');
  try {
    const r = await send(bench ? '/api/ground/path' : '/api/road', body);
    RD.busy = false;
    if (preview){ RD.plan = r; rdOutline(); rdDraw(); return; }
    RD.plan = null; RD.pts = []; rdOutline(); rdLine(); rdPointing(false);
    toast(bench ? `Shaped: ${(r.length / 4096).toFixed(1)} cells long, grade ${Math.round(r.grade * 100)}%` + (r.walls ? `, ${r.walls} rocks` : '') + (r.warning ? '. ' + r.warning : '')
      : `Laid: ${r.pieces + r.boardwalks + r.chunks + (r.walls || 0)} pieces, ${(r.length / 4096).toFixed(1)} cells long` + (r.in_the_way_count ? `; ${r.in_the_way_count} things in the way` : ''));
    const ch = new Set((r.changed_cells || []).map(([x, y]) => x + ',' + y));
    for (const c of OUT.cells.values()) if (ch.has(c.x + ',' + c.y)) c.groundTouched = true;   // (their ground drawn again)
    await refresh(r.keys);
  } catch (e){ RD.busy = false; rdDraw(); fail(e); }
  finally { busyEnd(); }
}
function rdOpen(){ openPanel('roads'); rdDraw(); }

(() => {
  if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('roads')) && !DOCK.layout.float.roads &&
      !DOCK.layout.closed.includes('roads')) DOCK.layout.closed.push('roads');
  rdDraw();
  addEventListener('pointerdown', e => {
    if (!RD.on || e.button !== 0 || !W.ren || e.target !== W.ren.domElement || e.ctrlKey || e.altKey || e.shiftKey || W.placing) return;
    const hits = ray(e).intersectObjects(W.lands ? [...W.lands] : [], true);
    if (!hits.length){ toast('Click on the ground'); return; }
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    const h = hits[0].point;
    RD.pts.push([h.x, h.y, h.z]); RD.plan = null; rdOutline(); rdLine(); rdDraw();
  }, true);
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if (RD.on && e.key === 'Escape'){ rdPointing(false); return; }
    if (RD.on && e.key === 'Backspace' && RD.pts.length){ e.preventDefault(); e.stopPropagation(); RD.pts.pop(); rdForget(); rdLine(); return; }
    if (e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey && (e.key || '').toLowerCase() === 'u'){ e.preventDefault(); e.stopPropagation(); rdOpen(); }
  }, true);
  const world = (MENUS.find(m => m[0] === 'World') || [])[1];
  if (world) world.push({label: 'Road along a line…', key: 'Shift+U', run: rdOpen});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Road along a line…', icon: 'map', group: 'Tools', key: 'Shift+U', run: rdOpen});
    return E;
  };
  const ks = KEY_SHEET.find(g => g[0] === 'Editing');
  if (ks) ks[1].push(['Shift+U', 'Road along a line: click points on the ground, then Preview and Lay']);
})();

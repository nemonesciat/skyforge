// ---------- World › Dress the whole world… (worlddressserve.py, POST/GET /api/world/dress) ----------
// A world made from a height map gets its trees, plants and rocks over every cell, by bands of height over the sea,
// each band as a region of the game has them; one's own things (a palette) can stand in for a family. Preview works
// out a sample and says what the whole world would get; Dress runs as a job (a bar says how far) and is one Undo.
// The things live in a file of their own; each is still selected, moved and deleted like any placed thing.
const WD = {bands: null, regions: null};

function wdRow(b){
  const opts = (WD.regions || []).map(r => `<option value="${esc(r.key)}"${r.key === b.region ? ' selected' : ''}>${esc(r.name)}</option>`).join('');
  const pal = Object.entries(b.palette || {}).map(([k, w]) => `${k} ${w}`).join(', ');
  const num = (k, v, tip) => `<input class="wd-n" data-k="${k}" value="${v === undefined || v === null ? '' : v}" title="${esc(tip)}">`;
  return `<tr><td><select class="wd-reg">${opts}</select></td>` +
    `<td>${num('from', b.from, 'From this height over the sea (empty: from the lowest)')}</td>` +
    `<td>${num('to', b.to, 'Up to this height over the sea (empty: to the top)')}</td>` +
    `<td>${num('fade', b.fade ?? 500, 'How far past its ends a band thins out')}</td>` +
    `<td>${num('density', b.density ?? 1, '1 = as thick as the game\'s region')}</td>` +
    `<td>${num('wade', b.wade ?? 0, 'How deep in water things may stand')}</td>` +
    `<td><input class="wd-pal" value="${esc(pal)}" title="Your own things instead of a family of the region's: editor IDs with a weight, e.g. BMD_TreeHist01 2, BMD_PlantReed01 5"></td>` +
    `<td><button class="wd-x" title="Remove this band">×</button></td></tr>`;
}

function wdRead(box){
  const bands = [];
  for (const tr of box.querySelectorAll('tbody tr')){
    const b = {region: tr.querySelector('.wd-reg').value};
    for (const i of tr.querySelectorAll('.wd-n')){ const v = i.value.trim(); if (v !== '' && !isNaN(+v)) b[i.dataset.k] = +v; }
    const pal = {};
    for (const part of tr.querySelector('.wd-pal').value.split(',')){
      const m = part.trim().match(/^(\S+)\s+([\d.]+)$/) || part.trim().match(/^(\S+)$/);
      if (m) pal[m[1]] = m[2] ? +m[2] : 1;
    }
    if (Object.keys(pal).length) b.palette = pal;
    bands.push(b);
  }
  const keep = box.querySelector('.wd-keep').value.split('\n').map(l => l.trim().split(/[\s,]+/).map(Number))
    .filter(a => a.length === 4 && a.every(v => !isNaN(v)));
  return {bands, keep_out: keep, seed: +box.querySelector('.wd-seed').value || 0};
}

const wdTime = s => s < 90 ? Math.max(1, Math.round(s)) + ' s' : 'about ' + Math.round(s / 60) + ' min';
const wdSize = mb => mb < 1 ? Math.max(1, Math.round(mb * 1024)) + ' KB' : mb.toFixed(1) + ' MB';

function wdSaid(r){
  const n = v => Math.round(v).toLocaleString();
  const fam = f => Object.entries(f).map(([k, v]) => `${n(v)} ${k}${v === 1 ? '' : 's'}`).join(', ');
  return `<p>About <b>${n(r.things)}</b> things over ${n(r.cells)} cells (${r.per_land_cell} a cell), from ${r.sampled} of ` +
    `${r.tiles} pieces of 4 × 4 cells.</p><ul>` + r.bands.map(b => `<li>${esc(b.name)}: ${n(b.things)} (${fam(b.families)})</li>`).join('') +
    `</ul><p class="note">Commonest: ${r.kinds.slice(0, 6).map(k => esc(k.edid) + ' ' + n(k.things)).join(', ')}. ${wdTime(r.seconds)} to make; ` +
    `its file ~${wdSize(r.file_mb)}; the plugin grows ~${wdSize(r.plugin_mb)} when saved.</p>`;
}

async function wdOpen(){
  const world = typeof OUT !== 'undefined' && OUT.world;
  if (!world || !world.startsWith('+C')) return toast('Go outside into a world of your own made from a height map first');
  try { WD.regions = (await get('/api/landgen/regions')).regions || []; } catch (e){ WD.regions = []; }
  if (!WD.regions.length) return toast('Skyforge hasn\'t learnt the game\'s land yet: Tools › Learn the game’s land (about 3 minutes, once)', 'info', 8000);
  const box = document.createElement('div');
  const like = word => (WD.regions.find(r => r.name === word) || WD.regions[0]).key;
  const bands = WD.bands || [{region: like('Tundra'), to: 600}, {region: like('Pine forest'), from: 600}];
  box.innerHTML = `<p class="note">Trees, plants and rocks over every cell, as the region of each band of height has them. ` +
    `Kept off roads, what you placed, deep water and the areas below. One Undo.</p>` +
    `<table class="wd-t"><thead><tr><th>Like</th><th>From</th><th>To</th><th>Fade</th><th>Thick</th><th>Wade</th><th>Your own</th><th></th></tr></thead>` +
    `<tbody>${bands.map(wdRow).join('')}</tbody></table>` +
    `<div class="wd-row"><button class="wd-add">Add band</button><span class="wd-sp"></span><label title="Another seed: another arrangement">Seed <input class="wd-n wd-seed" value="0"></label></div>` +
    `<label class="fld"><span>Keep clear (x0 y0 x1 y1 in game units, one area a line: where towns will go)</span><textarea class="wd-keep" rows="2"></textarea></label>` +
    `<div class="wd-row"><button class="wd-pre">Preview</button></div><div class="wd-said"></div>`;
  box.querySelector('tbody').addEventListener('click', e => { if (e.target.classList.contains('wd-x')) e.target.closest('tr').remove(); });
  box.querySelector('.wd-add').onclick = () => box.querySelector('tbody').insertAdjacentHTML('beforeend', wdRow({region: WD.regions[0].key}));
  box.querySelector('.wd-pre').onclick = e => pressing(e.target, async () => {
    const said = box.querySelector('.wd-said');
    said.innerHTML = '<p class="note">Working out a sample of the land…</p>';
    const r = await post('/api/world/dress', Object.assign({world, preview: true}, wdRead(box)));
    said.innerHTML = r.error ? `<p class="err">${esc(r.error)}</p>` : wdSaid(r);
  });
  const go = await dialog({title: 'Dress the whole world', width: 720, body: box,
    buttons: [['Cancel', null], ['Dress', b => wdRead(b), true]]});
  if (!go) return;
  WD.bands = go.bands;
  const s = await post('/api/world/dress', Object.assign({world}, go));
  if (s.error) return fail(s.error);
  const label = document.querySelector('#busy > span');
  const r = await busy('Dressing the world', () => new Promise(done => {
    const tick = async () => {
      let p;
      try { p = await get('/api/world/dress'); } catch (e){ setTimeout(tick, 1500); return; }
      if (p.state === 'running'){
        if (label && p.total) label.textContent = `Dressing the world: piece ${Math.min(p.done + 1, p.total)} of ${p.total}` +
          (p.left_seconds ? `, about ${Math.max(1, Math.round(p.left_seconds / 60))} min left` : '');
        setTimeout(tick, 1000);
      } else done(p);
    };
    tick();
  }));
  if (r.state === 'error') return fail(r.error);
  const res = r.result || {};
  if (typeof outsideResync === 'function') await outsideResync();
  if (typeof showEdits === 'function') showEdits(res.edits);
  toast(`${res.label} in ${wdTime(res.seconds)}: its file ${wdSize(res.file_bytes / 1048576)} (one Undo)`, 'ok', 9000);
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Dress the whole world…', run: wdOpen});
}

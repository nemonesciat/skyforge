// ---------- Split plugin and Save a part as its own plugin (File menu; fileserve: split_layout, plugin_split, plugin_part) ----------
// A tester's ideas, 6 Dec 2026. Split: the saved plugin as Core + modules for a FOMOD installer ("export each city
// separately"). Save a part: some of it as a plugin that stands alone, with only what that part needs ("only save the
// records that I want ... without depending on the core"). Both start from one list, sorted for you (the owner: "the
// screen ... should be simplified"): places grouped by the hold they're in, each interior with the place its door opens
// into, records by kind; a group is one row until opened, so a module is given to "Whiterun" once, not cell by cell.
const SPL = {mods: JSON.parse(localStorage.getItem('skyforge-split-mods2') || '[]'), open: {}};

async function splitLayout(){
  if (S.edits && S.edits.dirty) throw new Error('Save first: the saved plugin is what this works from');
  const c = await get('/api/plugin/split/layout');
  if (!c.saved) throw new Error('The plugin isn’t saved yet: there’s nothing to work from');
  // (places: by area; interiors go with the outside cell their door opens into)
  const areas = new Map(), groups = [];
  const cellRows = ((c.groups || []).find(g => g.group === 'Cells') || {rows: []}).rows.filter(r => r.go && r.go.key);
  const byKey = new Map(cellRows.map(r => [r.key, r]));
  for (const r of cellRows){
    const lead = r.follows && byKey.get(r.follows);
    const area = (lead && lead.area) || r.area || 'Other';
    if (!areas.has(area)) areas.set(area, {id: 'area:' + area, title: area, area: true, rows: []});
    areas.get(area).rows.push(r);
  }
  const order = [...areas.values()].sort((a, b) => (a.title === 'Other') - (b.title === 'Other') || b.rows.length - a.rows.length);
  for (const g of c.groups || []){
    if (g.group === 'Cells') continue;
    const rows = (g.rows || []).filter(r => r.go && r.go.key);
    if (rows.length) groups.push({id: 'g:' + g.group, title: g.group, rows});
  }
  return {name: c.name, stem: c.name.replace(/\.es[pml]$/i, ''), groups: order.concat(groups)};
}

function splitCounts(g){
  if (!g.area) return g.rows.length + (g.rows.length === 1 ? ' record' : ' records');
  const inside = g.rows.filter(r => r.interior).length, out = g.rows.length - inside;
  return [out ? out + (out === 1 ? ' cell' : ' cells') : '', inside ? inside + (inside === 1 ? ' interior' : ' interiors') : ''].filter(Boolean).join(' · ');
}

// ---------- Split ----------
async function splitPlugin(){
  let L;
  try { L = await busy('Reading the plugin', splitLayout); } catch (e){ return fail(e.message); }
  if (!L.groups.length) return fail(L.name + ' holds nothing to split');
  const A = {}, O = {};                       // (a group's module; a row's own, when changed by hand)
  const groupOf = new Map(); for (const g of L.groups) for (const r of g.rows) groupOf.set(r.key, g);
  const rowModule = r => O[r.key] || (r.follows && O[r.follows]) || A[groupOf.get(r.key).id] || 'Core';
  const body = document.createElement('div');
  body.className = 'spl';
  const opts = (sel, extra) => (extra ? [`<option value="">${esc(extra)}</option>`] : []).concat(['Core'].concat(SPL.mods).map(m =>
    `<option${m === sel ? ' selected' : ''}>${esc(m)}</option>`)).join('');
  const saveMods = () => localStorage.setItem('skyforge-split-mods2', JSON.stringify(SPL.mods));
  const draw = () => {
    for (const k of Object.keys(A)) if (!SPL.mods.includes(A[k])) delete A[k];
    for (const k of Object.keys(O)) if (O[k] !== 'Core' && !SPL.mods.includes(O[k])) delete O[k];
    const count = m => L.groups.reduce((n, g) => n + g.rows.filter(r => rowModule(r) === m).length, 0);
    body.innerHTML =
      `<div class="spl-mods"><span class="spl-l">Modules</span><span class="spl-chip spl-core" title="Everything not in a module, and what more than one module needs: every module masters it">Core <em>${count('Core')}</em></span>` +
      SPL.mods.map((m, i) => `<span class="spl-chip" data-m="${i}" title="Click to rename">${esc(m)} <em>${count(m)}</em><button class="ib spl-del" data-m="${i}" title="Remove this module (its things go back to Core)">${icon('x')}</button></span>`).join('') +
      `<button class="spl-add" title="A new module">+ Module</button><span class="sp"></span>` +
      `<button class="spl-sug" title="A module for each hold the plugin changes (Whiterun, Solitude…), each place in its hold's; interiors go with the place their door opens into. Records stay in Core">Suggest</button></div>` +
      `<p class="note">Each module becomes ${esc(L.stem)} - <i>name</i>.esp; what's left is ${esc(L.stem)} - Core.esm, which every module needs. A place takes its things with it; an interior goes with the place its door opens into.</p>` +
      '<div class="spl-list">' + L.groups.map(g => {
        const open = !!SPL.open[g.id], mods = new Set(g.rows.map(rowModule));
        const sel = mods.size === 1 ? [...mods][0] : '';
        return `<div class="spl-g" data-g="${esc(g.id)}"><button class="ib spl-fold" title="${open ? 'Fold' : 'Show what’s in it'}">${icon(open ? 'down' : 'chev')}</button>` +
          `<b>${esc(g.title)}</b><em>${esc(splitCounts(g))}</em><select class="spl-gs" title="Put all of it in one module">${opts(sel, sel ? '' : 'mixed')}</select></div>` +
          (open ? g.rows.map(r => `<div class="spl-r" data-k="${esc(r.key)}"><span title="${esc(r.key)}">${esc(r.label || r.key)}</span>` +
            `<em>${esc((r.follows ? 'door to ' + ((L.groups.flatMap(x => x.rows).find(x => x.key === r.follows) || {}).label || 'outside') + ' · ' : '') + (r.sub || ''))}</em>` +
            `<select class="spl-rs">${opts(rowModule(r))}</select></div>`).join('') : '');
      }).join('') + '</div>';
  };
  body.addEventListener('click', async e => {
    const fold = e.target.closest('.spl-fold');
    if (fold){ const id = fold.closest('.spl-g').dataset.g; SPL.open[id] = !SPL.open[id]; draw(); return; }
    const del = e.target.closest('.spl-del');
    if (del){ e.stopPropagation(); SPL.mods.splice(+del.dataset.m, 1); saveMods(); draw(); return; }
    if (e.target.closest('.spl-add')){
      const n = await askText('New module', 'Its name (the file will be ' + L.stem + ' - name.esp)', '');
      if (n && n.trim() && n.trim().toLowerCase() !== 'core' && !SPL.mods.includes(n.trim())){ SPL.mods.push(n.trim()); saveMods(); draw(); }
      return;
    }
    const chip = e.target.closest('.spl-chip[data-m]');
    if (chip){
      const i = +chip.dataset.m, was = SPL.mods[i];
      const n = await askText('Rename module', 'Its new name', was);
      if (n && n.trim() && n.trim() !== was && n.trim().toLowerCase() !== 'core'){
        SPL.mods[i] = n.trim();
        for (const k of Object.keys(A)) if (A[k] === was) A[k] = n.trim();
        for (const k of Object.keys(O)) if (O[k] === was) O[k] = n.trim();
        saveMods(); draw();
      }
      return;
    }
    if (e.target.closest('.spl-sug')){
      for (const g of L.groups){
        if (!g.area || g.title === 'Other' || g.title === 'Interiors') continue;
        if (!SPL.mods.includes(g.title)) SPL.mods.push(g.title);
        A[g.id] = g.title;
      }
      for (const k of Object.keys(O)) delete O[k];
      saveMods(); draw();
    }
  });
  body.addEventListener('change', e => {
    const gs = e.target.closest('.spl-gs');
    if (gs){ const g = L.groups.find(x => x.id === gs.closest('.spl-g').dataset.g); if (gs.value){ A[g.id] = gs.value; for (const r of g.rows) delete O[r.key]; } draw(); return; }
    const rs = e.target.closest('.spl-rs');
    if (rs){ O[rs.closest('.spl-r').dataset.k] = rs.value; draw(); }
  });
  draw();
  const ok = await dialog({title: 'Split ' + L.name, body, width: 640, buttons: [['Split', true, true], ['Cancel', false]]});
  if (!ok) return;
  const modules = {};
  for (const g of L.groups) for (const r of g.rows){ const m = rowModule(r); if (m !== 'Core') (modules[m] = modules[m] || []).push(r.key); }
  if (!Object.keys(modules).length) return fail('Put something in a module first: everything left goes to Core');
  let r;
  try { r = await busy('Splitting ' + L.name, () => send('/api/plugin/split', {modules})); } catch (e){ return; }
  if (!r) return;
  const out = document.createElement('div');
  out.innerHTML = '<p>' + r.files.map(f => `<b>${esc(f.name)}</b>: ${f.records.toLocaleString()} records`).join('<br>') + '</p>' +
    (r.moved.length ? `<p class="note">Moved to Core, as more than one file uses them: ${r.moved.slice(0, 12).map(m => esc((m.edid || m.formid) + ' (' + m.tag + ', from ' + m.from + ')')).join(', ')}${r.moved.length > 12 ? ' and ' + (r.moved.length - 12) + ' more' : ''}.</p>` : '') +
    `<p class="note">In ${esc(r.folder)}. ${esc(L.name)} itself is unchanged. Scripts, voices, meshes and the SEQ file aren't split: Get ready to share packs those.</p>`;
  if (await dialog({title: 'Split into ' + r.files.length + ' files', body: out, width: 560, buttons: [['Show the files', true, true], ['Close', false]]}))
    post('/api/plugin/split/show', {folder: r.folder});
}

// ---------- Save a part as its own plugin ----------
async function savePart(){
  let L;
  try { L = await busy('Reading the plugin', splitLayout); } catch (e){ return fail(e.message); }
  if (!L.groups.length) return fail(L.name + ' holds nothing to take a part of');
  const T = new Set();                       // (the ticked rows' keys)
  const body = document.createElement('div');
  body.className = 'spl';
  let said = '';
  const draw = () => {
    body.innerHTML =
      `<label class="spl-top">Name <input class="dlg-in spl-name" value="${esc(SPL.partName || L.stem + ' - Part')}" title="The new plugin's file name"></label>` +
      `<p class="note">Tick what the new plugin should hold. It takes what those need from ${esc(L.name)} with it (a new chair a house uses, a person who stands there), and nothing else; it needs only ${esc(L.name)}'s own masters, not ${esc(L.name)}. Good for a FOMOD option that stands alone; for options people install together, use Split.</p>` +
      '<div class="spl-list">' + L.groups.map(g => {
        const open = !!SPL.open['p' + g.id], n = g.rows.filter(r => T.has(r.key)).length;
        return `<div class="spl-g" data-g="${esc(g.id)}"><button class="ib spl-fold" title="${open ? 'Fold' : 'Show what’s in it'}">${icon(open ? 'down' : 'chev')}</button>` +
          `<label class="spl-ck"><input type="checkbox" class="spl-gc" ${n === g.rows.length ? 'checked' : ''}>${esc(g.title)}</label>` +
          `<em>${n && n < g.rows.length ? n + ' of ' : ''}${esc(splitCounts(g))}</em></div>` +
          (open ? g.rows.map(r => `<div class="spl-r spl-rp" data-k="${esc(r.key)}"><label class="spl-ck"><input type="checkbox" class="spl-rc" ${T.has(r.key) ? 'checked' : ''}>` +
            `<span title="${esc(r.key)}">${esc(r.label || r.key)}</span></label><em>${esc(r.sub || '')}</em></div>`).join('') : '');
      }).join('') + '</div>' +
      `<div class="spl-said">${said}</div>`;
    body.querySelector('.spl-name').onchange = e => { SPL.partName = e.target.value; };
  };
  const check = async () => {
    if (!T.size){ said = ''; draw(); return; }
    const r = await post('/api/plugin/part', {keys: [...T], name: body.querySelector('.spl-name').value, preview: true});
    said = r.error ? `<p class="err">${esc(r.error)}</p>` :
      `<p class="note"><b>${r.records.toLocaleString()} records</b>: ${r.picked.toLocaleString()} ticked (with what they hold)` +
      (r.needed.length ? `, and ${r.needed.length} more they need: ${r.needed.slice(0, 10).map(n => esc(n.edid || n.formid) + ' (' + n.tag + ')').join(', ')}${r.needed.length > 10 ? '…' : ''}` : '') + '.</p>';
    draw();
  };
  let timer = null;
  const later = () => { clearTimeout(timer); timer = setTimeout(check, 400); };
  body.addEventListener('click', e => {
    const fold = e.target.closest('.spl-fold');
    if (fold){ const id = 'p' + fold.closest('.spl-g').dataset.g; SPL.open[id] = !SPL.open[id]; draw(); }
  });
  body.addEventListener('change', e => {
    const gc = e.target.closest('.spl-gc'), rc = e.target.closest('.spl-rc');
    if (gc){ const g = L.groups.find(x => x.id === gc.closest('.spl-g').dataset.g); for (const r of g.rows) gc.checked ? T.add(r.key) : T.delete(r.key); draw(); later(); }
    if (rc){ const k = rc.closest('.spl-r').dataset.k; rc.checked ? T.add(k) : T.delete(k); draw(); later(); }
  });
  draw();
  const ok = await dialog({title: 'Save a part of ' + L.name, body, width: 640,
    buttons: [['Save the part', () => T.size > 0, true], ['Cancel', false]]});
  if (!ok) return;
  const name = (SPL.partName || L.stem + ' - Part').trim();
  let r;
  try { r = await busy('Saving ' + name, () => send('/api/plugin/part', {keys: [...T], name})); } catch (e){ return; }
  if (!r) return;
  const out = document.createElement('div');
  out.innerHTML = `<p><b>${esc(r.name)}</b>: ${r.records.toLocaleString()} records${r.needed.length ? ` (${r.needed.length} of them needed by what you ticked)` : ''}.</p>` +
    `<p class="note">In ${esc(r.folder)}. ${esc(L.name)} itself is unchanged.</p>`;
  if (await dialog({title: 'Part saved', body: out, width: 520, buttons: [['Show the file', true, true], ['Close', false]]}))
    post('/api/plugin/split/show', {folder: r.folder});
}

{
  const st = document.createElement('style');
  st.textContent = `.spl{display:flex;flex-direction:column;gap:6px;min-height:0}
.spl-top{display:flex;gap:8px;align-items:center}.spl-top input{flex:1}
.spl-mods{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.spl-mods .sp{flex:1}
.spl-l{color:var(--muted);margin-right:2px}
.spl-chip{display:inline-flex;align-items:center;gap:4px;padding:2px 4px 2px 9px;border:1px solid var(--line);border-radius:12px;cursor:pointer;background:var(--panel2)}
.spl-chip em{font-style:normal;color:var(--muted);font-size:11.5px}.spl-core{cursor:default;padding-right:9px}
.spl-chip .ib{width:20px;height:20px}
.spl-list{border:1px solid var(--line);border-radius:5px;max-height:50vh;overflow:auto;background:var(--bg)}
.spl-g{display:flex;align-items:center;gap:8px;padding:4px 8px 4px 4px;border-bottom:1px solid var(--line);background:var(--panel)}
.spl-g b,.spl-g .spl-ck{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.spl-g em,.spl-r em{font-style:normal;color:var(--muted);font-size:11.5px;white-space:nowrap}
.spl-g select{width:130px}
.spl-r{display:grid;grid-template-columns:minmax(0,1fr) auto 130px;gap:8px;align-items:center;padding:2px 8px 2px 34px}
.spl-rp{grid-template-columns:minmax(0,1fr) auto}
.spl-r span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.spl-ck{display:flex;align-items:center;gap:6px;min-width:0}
.spl select{min-width:0}`;
  document.head.appendChild(st);
  const file = (MENUS.find(m => m[0] === 'File') || [])[1];
  if (file){
    file.push({label: 'Split plugin…', run: () => splitPlugin().catch(fail)});
    file.push({label: 'Save a part as its own plugin…', run: () => savePart().catch(fail)});
  }
}

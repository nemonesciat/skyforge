// ---------- Split plugin (File menu; fileserve.plugin_split, splitplugin.py) ----------
// A tester's idea, 6 Dec 2026 ("Modular Save ... export each city separately ... so users can pick and choose which
// modules they want in a FOMOD installer"): the saved plugin written as Core + modules. Name the modules, give each
// cell, world, topic or record a module (or a whole group at once); what's left goes to Core. Skyforge moves what more
// than one needs into Core and says so. The files go to Skyforge's releases folder; the plugin itself is untouched.
const SPL = {mods: localStorage.getItem('skyforge-split-mods') || 'Whiterun, Solitude', pick: {}};

async function splitPlugin(){
  if (S.edits && S.edits.dirty) return fail('Save first: the saved plugin is what gets split');
  const c = await get('/api/plugin/contents');
  if (!c.saved && !(c.groups || []).length) return fail('The plugin isn’t saved yet: there’s nothing to split');
  const groups = (c.groups || []).map(g => ({group: g.group, rows: (g.rows || []).filter(r => r.go && r.go.key)})).filter(g => g.rows.length);
  if (!groups.length) return fail(c.name + ' holds nothing to split');
  const body = document.createElement('div');
  body.className = 'spl';
  const mods = () => SPL.mods.split(',').map(s => s.trim()).filter(s => s && s.toLowerCase() !== 'core');
  const opts = sel => ['Core'].concat(mods()).map(m => `<option${m === sel ? ' selected' : ''}>${esc(m)}</option>`).join('');
  const draw = () => {
    const ms = mods();
    for (const k of Object.keys(SPL.pick)) if (!ms.includes(SPL.pick[k])) delete SPL.pick[k];
    body.innerHTML = `<label class="spl-top">Modules <input class="spl-mods" value="${esc(SPL.mods)}" title="The module files to make, by name, with commas between: each becomes ${esc(c.name.replace(/\.es[pml]$/i, ''))} - <name>.esp"></label>` +
      `<p class="note">Everything left on Core goes into ${esc(c.name.replace(/\.es[pml]$/i, ''))} - Core.esm, which every module needs. A cell takes its things with it, a world its cells, a topic its responses.</p>` +
      '<div class="spl-list">' + groups.map((g, gi) => `<div class="spl-g"><b>${esc(g.group)}</b><select data-g="${gi}" title="Put the whole group in one module"><option value="">All to…</option>${opts('')}</select></div>` +
        g.rows.map((r, ri) => `<div class="spl-r"><span title="${esc(r.key)}">${esc(r.label || r.key)}</span><em>${esc(r.sub || '')}</em>` +
          `<select data-g="${gi}" data-r="${ri}">${opts(SPL.pick[r.go.key] || 'Core')}</select></div>`).join('')).join('') + '</div>';
    body.querySelector('.spl-mods').onchange = e => { SPL.mods = e.target.value; localStorage.setItem('skyforge-split-mods', SPL.mods); draw(); };
    body.querySelectorAll('select').forEach(s => s.onchange = () => {
      const g = groups[+s.dataset.g];
      const set = (r, m) => { if (m === 'Core') delete SPL.pick[r.go.key]; else SPL.pick[r.go.key] = m; };
      if (s.dataset.r === undefined){ if (s.value) g.rows.forEach(r => set(r, s.value)); draw(); }
      else set(g.rows[+s.dataset.r], s.value);
    });
  };
  draw();
  const ok = await dialog({title: 'Split ' + c.name, body, width: 560, buttons: [['Split', true, true], ['Cancel', false]]});
  if (!ok) return;
  const modules = {};
  for (const [k, m] of Object.entries(SPL.pick)) (modules[m] = modules[m] || []).push(k);
  if (!Object.keys(modules).length) return fail('Put something in a module first: everything left goes to Core');
  let r;
  try { r = await busy('Splitting ' + c.name, () => send('/api/plugin/split', {modules})); } catch (e){ return; }
  if (!r) return;
  const out = document.createElement('div');
  out.innerHTML = '<p>' + r.files.map(f => `<b>${esc(f.name)}</b>: ${f.records.toLocaleString()} records`).join('<br>') + '</p>' +
    (r.moved.length ? `<p class="note">Moved to Core, as more than one file uses them: ${r.moved.slice(0, 12).map(m => esc((m.edid || m.formid) + ' (' + m.tag + ', from ' + m.from + ')')).join(', ')}${r.moved.length > 12 ? ' and ' + (r.moved.length - 12) + ' more' : ''}.</p>` : '') +
    `<p class="note">In ${esc(r.folder)}. ${esc(c.name)} itself is unchanged. Scripts, voices, meshes and the SEQ file aren't split: Get ready to share packs those.</p>`;
  if (await dialog({title: 'Split into ' + r.files.length + ' files', body: out, width: 560, buttons: [['Show the files', true, true], ['Close', false]]}))
    post('/api/plugin/split/show', {folder: r.folder});
}

{
  const st = document.createElement('style');
  st.textContent = `.spl{display:flex;flex-direction:column;gap:6px;min-height:0}
.spl-top{display:flex;gap:8px;align-items:center}.spl-top input{flex:1}
.spl-list{border:1px solid var(--line);border-radius:5px;max-height:50vh;overflow:auto;background:var(--bg)}
.spl-g{display:flex;align-items:center;gap:8px;padding:5px 8px;border-bottom:1px solid var(--line);background:var(--panel)}
.spl-g b{flex:1}
.spl-r{display:grid;grid-template-columns:minmax(0,1fr) auto 130px;gap:8px;align-items:center;padding:2px 8px 2px 16px}
.spl-r span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.spl-r em{font-style:normal;color:var(--muted);font-size:11.5px;white-space:nowrap}
.spl select{min-width:0}`;
  document.head.appendChild(st);
  const file = (MENUS.find(m => m[0] === 'File') || [])[1];
  if (file) file.push({label: 'Split plugin…', run: () => splitPlugin().catch(fail)});
}

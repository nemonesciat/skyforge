// ---------- Game settings (GMST): the game's tuning values, as the CK's Gameplay › Settings ----------
// Edit › Game settings. Every setting by its name, its value (whole number, decimal, text or true/false: the name's
// first letter says which, i f s b) and the game's own value beside it. A change is made where it stands: one Undo,
// an override in your plugin at Save. "Only changed" shows those that differ from the game's.
async function gameSettings(){
  let data;
  try { data = await busy('Reading game settings', () => get('/api/gmst')); } catch (e){ fail(e); return; }
  let q = localStorage.getItem('skyforge-gm-q') || '', only = localStorage.getItem('skyforge-gm-only') === '1';
  const LIMIT = 300;
  const box = document.createElement('div');
  box.className = 'gm';
  box.innerHTML = `<div class="gm-top"><div class="filter">${icon('search')}<input class="gm-q" placeholder="Find a setting" spellcheck="false" data-noenter value="${esc(q)}"></div>` +
    `<label class="gm-only" title="Only those whose value differs from the game's own"><input type="checkbox" ${only ? 'checked' : ''}>Only changed</label></div>` +
    `<div class="gm-head"><span>Setting</span><span>Value</span><span>Game's</span><span></span></div><div class="gm-list"></div>` +
    `<div class="gm-foot"><span class="note">Each change is one Undo, saved into your plugin as an override</span><span class="gm-count"></span></div>`;
  const list = box.querySelector('.gm-list');
  const show = (s, v) => v === null || v === undefined ? '' : s.kind === 'float' ? String(+(+v).toPrecision(7)) : s.kind === 'bool' ? (+v ? 'True' : 'False') : String(v);
  const control = (s, n) => s.kind === 'bool'
    ? `<select data-n="${n}"><option value="0" ${+s.value ? '' : 'selected'}>False</option><option value="1" ${+s.value ? 'selected' : ''}>True</option></select>`
    : `<input data-n="${n}" data-noenter ${s.kind === 'text' ? '' : `type="number" step="${s.kind === 'int' ? 1 : 'any'}"`} value="${esc(show(s, s.value))}" spellcheck="false">`;
  let shown = [];
  const draw = () => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = data.settings.filter(s => (!only || s.changed) &&
      words.every(w => s.edid.toLowerCase().includes(w) || (s.kind === 'text' && String(s.value).toLowerCase().includes(w))));
    shown = hits.slice(0, LIMIT);
    list.innerHTML = shown.map((s, n) => `<div class="gm-row${s.changed ? ' ch' : ''}" title="${esc(s.edid)} · ${esc(s.kind)} · from ${esc(s.plugin)}">` +
      `<span class="gm-name">${esc(s.edid)}</span><span class="gm-v">${control(s, n)}</span>` +
      `<span class="gm-game" title="The game's own value">${esc(show(s, s.game))}</span>` +
      `<span>${s.edited ? `<button class="ib" data-back="${n}" title="Back to how it was before your changes">${icon('revert')}</button>` : ''}</span></div>`).join('') ||
      `<div class="empty-note">${only ? 'No setting differs from the game\'s' : 'Nothing found'}</div>`;
    box.querySelector('.gm-count').textContent = (hits.length > LIMIT ? `${LIMIT} of ${hits.length} shown: type to narrow` : `${hits.length} settings`);
    for (const el of list.querySelectorAll('[data-n]')){
      const s = shown[+el.dataset.n];
      el.onkeydown = e => { if (e.key === 'Enter'){ e.preventDefault(); el.blur(); } };
      el.onchange = async () => {
        const v = s.kind === 'text' ? el.value : s.kind === 'float' ? parseFloat(el.value) : parseInt(el.value);
        if (s.kind !== 'text' && isNaN(v)){ el.value = show(s, s.value); return; }
        const got = await post('/api/record/edit', {key: s.key, set: {DATA: v}, label: 'Game setting ' + s.edid});
        if (got.error){ el.value = show(s, s.value); return fail(got.error); }
        showEdits(got.edits);
        s.value = v; s.edited = true;
        s.changed = s.kind === 'float' ? Math.fround(v) !== Math.fround(s.game) : String(v) !== String(s.game);
        const row = el.closest('.gm-row');
        row.classList.toggle('ch', s.changed);
        if (!row.querySelector('[data-back]')){ row.lastElementChild.innerHTML = `<button class="ib" data-back="${el.dataset.n}" title="Back to how it was before your changes">${icon('revert')}</button>`; wireBack(); }
      };
    }
    wireBack();
  };
  const wireBack = () => {
    for (const b of list.querySelectorAll('[data-back]')) b.onclick = async () => {
      const s = shown[+b.dataset.back];
      const got = await post('/api/record/revert', {key: s.key});
      if (got.error) return fail(got.error);
      showEdits(got.edits);
      const fresh = await get('/api/gmst').catch(() => null);
      if (fresh) data = fresh;
      draw();
    };
  };
  const qi = box.querySelector('.gm-q');
  let timer = null;
  qi.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { q = qi.value; localStorage.setItem('skyforge-gm-q', q); draw(); }, 120); };
  box.querySelector('.gm-only input').onchange = e => { only = e.target.checked; localStorage.setItem('skyforge-gm-only', only ? '1' : '0'); draw(); };
  draw();
  await dialog({title: 'Game settings', body: box, width: 760, buttons: [['Close', true]]});
}
(() => {
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Skyrim settings…');
  edit.splice(at + 1, 0, {label: 'Game settings…', run: gameSettings});
})();

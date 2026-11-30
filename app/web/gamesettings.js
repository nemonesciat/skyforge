// ---------- Skyrim settings: Skyrim.ini and SkyrimPrefs.ini in plain words (gamesettings.py) ----------
// Edit > Skyrim settings. The well-known settings by group, every other line under All settings with its real name.
// Save writes only what changed (the old files kept in backups/ini); nothing is written while Skyrim runs.
async function skyrimSettings(){
  let data;
  try { data = await get('/api/gamesettings'); } catch (e){ fail(e); return; }
  const changes = new Map();                    // 'file|section|key' -> {file, section, key, value}
  const tabs = data.known.filter(g => g.items.length).map(g => g.group).concat(['All settings']);
  let tab = localStorage.getItem('skyforge-gs-tab') || tabs[0], q = '';
  if (!tabs.includes(tab)) tab = tabs[0];
  const box = document.createElement('div');
  box.className = 'gs';
  const id = (f, s, k) => f + '|' + s.toLowerCase() + '|' + k.toLowerCase();
  const valueOf = (f, s, k, v) => { const c = changes.get(id(f, s, k)); return c ? c.value : v; };
  const set = (f, s, k, v, was) => {
    if (String(v) === String(was)) changes.delete(id(f, s, k)); else changes.set(id(f, s, k), {file: f, section: s, key: k, value: v});
    box.querySelector('.gs-count').textContent = changes.size ? changes.size + ' to save' : '';
  };
  let cur = [];
  const control = it => {
    const n = cur.push(it) - 1;
    const v = valueOf(it.file, it.section, it.key, it.value), name = `${it.file} [${it.section}] ${it.key}`;
    const tip = esc((it.tip ? it.tip + ' · ' : '') + name + (it.missing ? ' (not in the file yet: added on Save)' : ''));
    let c;
    if (it.kind === 'bool') c = `<input type="checkbox" ${+v ? 'checked' : ''}>`;
    else if (it.kind === 'choice') c = `<select>${it.choices.map(([cv, cl]) => `<option value="${esc(String(cv))}" ${String(cv).toLowerCase() === String(v).toLowerCase() ? 'selected' : ''}>${esc(cl)}</option>`).join('')}${it.choices.some(([cv]) => String(cv).toLowerCase() === String(v).toLowerCase()) ? '' : `<option selected value="${esc(v)}">${esc(v)}</option>`}</select>`;
    else if (it.kind === 'float' && it.max !== undefined) c = `<input type="range" min="${it.min}" max="${it.max}" step="${it.step || 0.1}" value="${+v}"><input type="number" class="gs-n" step="${it.step || 0.1}" value="${+v}">`;
    else c = `<input type="${it.kind === 'int' || it.kind === 'float' ? 'number' : 'text'}" class="gs-n" value="${esc(v)}">`;
    return `<div class="gs-row" data-i="${n}" title="${tip}"><span>${esc(it.label)}</span><div class="gs-c">${c}</div></div>`;
  };
  const draw = () => {
    cur = [];
    const known = data.known.find(g => g.group === tab);
    let rows;
    if (known) rows = known.items.map(control).join('');
    else rows = `<div class="filter">${icon('search')}<input class="gs-q" placeholder="Find a setting" value="${esc(q)}" spellcheck="false"></div>` +
      data.files.map(f => f.sections.map(s => {
        const keys = s.keys.filter(([k, v]) => !q || (k + ' ' + s.name + ' ' + v).toLowerCase().includes(q));
        if (!keys.length) return '';
        return `<div class="gs-sec">${esc(f.name)} [${esc(s.name)}]</div>` + keys.map(([k, v]) =>
          control({file: f.name, section: s.name, key: k, label: k, kind: 'text', value: v, tip: ''})).join('');
      }).join('')).join('') || '<div class="empty-note">Nothing found</div>';
    box.innerHTML = `<div class="gs-tabs">${tabs.map(t => `<button class="${t === tab ? 'on' : ''}" data-tab="${esc(t)}">${esc(t)}</button>`).join('')}</div>` +
      `<div class="gs-body">${rows}</div>` +
      `<div class="gs-foot">${data.busy ? `<span class="gs-busy">${icon('warn')} ${esc(data.busy)}</span>` : `<span class="note">Backups kept in backups\\ini</span>`}` +
      (data.last_saved && !data.busy ? `<button class="gs-putback" title="Skyrim's settings files as they were before Skyforge last saved them (${esc(data.last_saved.when)}); the files as they are now are kept in backups too">${icon('undo')} Put back the last save</button>` : '') +
      `<span class="gs-count">${changes.size ? changes.size + ' to save' : ''}</span></div>`;
    const pb = box.querySelector('.gs-putback');
    if (pb) pb.onclick = async () => {
      if (!(await ask('Put back the last save', `Skyrim's ${data.last_saved.files.join(' and ')} go back to how they were before Skyforge saved them on ${data.last_saved.when.replace(/ (\d\d)(\d\d)\d\d$/, ' at $1:$2')}. The files as they are now are kept in backups.`, 'Put back', 'Cancel'))) return;
      const r = await post('/api/gamesettings/putback', {});
      if (r.error) return fail(r.error);
      toast('Put back as they were before the last save: ' + r.files.join(', '), 'ok', 6000);
      box.closest('.dlg-back') && box.closest('.dlg').querySelector('.dlg-f button').click();
      skyrimSettings();
    };
    for (const b of box.querySelectorAll('[data-tab]')) b.onclick = () => { tab = b.dataset.tab; localStorage.setItem('skyforge-gs-tab', tab); draw(); };
    box.querySelectorAll('.gs-row').forEach(row => {
      const it = cur[+row.dataset.i];
      const was = it.missing ? null : it.value;
      const range = row.querySelector('input[type=range]'), num = row.querySelector('.gs-n');
      const cb = row.querySelector('input[type=checkbox]'), sel = row.querySelector('select');
      if (cb) cb.onchange = () => set(it.file, it.section, it.key, cb.checked ? '1' : '0', was);
      if (sel) sel.onchange = () => set(it.file, it.section, it.key, sel.value, was);
      if (range) range.oninput = () => { num.value = range.value; set(it.file, it.section, it.key, range.value, was); };
      if (num) num.onchange = () => { if (range) range.value = num.value; set(it.file, it.section, it.key, num.value, was); };
    });
    const qi = box.querySelector('.gs-q');
    if (qi) qi.oninput = () => { q = qi.value.toLowerCase(); const pos = qi.selectionStart; draw(); const n = box.querySelector('.gs-q'); n.focus(); n.setSelectionRange(pos, pos); };
  };
  draw();
  const ok = await dialog({title: 'Skyrim settings', body: box, width: 720,
    buttons: [['Cancel', false], ['Save', true, true]]});
  if (!ok || !changes.size) return;
  const r = await post('/api/gamesettings', {changes: [...changes.values()]});
  if (r.error){ fail(r.error); return; }
  toast('Skyrim settings saved: ' + r.changed.length + ' changed (the old files are in backups\\ini)', 'ok', 7000);
}
(() => {
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Preferences…');
  edit.splice(at + 1, 0, {label: 'Skyrim settings…', run: skyrimSettings});
})();

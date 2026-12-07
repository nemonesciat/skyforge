// ---------- File › Load order: the game's plugins.txt (loadorder.py) ----------
// Which plugins the game loads and in what order: tick to switch on, drag (or Alt+↑/↓) to move, Sort by masters
// puts each after what it needs. Problems show as you go. Save writes plugins.txt with the old one kept in
// backups\loadorder; Put back restores the one before. Skyforge's own Data dialog follows it on the next load.
// (loProblems and loSort are loadorder.py's problems() and sort(), here so they answer while you drag.)
function loLoadsAs(rows){
  const on = rows.filter(r => r.on && !r.missing);
  return on.filter(r => r.master).concat(on.filter(r => !r.master));
}
function loProblems(rows){
  const order = loLoadsAs(rows), at = new Map(order.map((r, i) => [r.name.toLowerCase(), i]));
  const known = new Map(rows.map(r => [r.name.toLowerCase(), r]));
  const out = new Map();
  const add = (n, t) => { if (!out.has(n)) out.set(n, []); out.get(n).push(t); };
  order.forEach((r, i) => {
    for (const m of r.masters || []){
      const k = known.get(m.toLowerCase());
      if (!k || k.missing) add(r.name, `needs ${m}, which isn't in Data`);
      else if (!at.has(m.toLowerCase())) add(r.name, `needs ${m}, which is off`);
      else if (at.get(m.toLowerCase()) > i) add(r.name, `needs ${m}, which loads after it`);
    }
  });
  const full = order.filter(r => !r.light).length, light = order.length - full;
  const over = [];
  if (full > 254) over.push(`${full} full plugins on: the game holds 254`);
  if (light > 4096) over.push(`${light} light plugins on: the game holds 4096`);
  return {plugins: out, over, full, light};
}
function loSort(rows){
  const top = rows.filter(r => r.official), rest = rows.filter(r => !r.official);
  const done = new Set(top.map(r => r.name.toLowerCase())), out = [...top];
  for (const group of [rest.filter(r => r.master), rest.filter(r => !r.master)]){
    const names = new Map(group.map(r => [r.name.toLowerCase(), r])), visiting = new Set();
    const place = r => {
      const low = r.name.toLowerCase();
      if (done.has(low) || visiting.has(low)) return;
      visiting.add(low);
      for (const m of r.masters || []) if (names.has(m.toLowerCase())) place(names.get(m.toLowerCase()));
      visiting.delete(low); done.add(low); out.push(r);
    };
    group.forEach(place);
  }
  return out;
}

async function loadOrder(again){
  let data;
  try { data = await busy('Reading the load order', () => get('/api/loadorder')); } catch (e){ return fail(e); }
  if (data.error) return fail(data.error);
  // (through an MO2 profile: that profile's own lists, which MO2 hands the game; the owner, 6 Dec 2026)
  const where = data.mo2 ? 'MO2 profile ' + data.mo2 : 'plugins.txt';
  const start = JSON.stringify(data.plugins.map(r => [r.name, r.on]));
  let rows = again || data.plugins.map(r => ({...r})), q = '', sel = -1;    // (again: back from "Save with problems?")
  const past = [];                                     // (this dialog's own undo: Ctrl+Z)
  const box = document.createElement('div');
  box.className = 'lo';
  box.innerHTML = `<div class="lo-top"><div class="filter">${icon('search')}<input class="lo-q" data-noenter placeholder="Find a plugin" spellcheck="false"></div>` +
    `<button class="lo-sort" title="Each plugin after the ones it needs, masters before the rest; nothing else moves">${icon('order')}Sort by masters</button></div>` +
    `<div class="lo-head"><span></span><span></span><span title="Where the game puts it: 00–FD, light ones FE xxx">Slot</span><span>Plugin</span><span></span></div>` +
    `<div class="lo-list" tabindex="0"></div><div class="lo-foot"></div>`;
  const list = box.querySelector('.lo-list'), foot = box.querySelector('.lo-foot');
  const changed = () => JSON.stringify(rows.map(r => [r.name, r.on])) !== start;
  const keep = () => { past.push(rows.map(r => ({...r}))); if (past.length > 100) past.shift(); };
  const draw = () => {
    const pr = loProblems(rows);
    const slot = new Map();
    let f = 0, l = 0;
    for (const r of loLoadsAs(rows)) slot.set(r.name, r.light ? 'FE ' + (l++).toString(16).toUpperCase().padStart(3, '0') : (f++).toString(16).toUpperCase().padStart(2, '0'));
    const shown = rows.map((r, i) => [r, i]).filter(([r]) => !q || r.name.toLowerCase().includes(q));
    const top = list.scrollTop;
    list.innerHTML = shown.map(([r, i]) => {
      const probs = pr.plugins.get(r.name) || [];
      const tags = (r.light ? '<b class="lo-tag l" title="Light: loads in slot FE with up to 4,096 others">ESL</b>' : '') +
        (r.master && !r.light ? '<b class="lo-tag" title="Master: loads before every plugin that isn\'t one">ESM</b>' : '') +
        (r.folder ? `<b class="lo-tag" title="In the extra data folder ${esc(r.folder)}: the game loads it when Play here lays the folders into Data, or through a mod manager">${esc(r.folder)}</b>` : '');
      return `<div class="lo-row${r.official ? ' off' : ''}${r.missing ? ' gone' : ''}${i === sel ? ' sel' : ''}${probs.length ? ' bad' : ''}" data-i="${i}">` +
        `<span class="lo-grip" title="${r.official ? 'The game loads it first, always' : 'Drag to move (or Alt+↑/↓)'}">${r.official ? icon('lock') : icon('grip')}</span>` +
        `<input type="checkbox" ${r.on ? 'checked' : ''} ${r.official || r.missing ? 'disabled' : ''} title="${r.official ? 'Always on' : r.missing ? 'Not in Data' : 'On'}">` +
        `<span class="lo-slot mono">${slot.get(r.name) || ''}</span>` +
        `<span class="lo-name" title="${esc(r.name + (r.masters && r.masters.length ? '\nNeeds: ' + r.masters.join(', ') : '') + (r.author ? '\nBy ' + r.author : ''))}">${esc(r.name)}${r.active ? ' <em>active file</em>' : ''}${r.missing ? ' <em>not in Data</em>' : ''}</span>` +
        `<span class="lo-end">${tags}${probs.length ? `<span class="lo-warn" title="${esc(probs.join('\n'))}">${icon('warn')}</span>` : ''}` +
        `${r.missing ? `<button class="ib lo-drop" title="Take it off the list">${icon('x')}</button>` : ''}</span></div>`;
    }).join('') || '<div class="empty-note">Nothing found</div>';
    list.scrollTop = top;
    const bad = [...pr.plugins.values()].length;
    foot.innerHTML = `<span>${pr.full + pr.light} on · <b>${pr.full}</b> of 254 full · <b>${pr.light}</b> light</span>` +
      (bad ? `<span class="lo-bad">${icon('warn')} ${bad} with a problem</span>` : '') +
      pr.over.map(t => `<span class="lo-bad">${icon('warn')} ${esc(t)}</span>`).join('') +
      (data.busy ? `<span class="lo-bad">${icon('warn')} ${esc(data.busy)}</span>` : '') +
      `<span class="grow"></span><span class="note">${changed() ? 'Changed: Save writes ' + esc(where) + "'s list" : 'Backups in backups\\loadorder'}</span>`;
  };
  const move = (i, to) => {
    if (rows[i].official) return;
    const first = rows.findIndex(r => !r.official);
    to = Math.max(first, Math.min(rows.length - 1, to));
    if (to === i) return;
    keep();
    const [r] = rows.splice(i, 1);
    rows.splice(to, 0, r);
    sel = to; draw();
    const el = list.querySelector(`[data-i="${to}"]`);
    if (el) el.scrollIntoView({block: 'nearest'});
  };
  const toggle = i => { const r = rows[i]; if (r.official || r.missing) return; keep(); r.on = !r.on; draw(); };
  list.addEventListener('click', e => {
    const row = e.target.closest('.lo-row');
    if (!row) return;
    const i = +row.dataset.i;
    if (e.target.closest('.lo-drop')){ keep(); rows.splice(i, 1); sel = -1; return draw(); }
    if (e.target.matches('input[type=checkbox]')){ e.preventDefault(); toggle(i); sel = i; return draw(); }
    sel = i; draw(); list.focus();
  });
  list.addEventListener('dblclick', e => { const row = e.target.closest('.lo-row'); if (row && !e.target.matches('input')) toggle(+row.dataset.i); });
  list.addEventListener('contextmenu', e => {
    const row = e.target.closest('.lo-row');
    if (!row) return;
    e.preventDefault();
    const i = +row.dataset.i, r = rows[i];
    sel = i; draw();
    const needs = (r.masters || []).filter(m => rows.some(x => x.name.toLowerCase() === m.toLowerCase()));
    cmShow(e, [
      {label: r.on ? 'Switch off' : 'Switch on', icon: 'check', quick: true, key: 'Space', run: () => toggle(i), disabled: r.official || r.missing},
      {label: 'Move to the top', icon: 'chev', run: () => move(i, 0), disabled: r.official},
      {label: 'Move to the bottom', icon: 'down', run: () => move(i, rows.length - 1), disabled: r.official},
      {label: 'Move just after what it needs', icon: 'order', run: () => {
        const last = Math.max(-1, ...needs.map(m => rows.findIndex(x => x.name.toLowerCase() === m.toLowerCase())));
        move(i, last < i ? last + 1 : last);
      }, disabled: r.official || !needs.length},
      {label: 'Take it off the list', icon: 'x', run: () => { keep(); rows.splice(i, 1); sel = -1; draw(); }, disabled: !r.missing},
      {label: 'Copy the name', icon: 'copy', group: 'Copy', gicon: 'copy', run: () => copyText(r.name, r.name)},
    ], {plain: true, title: r.name});
  });
  list.addEventListener('keydown', e => {
    if (sel < 0) return;
    if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')){ e.preventDefault(); return move(sel, sel + (e.key === 'ArrowUp' ? -1 : 1)); }
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown'){ e.preventDefault(); sel = Math.max(0, Math.min(rows.length - 1, sel + (e.key === 'ArrowUp' ? -1 : 1))); draw(); list.querySelector('.sel')?.scrollIntoView({block: 'nearest'}); }
    if (e.key === ' '){ e.preventDefault(); toggle(sel); }
  });
  box.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && past.length && e.target.tagName !== 'INPUT'){ e.preventDefault(); rows = past.pop(); draw(); }
  });
  // drag by the grip: a line shows where it goes (not while a filter hides rows)
  list.addEventListener('pointerdown', e => {
    const g = e.target.closest('.lo-grip');
    if (!g || q) return;
    const from = +g.closest('.lo-row').dataset.i;
    if (rows[from].official) return;
    e.preventDefault();
    const line = document.createElement('div');
    line.className = 'lo-line';
    list.appendChild(line);
    let to = from;
    const at = ev => {
      const rs = [...list.querySelectorAll('.lo-row')];
      const lr = list.getBoundingClientRect();
      if (ev.clientY < lr.top + 20) list.scrollTop -= 12;
      if (ev.clientY > lr.bottom - 20) list.scrollTop += 12;
      let k = rs.findIndex(r => { const b = r.getBoundingClientRect(); return ev.clientY < b.top + b.height / 2; });
      if (k < 0) k = rs.length;
      const first = rows.findIndex(r => !r.official);
      k = Math.max(first, k);
      const ref = rs[k] || rs[rs.length - 1];
      const b = ref.getBoundingClientRect();
      line.style.top = (rs[k] ? b.top : b.bottom) - lr.top + list.scrollTop - 1 + 'px';
      to = k > from ? k - 1 : k;
    };
    const up = () => { removeEventListener('pointermove', at); removeEventListener('pointerup', up); line.remove(); move(from, to); };
    addEventListener('pointermove', at); addEventListener('pointerup', up);
    at(e);
  });
  const qi = box.querySelector('.lo-q');
  qi.oninput = () => { q = qi.value.trim().toLowerCase(); draw(); };
  box.querySelector('.lo-sort').onclick = () => {
    const before = rows.map(r => r.name).join('|');
    keep(); rows = loSort(rows); sel = -1; draw();
    toast(rows.map(r => r.name).join('|') === before ? 'Already in an order the game can load' : 'Sorted: each plugin after what it needs (Ctrl+Z puts it back)', 'ok');
  };
  draw();
  const buttons = [['Cancel', null]];
  if (data.backups) buttons.push(['Put back the previous list', 'putback']);
  buttons.push(['Save', 'save', true]);
  const got = await dialog({title: data.mo2 ? 'Load order · ' + data.mo2 + ' (MO2)' : 'Load order', body: box, width: 640, buttons});
  if (got === 'putback'){
    if (!await ask('Put back the previous load order', (data.mo2 ? 'The MO2 profile ' + data.mo2 + '\'s lists go' : 'plugins.txt goes') + ' back to the copy kept before the last change (the one now in use is kept too).', 'Put it back')) return;
    const r = await post('/api/loadorder/putback', {});
    if (r.error) return fail(r.error);
    return toast('Load order put back (' + r.restored.replace(/ plugins\.txt$/, '') + ')', 'ok', 6000);
  }
  if (got !== 'save' || !changed()) return;
  const pr = loProblems(rows);
  if ((pr.plugins.size || pr.over.length) &&
      !await ask('Save with problems?', `${pr.plugins.size} plugin${pr.plugins.size === 1 ? '' : 's'} would load without what ${pr.plugins.size === 1 ? 'it needs' : 'they need'}${pr.over.length ? ', and ' + pr.over.join(', ') : ''}. The game may crash on start.`, 'Save anyway', 'Go back'))
    return loadOrder(rows);
  const r = await post('/api/loadorder', {plugins: rows.map(x => ({name: x.name, on: x.on}))});
  if (r.error) return fail(r.error);
  toast(data.mo2 ? `Load order saved into the MO2 profile ${r.profile}: ${r.written} plugins (the old lists are in backups\\loadorder). MO2 shows it the next time it opens` :
    `Load order saved: ${r.written} plugins in plugins.txt (the old one is in backups\\loadorder)`, 'ok', 8000);
}
{
  const file = MENUS.find(m => m[0] === 'File')[1];
  const at = file.findIndex(x => x.label === 'Plugin details…');
  file.splice(at, 0, {label: 'Load order…', key: 'Ctrl+Shift+L', run: loadOrder});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'l'){ e.preventDefault(); loadOrder(); }
  });
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Load order', icon: 'order', group: 'Tools', gicon: 'file', key: 'Ctrl+Shift+L', run: loadOrder});
    E.push({label: 'New plugin…', icon: 'plus', group: 'Tools', run: () => newPlugin()});
    return E;
  };
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+L', 'Load order']);
}

// ---------- "Load mine after …": the fix the ground warning offers (the owner, 6 Dec 2026, through a tester whose ground
// lost to a later mod). Your plugin moves to just after the last plugin that overrides it, in plugins.txt or the MO2
// profile's lists, shown first; refused when the masters wouldn't allow it, or when moving can't help (a master loads
// before every regular plugin wherever it's listed). ----------
async function loadMineAfter(names){
  let data;
  try { data = await get('/api/loadorder'); } catch (e){ return fail(e); }
  if (data.error) return fail(data.error);
  const rows = data.plugins.map(r => ({...r}));
  const me = rows.findIndex(r => r.active);
  if (me < 0) return fail('Your plugin isn’t in the load order yet: switch it on first (File › Load order)');
  const low = new Set(names.map(n => n.toLowerCase()));
  const after = rows.map((r, i) => [r, i]).filter(([r]) => low.has(r.name.toLowerCase()));
  if (!after.length) return fail('Those plugins aren’t in the load order any more');
  const mine = rows[me];
  const reg = after.filter(([r]) => mine.master && !r.master);
  if (reg.length) return dialog({title: 'Moving it wouldn’t help', body: `<p>${esc(mine.name)} is a master (ESM or ESL), so the game loads it before every regular plugin wherever it's listed: ${esc(reg.map(([r]) => r.name).join(', '))} will still win.</p><p class="note">To win over ${reg.length === 1 ? 'it' : 'them'}, your changes would have to be in a regular .esp loaded after ${reg.length === 1 ? 'it' : 'them'}.</p>`, buttons: [['Close', true, true]]});
  const [lastRow, last] = after[after.length - 1];
  if (last < me) return toast(mine.name + ' already loads after ' + lastRow.name, 'info');
  const before = loProblems(rows).plugins.size;
  const moved = rows.slice();
  moved.splice(me, 1);
  moved.splice(last, 0, mine);                       // (just after it: everything between moves up one)
  const pr = loProblems(moved);
  if (pr.plugins.size > before){
    const why = [...pr.plugins.entries()].slice(0, 3).map(([n, t]) => n + ': ' + t.join(', ')).join('; ');
    return dialog({title: 'Can’t move it there', body: `<p>${esc(mine.name)} can't load after ${esc(lastRow.name)}: ${esc(why)}.</p>`, buttons: [['Close', true, true]]});
  }
  const where = data.mo2 ? 'the MO2 profile ' + data.mo2 + '’s lists' : 'the game’s plugins.txt';
  const ok = await ask('Load mine after ' + lastRow.name,
    `${mine.name} moves from number ${me + 1} to ${last + 1}, just after ${lastRow.name}, so its ground wins over ${names.length === 1 ? 'that plugin' : names.join(', ')}. ` +
    `${where[0].toUpperCase() + where.slice(1)} ${data.mo2 ? 'are' : 'is'} saved; the old list goes to backups (File › Load order › Put back).` +
    (data.busy ? ' ' + data.busy : ''), 'Move it');
  if (!ok) return;
  const r = await post('/api/loadorder', {plugins: moved.map(x => ({name: x.name, on: x.on}))});
  if (r.error) return fail(r.error);
  toast(`${mine.name} now loads after ${lastRow.name}` + (data.mo2 ? ' in ' + data.mo2 + ': MO2 shows it the next time it opens' : '') +
    '. Play again to see your ground', 'ok', 9000);
}

// (the warning as a toast, with the fix on it)
function overrideToast(r){
  const t = toast((r.warnings || []).join(' '), 'warn', 20000);
  if (r.overridden && r.overridden.length){
    const b = document.createElement('button');
    b.className = 'toast-act';
    b.textContent = 'Load mine after ' + (r.overridden.length === 1 ? r.overridden[0] : 'them');
    b.onclick = e => { e.stopPropagation(); t.click(); loadMineAfter(r.overridden); };
    t.appendChild(b);
  }
  if (r.gaps){                      // (edges of the plugin's ground that don't meet the cell beside them: groundserve.ground_join)
    const b = document.createElement('button');
    b.className = 'toast-act';
    b.textContent = 'Join the edges';
    b.onclick = async e => {
      e.stopPropagation(); t.click();
      const j = await post('/api/land/join', {});
      if (!j || j.error) return;
      if (typeof showEdits === 'function') showEdits(j.edits);
      if (typeof refresh === 'function') refresh();
      toast(j.joined ? `Joined ${j.joined} edge${j.joined === 1 ? '' : 's'} in ${j.cells} cell${j.cells === 1 ? '' : 's'}: Save to keep it (one Undo)` : 'The edges meet already', 'ok', 8000);
    };
    t.appendChild(b);
  }
  return t;
}

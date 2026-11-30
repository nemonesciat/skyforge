// ---------- Skyrim settings: Skyrim.ini, SkyrimPrefs.ini, SkyrimCustom.ini and SKSE plugins' settings (gamesettings.py) ----------
// Edit > Skyrim settings, after Morrowind Workshop's OpenMW settings (the owner liked it): Popular / All settings /
// Changed and a search over names and what they do; one row a setting: its name, the file and [section] it's in, what
// it does written under it, the right control, "changed", and ↺ back to the game's default. A window: moves by its
// title, resizes from its corner, closes (× or Esc), comes back where it was, never taller than the page. Save writes
// only what changed (the old files kept in backups\ini); nothing is written while Skyrim runs.
const GSW = {d: null, tab: ['popular', 'all', 'changed'].includes(localStorage.getItem('skyforge-gs-tab')) ? localStorage.getItem('skyforge-gs-tab') : 'popular', q: '', edits: new Map(), open: new Set(), el: null};
const GSW_CUSTOM = 'SkyrimCustom.ini', GSW_MAIN = 'Skyrim.ini';

(() => {
  const st = document.createElement('style');
  st.textContent = `
.gsw{position:fixed;z-index:18;display:flex;flex-direction:column;background:var(--panel);border:1px solid var(--line2);border-radius:var(--r);
  box-shadow:var(--shadow);resize:both;overflow:hidden;min-width:520px;min-height:320px;max-width:calc(100vw - 16px);max-height:calc(100vh - 16px)}
.gsw-h{display:flex;align-items:center;gap:8px;height:36px;padding:0 6px 0 12px;background:var(--panel2);border-bottom:1px solid var(--line);cursor:grab;flex:none;white-space:nowrap}
.gsw-h>.ico{color:var(--gold);flex:none}
.gsw-h b{font-weight:600;font-size:13.5px;flex:1}
.gsw-h button{padding:2px 6px;border:0;background:none}
.gsw-note{padding:6px 12px 0;font-size:12px;color:var(--muted);flex:none;line-height:1.45}
.gsw-note b{color:var(--text);font-weight:600}
.gsw-files{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:2px}
.gsw-files span{white-space:nowrap}
.gsw-files .gone{opacity:.6;font-style:italic}
.gsw-warn{margin:6px 12px 0;padding:4px 8px;border:1px solid var(--gold);border-radius:6px;color:var(--gold);font-size:12px;display:flex;gap:6px;align-items:center;flex:none}
.gsw-bar{display:flex;gap:6px;align-items:center;padding:8px 12px;flex:none}
.gsw-bar button.on{border-color:var(--accent);color:var(--accent2);background:var(--accent-dim)}
.gsw-bar .filter{flex:1;display:flex;align-items:center;gap:6px;border:1px solid var(--line2);border-radius:5px;padding:0 8px;background:var(--panel2)}
.gsw-bar .filter input{flex:1;border:0;background:none;outline:none;padding:4px 0;min-width:0}
.gsw-list{flex:1;min-height:0;overflow:auto;margin:0 12px;border:1px solid var(--line);border-radius:8px;padding:2px 10px}
.gsw-sec>summary{cursor:pointer;padding:7px 2px;border-bottom:1px solid var(--line);font-size:13px;list-style-position:inside}
.gsw-sec>summary .n{color:var(--muted);font-size:11.5px;margin-left:4px}
.gsw-row{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 14px;align-items:center;padding:6px 0;border-bottom:1px solid var(--line2)}
.gsw-row:last-child{border-bottom:0}
.gsw-name{display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;min-width:0}
.gsw-name b{font-weight:600}
.gsw-where{font-family:var(--mono);font-size:11px;color:var(--muted);overflow-wrap:anywhere}
.gsw-mine{font-size:10.5px;padding:0 6px;border-radius:8px;background:var(--accent-dim);color:var(--accent2);white-space:nowrap}
.gsw-mine.edit{background:var(--gold);color:#111}
.gsw-help{font-size:12px;color:var(--muted);line-height:1.4;margin-top:1px}
.gsw-help.none{font-style:italic;opacity:.8}
.gsw-meta{font-size:11.5px;color:var(--muted);margin-top:1px}
.gsw-meta .over{color:var(--gold)}
.gsw-c{display:flex;gap:6px;align-items:center;justify-content:flex-end;grid-row:1 / span 3;grid-column:2}
.gsw-c input.num{width:110px}
.gsw-c input.txt{width:240px}
.gsw-c select{max-width:220px}
.gsw-c .gsw-reset{padding:2px 7px}
.gsw-c .gsw-reset.hide{visibility:hidden}
.gsw-empty{padding:12px;color:var(--muted)}
.gsw-f{display:flex;gap:8px;align-items:center;padding:8px 12px;flex:none;border-top:1px solid var(--line);margin-top:8px}
.gsw-f .msg{flex:1;min-width:0;font-size:12px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gsw-f .gsw-putback{display:inline-flex;align-items:center;gap:5px}
.gsw-open{position:relative}
.gsw-open-m{position:absolute;bottom:calc(100% + 4px);left:0;display:none;flex-direction:column;min-width:220px;background:var(--panel2);border:1px solid var(--line2);border-radius:var(--r);box-shadow:var(--shadow);padding:4px;z-index:2}
.gsw-open-m.on{display:flex}
.gsw-open-m button{border:0;text-align:left;background:none}
.gsw-open-m button:hover{background:var(--hover)}`;
  document.head.appendChild(st);
})();

async function skyrimSettings(){
  if (GSW.el){ gswPlace(); GSW.el.querySelector('.gsw-q').focus(); return; }
  let d;
  try { d = await get('/api/gamesettings'); } catch (e){ fail(e); return; }
  GSW.d = d; GSW.edits = new Map();
  const el = GSW.el = document.createElement('div');
  el.className = 'gsw';
  el.innerHTML = `<div class="gsw-h">${icon('gear')}<b>Skyrim settings</b><button class="gsw-x" title="Close (Esc)">${icon('x')}</button></div>
    <div class="gsw-top"></div>
    <div class="gsw-bar"><button data-t="popular">Popular</button><button data-t="all">All settings</button><button data-t="changed">Changed</button>
      <div class="filter">${icon('search')}<input class="gsw-q" placeholder="Search settings and what they do…" spellcheck="false" autocomplete="off"></div></div>
    <div class="gsw-list"></div>
    <div class="gsw-f"><div class="gsw-open"><button class="gsw-of" title="One of the files in your text editor">${icon('file')} Open the file</button><div class="gsw-open-m"></div></div>
      <span class="msg"></span><span class="gsw-pb"></span><button class="gsw-close">Close</button><button class="primary gsw-save" disabled>Save changes</button></div>`;
  document.body.appendChild(el);
  const q = s => el.querySelector(s);
  el.querySelectorAll('[data-t]').forEach(b => b.onclick = () => { GSW.tab = b.dataset.t; localStorage.setItem('skyforge-gs-tab', GSW.tab); gswDraw(); });
  q('.gsw-q').oninput = e => { GSW.q = e.target.value; if (GSW.q.trim() && GSW.tab === 'popular') GSW.tab = 'all'; gswDraw(); };
  q('.gsw-x').onclick = q('.gsw-close').onclick = () => gswClose();
  q('.gsw-save').onclick = async () => { await pressing(q('.gsw-save'), gswSave); gswCount(); };
  q('.gsw-of').onclick = e => { e.stopPropagation(); gswOpenMenu(); };
  el.addEventListener('keydown', e => { if (e.key === 'Escape' && !document.querySelector('.dlg-back')){ e.preventDefault(); e.stopPropagation(); gswClose(); } });
  el.addEventListener('click', e => { if (!e.target.closest('.gsw-open')) q('.gsw-open-m').classList.remove('on'); });
  // (dragged by its title, kept on the page; where and how big remembered)
  q('.gsw-h').addEventListener('pointerdown', e => {
    if (e.target.closest('button')) return;
    e.preventDefault();
    const r = el.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => {
      el.style.left = Math.max(0, Math.min(innerWidth - 80, r.left + ev.clientX - x0)) + 'px';
      const mb = document.getElementById('menubar'), top = mb ? mb.getBoundingClientRect().bottom + 6 : 0;
      el.style.top = Math.max(top, Math.min(innerHeight - 36, r.top + ev.clientY - y0)) + 'px';
    };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); gswKeep(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  });
  new ResizeObserver(() => { if (GSW.el === el && el.isConnected) gswKeep(); }).observe(el);
  gswPlace();
  gswDraw();
  q('.gsw-q').focus();
}

function gswKeep(){
  const el = GSW.el;
  if (!el || !el.offsetWidth) return;
  localStorage.setItem('skyforge-win-gamesettings', JSON.stringify({x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight}));
}
// (where it was, made to fit the page: never wider or taller than it, never off it)
function gswPlace(){
  const el = GSW.el;
  if (!el) return;
  let st = {};
  try { st = JSON.parse(localStorage.getItem('skyforge-win-gamesettings') || '{}'); } catch (e) {}
  // (below the menu bar, which stays on top so its menus open over the window)
  const mb = document.getElementById('menubar'), top = (mb ? mb.getBoundingClientRect().bottom : 0) + 6;
  const W = innerWidth, H = innerHeight - top - 8;
  el.style.maxHeight = H + 'px';
  const w = Math.min(st.w || 900, W - 16), h = Math.min(st.h || 760, H);
  el.style.width = Math.max(Math.min(520, W - 16), w) + 'px';
  el.style.height = Math.max(Math.min(320, H), h) + 'px';
  const x = st.x !== undefined ? st.x : (W - w) / 2, y = st.y !== undefined ? st.y : top + Math.max(0, (H - h) / 2);
  el.style.left = Math.max(8, Math.min(W - el.offsetWidth - 8, x)) + 'px';
  el.style.top = Math.max(top, Math.min(top + H - el.offsetHeight, y)) + 'px';
}
addEventListener('resize', () => { if (GSW.el) gswPlace(); });

async function gswClose(){
  if (GSW.edits.size && !(await ask('Close Skyrim settings', `${GSW.edits.size} change${GSW.edits.size === 1 ? '' : 's'} not saved: close without saving them?`, 'Close without saving', 'Keep editing'))) return;
  if (GSW.el){ GSW.el.remove(); GSW.el = null; }
}

const gswId = (f, s, k) => f + '|' + s.toLowerCase() + '|' + k.toLowerCase();
const gswOn = v => ['1', 'true'].includes(String(v).trim().toLowerCase());
// what a row shows: the change waiting to be saved, else what the files say
function gswEdit(r){ return GSW.edits.get(gswId(r.file, r.section, r.key)) || null; }
function gswVal(r){ const e = gswEdit(r); return e ? (e.value === null ? gswBack(r).shows : e.value) : r.value; }
// ↺: what going back means for this row: out of SkyrimCustom.ini (Skyrim.ini's value counts again), the game's default,
// or a Skyrim.ini line taken out (the game's built-in value)
function gswBack(r){
  if (r.src === GSW_CUSTOM){
    const under = (r.found.find(([f]) => f === r.home && f !== GSW_CUSTOM) || [])[1];
    return {value: null, shows: under !== undefined ? under : r.default, tip: `Take it out of SkyrimCustom.ini: ${under !== undefined ? r.home + '\'s ' + under : 'the game\'s own value'} counts again`};
  }
  if (r.default !== null && r.default !== undefined) return {value: r.default, shows: r.default, tip: `Back to the game's default (${r.default}, from ${r.default_from})`};
  if (r.src === GSW_MAIN && r.catalogued) return {value: null, shows: null, tip: 'Take the line out of Skyrim.ini: the game uses its built-in value'};
  return null;
}
function gswSame(a, b){
  if (a === null || a === undefined || b === null || b === undefined) return (a === null || a === undefined) && (b === null || b === undefined);
  a = String(a).trim(); b = String(b).trim();
  if (a.toLowerCase() === b.toLowerCase()) return true;
  const on = {'1': 1, 'true': 1, '0': 0, 'false': 0};
  if (a.toLowerCase() in on && b.toLowerCase() in on) return on[a.toLowerCase()] === on[b.toLowerCase()];
  return a !== '' && b !== '' && !isNaN(+a) && !isNaN(+b) && +a === +b;
}
function gswSet(r, value){
  const id = gswId(r.file, r.section, r.key);
  const was = r.src === r.file ? r.value : null;    // (what the file it's written to holds now)
  if (value === '' && r.kind !== 'text') value = undefined;     // (emptied: as the file has it; ↺ takes a line out)
  if (value === undefined || gswSame(value, was) || (value === null && was === null)) GSW.edits.delete(id);
  else GSW.edits.set(id, {file: r.file, section: r.section, key: r.key, value});
  gswCount();
}
function gswChangedNow(r){ return gswEdit(r) ? true : r.changed; }

function gswTop(){
  const d = GSW.d, top = GSW.el.querySelector('.gsw-top');
  const game = d.files.filter(f => f.kind === 'game'), plug = d.files.filter(f => f.kind === 'plugin');
  top.innerHTML = `<div class="gsw-note">In <b>${esc(d.folder)}</b>. Only what you change is written; the old file is kept in backups\\ini first. Changes take effect the next time the game starts.
      <div class="gsw-files">${game.map(f => `<span class="${f.exists ? '' : 'gone'}" title="${esc(f.path)}">${icon('file')} ${esc(f.name)}${f.exists ? '' : ' (not there yet)'}</span>`).join('')}${plug.map(f =>
        `<span title="${esc(f.path)}">${icon('file')} ${esc(f.name)} (${esc(f.title)})</span>`).join('')}</div>
      ${game.some(f => f.name === GSW_CUSTOM && f.exists) ? '<div>A line in SkyrimCustom.ini wins over the same line in Skyrim.ini; such settings are changed there.</div>' : ''}</div>` +
    (d.busy ? `<div class="gsw-warn">${icon('warn')} ${esc(d.busy)}</div>` : '') +
    (d.defaults_from ? '' : `<div class="gsw-warn">${icon('warn')} The game's folder wasn't found, so its default files (Skyrim_Default.ini, the presets) couldn't be read: defaults aren't shown.</div>`);
  const pb = GSW.el.querySelector('.gsw-pb');
  pb.innerHTML = d.last_saved && !d.busy ? `<button class="gsw-putback" title="The files as they were before Skyforge last saved them (${esc(d.last_saved.when)}); the files as they are now are kept in backups too">${icon('undo')} Put back the last save</button>` : '';
  const b = pb.querySelector('button');
  if (b) b.onclick = gswPutBack;
}

function gswRows(){
  const d = GSW.d;
  let rows = d.settings;
  if (GSW.tab === 'popular') rows = rows.filter(r => r.popular);
  else if (GSW.tab === 'changed') rows = rows.filter(gswChangedNow);
  const ql = GSW.q.trim().toLowerCase();
  if (ql){
    const words = ql.split(/\s+/);
    rows = rows.filter(r => { const t = (r.label + ' ' + r.key + ' ' + r.section + ' ' + r.file + ' ' + r.group + ' ' + (r.help || '')).toLowerCase(); return words.every(w => t.includes(w)); });
  }
  return rows;
}

function gswCtl(r, n){
  const v = gswVal(r), set = v !== null && v !== undefined;
  const cur = set ? String(v) : '';
  if (r.kind === 'bool'){
    if (set) return `<input type="checkbox" data-g="${n}" ${gswOn(v) ? 'checked' : ''} title="${gswOn(v) ? 'On' : 'Off'}">`;
    return `<select data-g="${n}"><option value="" selected>Not set</option><option value="1">On</option><option value="0">Off</option></select>`;
  }
  if (r.kind === 'choice' && r.choices){
    const has = r.choices.some(([c]) => gswSame(c, cur));
    return `<select data-g="${n}">${set ? '' : '<option value="" selected>Not set</option>'}${r.choices.map(([c, l]) => `<option value="${esc(String(c))}" ${set && gswSame(c, cur) ? 'selected' : ''}>${esc(l)}</option>`).join('')}${set && !has ? `<option selected value="${esc(cur)}">${esc(cur)}</option>` : ''}</select>`;
  }
  const num = r.kind === 'int' || r.kind === 'float';
  return `<input class="${num ? 'num' : 'txt'}" data-g="${n}" value="${esc(cur)}" placeholder="${set ? '' : 'Not set'}" spellcheck="false"${num ? ' inputmode="decimal"' : ''}>`;
}

// (a value as the row's control names it: On / Off, a choice's name)
function gswShow(r, v){
  if (r.kind === 'bool') return gswOn(v) ? 'On' : 'Off';
  const c = r.kind === 'choice' && r.choices && r.choices.find(([x]) => gswSame(x, v));
  return c ? c[1] : String(v);
}
function gswRow(r, n){
  const e = gswEdit(r), back = gswBack(r), v = gswVal(r);
  const where = `${r.file} [${r.section}]${r.catalogued || r.plugin ? ' ' + r.key : ''}`;
  const meta = [];
  if (r.default !== null && r.default !== undefined) meta.push(`Default ${esc(gswShow(r, r.default))}${r.default_from === 'built in' ? ' (built in)' : ''}`);
  else if (r.catalogued) meta.push('Default not documented');
  const ps = Object.entries(r.presets || {});
  if (ps.length) meta.push(ps.map(([p, x]) => `${p} ${esc(r.kind === 'bool' ? gswShow(r, x) : x)}`).join(' · '));
  if (r.src === null && !e) meta.push(`Not in ${esc(r.file)}: added there on Save`);
  if (r.over) meta.push(`<span class="over">${esc(r.over)}</span>`);
  if (r.help_from) meta.push(`What it does: from the comments in ${esc(r.help_from)}`);
  const showBack = back && !gswSame(v, back.shows) || (back && back.value === null && r.src === r.file && !(e && e.value === null));
  return `<div class="gsw-row" data-i="${n}"><div><div class="gsw-name"><b>${esc(r.label)}</b><span class="gsw-where">${esc(where)}</span>${e ? '<span class="gsw-mine edit">to save</span>' : r.changed ? '<span class="gsw-mine">changed</span>' : ''}</div>
      <div class="gsw-help${r.help ? '' : ' none'}">${esc(r.help || 'Not documented.')}</div>${meta.length ? `<div class="gsw-meta">${meta.join(' · ')}</div>` : ''}</div>
    <div class="gsw-c">${gswCtl(r, n)}<button class="gsw-reset${showBack ? '' : ' hide'}" data-back="${n}" title="${esc(back ? back.tip : '')}">↺</button></div></div>`;
}

function gswDraw(){
  const el = GSW.el;
  if (!el) return;
  el.querySelectorAll('[data-t]').forEach(b => b.classList.toggle('on', b.dataset.t === GSW.tab));
  gswTop();
  const list = el.querySelector('.gsw-list'), keep = list.scrollTop;
  const rows = gswRows();
  GSW.rows = [];
  const add = r => { GSW.rows.push(r); return gswRow(r, GSW.rows.length - 1); };
  let h;
  if (GSW.tab === 'popular' && !GSW.q.trim()) h = rows.map(add).join('');
  else {
    // (by group: the plain-words groups, the SKSE plugins', then every other line by its [section]; folded unless
    // opened, searched or under Changed)
    const by = new Map(GSW.d.groups.map(g => [g, []]));
    rows.forEach(r => { if (!by.has(r.group)) by.set(r.group, []); by.get(r.group).push(r); });
    const openAll = !!GSW.q.trim() || GSW.tab === 'changed';
    h = [...by].filter(([, list]) => list.length).map(([g, list]) => {
      const nm = list.filter(gswChangedNow).length;
      const name = g.startsWith('[') ? `${g} <span class="n">other lines</span>` : esc(g);
      return `<details class="gsw-sec" data-sec="${esc(g)}" ${openAll || GSW.open.has(g) ? 'open' : ''}><summary><b>${name}</b> <span class="n">${list.length}${nm ? ` · ${nm} changed` : ''}</span></summary>${list.map(add).join('')}</details>`;
    }).join('');
  }
  list.innerHTML = h || `<div class="gsw-empty">${GSW.tab === 'changed' && !GSW.q.trim() ? 'Nothing changed from the game\'s defaults.' : 'No settings match.'}</div>`;
  list.scrollTop = keep;
  list.querySelectorAll('details[data-sec]').forEach(dt => dt.ontoggle = () => {
    if (GSW.q.trim() || GSW.tab === 'changed') return;
    dt.open ? GSW.open.add(dt.dataset.sec) : GSW.open.delete(dt.dataset.sec);
  });
  list.querySelectorAll('[data-g]').forEach(c => {
    const r = GSW.rows[+c.dataset.g];
    c.onchange = () => {
      let v = c.type === 'checkbox' ? (c.checked ? '1' : '0') : c.value.trim();
      if ((r.kind === 'int' || r.kind === 'float') && v !== '' && isNaN(+v)){ toast(`${r.label}: a number, please`, 'err'); c.value = gswVal(r) ?? ''; return; }
      if (r.kind === 'int' && v !== '' && !/^-?\d+$/.test(v)){ toast(`${r.label}: a whole number, please`, 'err'); c.value = gswVal(r) ?? ''; return; }
      gswSet(r, v);
      gswDraw();
    };
  });
  list.querySelectorAll('[data-back]').forEach(b => b.onclick = () => {
    const r = GSW.rows[+b.dataset.back], back = gswBack(r);
    if (!back) return;
    gswSet(r, back.value === null ? (r.src === r.file ? null : undefined) : back.value);
    gswDraw();
  });
  gswCount();
}

function gswCount(){
  const n = GSW.edits.size, b = GSW.el && GSW.el.querySelector('.gsw-save');
  if (!b) return;
  b.disabled = !n || !!GSW.d.busy;
  b.textContent = n ? `Save ${n} change${n === 1 ? '' : 's'}` : 'Save changes';
  b.title = GSW.d.busy || '';
}

function gswMsg(t){ const m = GSW.el && GSW.el.querySelector('.gsw-f .msg'); if (m){ m.textContent = t; m.title = t; } }

async function gswReload(){
  try { GSW.d = await get('/api/gamesettings'); } catch (e){ fail(e); return; }
  gswDraw();
}

async function gswSave(){
  const changes = [...GSW.edits.values()];
  const r = await post('/api/gamesettings', {changes});
  if (r.error){ fail(r.error); return; }
  GSW.edits = new Map();
  await gswReload();
  gswMsg(`Saved: ${r.changed.length} line${r.changed.length === 1 ? '' : 's'} changed (the old files are in backups\\ini). They take effect the next time the game starts.`);
}

function gswOpenMenu(){
  const m = GSW.el.querySelector('.gsw-open-m');
  const files = GSW.d.files.filter(f => f.exists);
  m.innerHTML = files.map(f => `<button data-f="${esc(f.name)}" title="${esc(f.path)}">${icon('file')} ${esc(f.name)}</button>`).join('') || '<div class="gsw-empty">None of the files is there yet.</div>';
  m.classList.toggle('on');
  m.querySelectorAll('[data-f]').forEach(b => b.onclick = async () => {
    m.classList.remove('on');
    const r = await post('/api/gamesettings/open', {file: b.dataset.f});
    if (r.error) return fail(r.error);
    gswMsg('Opened ' + r.opened);
  });
}

async function gswPutBack(){
  const ls = GSW.d.last_saved;
  if (!(await ask('Put back the last save', `${ls.files.join(', ')} go back to how they were before Skyforge saved them on ${ls.when.replace(/ (\d\d)(\d\d)\d\d$/, ' at $1:$2')}. The files as they are now are kept in backups.${GSW.edits.size ? ` Your ${GSW.edits.size} unsaved change${GSW.edits.size === 1 ? '' : 's'} here are dropped.` : ''}`, 'Put back', 'Cancel'))) return;
  const r = await post('/api/gamesettings/putback', {});
  if (r.error) return fail(r.error);
  GSW.edits = new Map();
  await gswReload();
  gswMsg('Put back as they were before the last save: ' + r.files.join(', '));
}

(() => {
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Preferences…');
  edit.splice(at + 1, 0, {label: 'Skyrim settings…', run: skyrimSettings});
})();

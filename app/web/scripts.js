// ---------- Papyrus scripts (scripts.py): the list, an editor, compiling with the Creation Kit's compiler ----------
// A panel of its own (Gameplay › Scripts). The list shows yours first, then SKSE's and the game's (read straight out of
// Scripts.zip until its sources are unpacked, which is asked for once, as the CK does). Open one to edit it: Ctrl+S
// saves the source into Data\Source\Scripts, F7 saves and compiles into Data\Scripts (through MO2: the plugin's mod
// folder, SC.dest); an error's line is a click away.
// (through Mod Organizer 2 they go into the plugin's mod folder instead: SC.dest, from the list's status)
const SC = {view: 'list', q: '', name: null, text: '', saved: '', from: '', errors: [], busy: false, dest: 'Data'};
const SC_BASES = ['ObjectReference', 'Actor', 'Quest', 'ReferenceAlias', 'ActiveMagicEffect', 'Form', 'Activator',
  'ObjectReference', 'MiscObject', 'Weapon', 'Armor', 'Book', 'Furniture', 'Door', 'Container', 'Faction', 'Spell', 'Scene', 'TopicInfo'];
const SC_FROM = {own: 'yours', skse: 'SKSE', game: 'game', mod: 'mod', archive: 'archive'};

const scBox = document.createElement('div');
scBox.className = 'sc';
panel('scripts', 'Scripts', 'file', scBox);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('scripts')) && !DOCK.layout.float.scripts &&
    !DOCK.layout.closed.includes('scripts')) DOCK.layout.closed.push('scripts');
// (shown any way at all, as a dock's tab too, an empty panel fills itself with the list)
new ResizeObserver(() => { if (scBox.offsetWidth && !scBox.childElementCount && SC.view === 'list') scList().catch(() => {}); }).observe(scBox);

function scriptsOpen(){
  // (the first time over the Render Window: an editor wants room; after that where it was left)
  const r = document.getElementById('render').getBoundingClientRect();
  openPanel('scripts', {x: r.left + 30, y: r.top + 30, w: Math.max(320, Math.min(760, innerWidth - r.left - 50)), h: Math.min(640, r.height - 60)});
  if (SC.view === 'list') scList();
}

async function scList(){
  SC.view = 'list';
  const d = await get('/api/scripts?q=' + encodeURIComponent(SC.q));
  const st = d.status;
  SC.dest = st.dest || 'Data';
  const note = !st.compiler ? `<div class="sc-note">${icon('info')} To compile, install the Creation Kit (Steam › Library › Tools). You can read and edit scripts without it.</div>` :
    !st.unpacked ? `<div class="sc-note">${icon('info')} The game's script sources are still zipped (${st.in_zip.toLocaleString()} in Scripts.zip). Compiling needs them unpacked into Data\\Source\\Scripts.
      <button data-act="unpack">${icon('folder')} Unpack the game's sources</button></div>` : '';
  scBox.innerHTML = `<div class="sc-top"><span class="fi">${icon('search')}<input class="sc-q" placeholder="Filter" value="${esc(SC.q)}"></span>` +
    `<button data-act="new">${icon('plus')} New</button></div>${note}<div class="sc-list"><table>` +
    d.scripts.map(s => `<tr class="row" data-name="${esc(s.name)}"><td title="${esc(s.name)}">${esc(s.name)}</td><td class="sc-from ${s.from}"${s.mod ? ` title="${esc(s.mod)}"` : ''}>${SC_FROM[s.from]}</td>` +
      `<td title="${s.compiled ? 'Compiled: loose in Scripts' : 'Not compiled here (the game\'s are in its archives)'}">${s.compiled ? icon('check') : ''}</td></tr>`).join('') +
    `</table>${d.total > d.scripts.length ? `<div class="empty-note">${d.scripts.length} of ${d.total.toLocaleString()}: filter to find the rest</div>` : ''}</div>`;
  const q = scBox.querySelector('.sc-q');
  let t; q.oninput = () => { clearTimeout(t); t = setTimeout(() => { SC.q = q.value; scList().then(() => { const n = scBox.querySelector('.sc-q'); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }); }, 220); };
  for (const tr of scBox.querySelectorAll('tr.row')) tr.onclick = () => scOpen(tr.dataset.name);
  scBox.querySelector('[data-act=new]').onclick = scNew;
  const up = scBox.querySelector('[data-act=unpack]');
  if (up) up.onclick = () => pressing(up, scUnpack);
}

async function scUnpack(){
  const yes = await ask('Unpack the game\'s script sources?',
    'This copies the game\'s 14,000 script sources out of Data\\Scripts.zip into Data\\Source\\Scripts, as the Creation Kit offers to. ' +
    'Scripts already there are left as they are. The zip itself isn\'t changed.', 'Unpack', 'Not now');
  if (!yes) return;
  const got = await busy('Unpacking the game\'s script sources', () => post('/api/scripts/unpack', {}));
  if (got.error) return fail(got.error);
  toast(`Unpacked ${got.written.toLocaleString()} sources` + (got.kept ? ` (${got.kept} already there, left as they were)` : ''), 'ok');
  scList();
}

async function scNew(){
  const body = document.createElement('div');
  body.innerHTML = `<label class="fld"><span>Name</span><input class="dlg-in sc-nn" placeholder="MyActivatorScript"></label>` +
    `<label class="fld"><span>Extends</span><select class="sc-ne">${[...new Set(SC_BASES)].map(b => `<option>${b}</option>`).join('')}</select></label>` +
    `<p class="note">What it's attached to: a reference in the world (ObjectReference), a person (Actor), a quest…</p>`;
  const got = await dialog({title: 'New script', body, buttons: [['Cancel', null], ['Make it', b => ({name: b.querySelector('.sc-nn').value.trim(), ext: b.querySelector('.sc-ne').value}), true]]});
  if (!got) return;
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(got.name)) return fail('A script name is letters, digits and _ only.');
  const have = await get('/api/script?name=' + encodeURIComponent(got.name)).catch(() => null);
  if (have && !have.error) return fail(got.name + ' already exists: open it from the list.');
  SC.name = got.name; SC.from = 'new'; SC.text = `Scriptname ${got.name} extends ${got.ext}\n\n`; SC.saved = ''; SC.errors = [];
  scEditor();
}

async function scOpen(name){
  const r = await get('/api/script?name=' + encodeURIComponent(name));
  if (r.error) return fail(r.error);
  SC.name = r.name; SC.from = r.from; SC.archive = r.archive || ''; SC.text = SC.saved = r.text.replace(/\r\n/g, '\n'); SC.errors = [];
  scEditor();
}

function scDirty(){ return SC.text !== SC.saved; }

function scEditor(){
  SC.view = 'edit';
  const to = SC.dest + '\\Source\\Scripts';
  const where = SC.from === 'zip' ? 'The game\'s own, read from Scripts.zip: saving writes your copy to ' + to + '.' :
    SC.from === 'skse' ? 'SKSE\'s, from Scripts\\Source: saving writes a copy to ' + to + '.' :
    SC.from === 'mod' ? 'Another mod\'s: saving writes a copy to ' + to + '.' :
    SC.from === 'archive' ? 'Packed in ' + (SC.archive || 'a mod\'s archive') + ': saving writes a loose copy to ' + to + ', which the game and the compiler use instead.' :
    SC.from === 'new' ? 'New: not saved yet.' : '';
  scBox.innerHTML = `<div class="sc-top"><button class="ib" data-act="back" title="Back to the list">${icon('undo')}</button>` +
    `<b class="sc-name" title="${esc(SC.name)}">${esc(SC.name)}</b><span class="sc-dirty"></span>` +
    `<button data-act="save" title="Save the source (Ctrl+S)">${icon('save')} Save</button>` +
    `<button data-act="compile" title="Save and compile (F7)">${icon('play')} Compile</button></div>` +
    (where ? `<div class="sc-note">${icon('info')}<span>${esc(where)}</span></div>` : '') +
    `<div class="sc-ed"><pre class="sc-gut"></pre><textarea class="sc-ta" spellcheck="false" wrap="off"></textarea></div><div class="sc-errs"></div>`;
  const ta = scBox.querySelector('.sc-ta'), gut = scBox.querySelector('.sc-gut');
  ta.value = SC.text;
  const lines = () => { const n = ta.value.split('\n').length; gut.textContent = Array.from({length: n}, (_x, i) => i + 1).join('\n'); };
  const mark = () => { scBox.querySelector('.sc-dirty').textContent = scDirty() ? '•' : ''; scBox.querySelector('.sc-dirty').title = scDirty() ? 'Not saved' : ''; };
  lines(); mark();
  ta.oninput = () => { SC.text = ta.value; lines(); mark(); };
  ta.onscroll = () => { gut.scrollTop = ta.scrollTop; };
  ta.onkeydown = e => {
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && !e.altKey && e.key.toLowerCase() === 's'){ e.preventDefault(); e.stopPropagation(); scSave(); }
    else if (e.key === 'F7'){ e.preventDefault(); e.stopPropagation(); scCompile(); }
    else if (e.key === 'Tab' && !ctrl){
      e.preventDefault();
      const a = ta.selectionStart, b = ta.selectionEnd;
      ta.setRangeText('\t', a, b, 'end'); ta.oninput();
    }
  };
  scBox.querySelector('[data-act=back]').onclick = async () => {
    if (scDirty() && !await ask('Leave without saving?', SC.name + ' has changes that aren\'t saved.', 'Leave', 'Stay')) return;
    scList();
  };
  const sv = scBox.querySelector('[data-act=save]'), cp = scBox.querySelector('[data-act=compile]');
  sv.onclick = () => pressing(sv, scSave);
  cp.onclick = () => pressing(cp, scCompile);
  scErrors();
  ta.setSelectionRange(0, 0); ta.focus(); ta.scrollTop = 0;
}

function scErrors(log){
  const box = scBox.querySelector('.sc-errs');
  if (!box) return;
  box.innerHTML = SC.errors.length ? SC.errors.map((e, i) => `<div class="sc-err" data-i="${i}">${icon('x')}<span class="mono">${e.line}:${e.col}</span> ${esc(e.text)}</div>`).join('') :
    (log ? `<div class="sc-ok">${icon('check')} ${esc(log)}</div>` : '');
  for (const el of box.querySelectorAll('.sc-err')) el.onclick = () => scGoto(SC.errors[+el.dataset.i]);
}

function scGoto(e){
  const ta = scBox.querySelector('.sc-ta');
  const ls = ta.value.split('\n');
  let at = 0;
  for (let i = 0; i < e.line - 1 && i < ls.length; i++) at += ls[i].length + 1;
  const col = Math.max(0, e.col - 1);
  ta.focus(); ta.setSelectionRange(at + col, at + (ls[e.line - 1] || '').length);
  ta.scrollTop = Math.max(0, (e.line - 5) * parseFloat(getComputedStyle(ta).lineHeight));
}

async function scSave(){
  const got = await post('/api/script/save', {name: SC.name, text: SC.text});
  if (got.error) return fail(got.error);
  SC.saved = SC.text; SC.from = 'source';
  scBox.querySelector('.sc-dirty').textContent = '';
  const n = scBox.querySelector('.sc-note'); if (n) n.remove();
  toast(got.saved.changed ? 'Saved ' + SC.name + '.psc' : 'Nothing changed', 'ok');
}

async function scCompile(){
  const got = await busy('Compiling ' + SC.name, () => post('/api/script/compile', {name: SC.name, text: SC.text}));
  if (got.error) return fail(got.error);
  SC.saved = SC.text; SC.from = 'source';
  if (scBox.querySelector('.sc-dirty')) scBox.querySelector('.sc-dirty').textContent = '';
  const n = scBox.querySelector('.sc-note'); if (n) n.remove();       // (saved now: "New: not saved yet" no longer true)
  SC.errors = got.errors || [];
  scErrors(got.ok ? 'Compiled: ' + SC.name + '.pex is in ' + SC.dest + '\\Scripts' : '');
  if (got.ok) toast('Compiled ' + SC.name, 'ok');
  else if (!SC.errors.length) fail('The compiler made nothing: ' + (got.log || '').trim().split('\n').slice(-2).join(' '));
  else toast(SC.errors.length + ' error' + (SC.errors.length > 1 ? 's' : '') + ': click one to go to its line');
}

// Gameplay › Scripts (Ctrl+Shift+P); right-click anywhere in the view has it under Tools
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    E.push({label: 'Scripts', icon: 'file', group: 'Tools', gicon: 'file', key: 'Ctrl+Shift+P', run: scriptsOpen});
    return E;
  };
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.splice(2, 0, {label: 'Scripts', key: 'Ctrl+Shift+P', run: scriptsOpen});
  addEventListener('keydown', e => {
    if (typing(e) || document.querySelector('.dlg-back')) return;
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'p'){ e.preventDefault(); scriptsOpen(); }
  });
  const keys = KEY_SHEET.find(g => g[0] === 'Everything else');
  if (keys) keys[1].splice(keys[1].length - 1, 0, ['Ctrl+Shift+P', 'Scripts'], ['Ctrl+S / F7', 'In a script: save / compile']);
}

// ---------- scripts attached to a record or a reference: the Scripts card in the Record panel ----------
// Each script with its properties: the ones its source declares (Auto, not hidden) and the ones set. A value is set
// where it stands (one Undo); clearing it leaves the script's default. Add a script by name; its name opens it.
const SCA_PROPS = new Map();
const scaProps = name => SCA_PROPS.get(name.toLowerCase()) || (SCA_PROPS.set(name.toLowerCase(),
  get('/api/script/props?name=' + encodeURIComponent(name)).then(r => r.props || []).catch(() => [])), SCA_PROPS.get(name.toLowerCase()));
const SCA_TYPE = {1: 'Object', 2: 'String', 3: 'Int', 4: 'Float', 5: 'Bool', 11: 'Object[]', 12: 'String[]', 13: 'Int[]', 14: 'Float[]', 15: 'Bool[]'};

async function scriptsCard(key){
  const body = $('rec-body');
  if (!body || key.startsWith('+C')) return;
  let got;
  try { got = await get('/api/vmad?key=' + encodeURIComponent(key)); } catch (e) { return; }
  if (!got || got.error || (!got.editable && !got.vmad.scripts.length)) return;
  let card = body.querySelector('.sca');
  if (!card){
    card = document.createElement('div');
    card.className = 'card sca';
    const raw = body.querySelector('details.card');
    raw ? body.insertBefore(card, raw) : body.appendChild(card);
  }
  const v = got.vmad, edit = got.editable;
  const declared = await Promise.all(v.scripts.map(s => scaProps(s.name)));
  const send = async (nv, label) => {
    const r = await post('/api/vmad', {key, vmad: nv, label});
    if (r.error) return fail(r.error);
    showEdits(r.edits);
    scriptsCard(key);
  };
  const copy = () => JSON.parse(JSON.stringify(v));
  const valueHtml = (si, pr, t, val, set) => {
    const at = `data-s="${si}" data-p="${esc(pr)}" data-t="${t}"`;
    if (!edit) return esc(Array.isArray(val) ? (t === 1 ? (val[1] || val[0]) : val.map(x => Array.isArray(x) ? x[1] || x[0] : x).join(', ')) : val === undefined ? '' : String(val));
    if (t === 1) return `<span class="rp-cf">${set && val && val[0] ? `<a data-go="${esc(val[0])}" title="${esc(val[0])}">${esc(val[1] || val[0])}</a>` : '<em>none</em>'}<button class="ib" ${at} data-pick="1" title="Use the record picked in the Object Window, or the thing selected in the Render Window">${icon('pin')}</button></span>`;
    if (t === 11) return `<span class="rp-chips">${(set ? val : []).map((o, j) => `<span class="chip"><a data-go="${esc(o[0])}">${esc(o[1] || o[0])}</a><button class="ib" ${at} data-rmj="${j}">${icon('x')}</button></span>`).join('')}<button class="ib" ${at} data-pick="add" title="Add the record picked in the Object Window">${icon('plus')}</button></span>`;
    if (t === 5) return `<input type="checkbox" ${at} ${set && val ? 'checked' : ''}>`;
    if (t === 3 || t === 4) return `<input type="number" step="${t === 4 ? 'any' : 1}" ${at} value="${set ? (t === 4 ? +(+val).toPrecision(7) : val) : ''}">`;
    if (t >= 12) return `<input ${at} value="${set ? esc(val.join(', ')) : ''}" placeholder="a, b, c">`;
    return `<input ${at} value="${set ? esc(val) : ''}">`;
  };
  // (Auto-fill, as the CK's: offered while an object property isn't set)
  const unset = v.scripts.some((s, si) => declared[si].some(d => d.type === 1 && !s.props.some(p => p.name.toLowerCase() === d.name.toLowerCase())));
  card.innerHTML = `<h5>${icon('file')}Scripts${v.scripts.length ? ' <em>' + v.scripts.length + '</em>' : ''}` +
    (typeof blocksOpen === 'function' && got.blocks !== false ? `<button class="sca-blocks" title="Blocks: make what it does from blocks, no programming">Blocks</button>` : '') +
    (edit && unset ? `<button class="sca-fill" title="Auto-fill: each property not set gets the record whose editor ID is its name, as the Creation Kit's Auto-Fill All (one Undo)">Auto-fill</button>` : '') +
    `</h5><div class="cb">` +
    v.scripts.map((s, si) => {
      const setBy = new Map(s.props.map(p => [p.name.toLowerCase(), p]));
      const rows = declared[si].map(d => ({name: d.name, type: d.type, of: d.of, def: d.default, p: setBy.get(d.name.toLowerCase())}))
        .concat(s.props.filter(p => !declared[si].some(d => d.name.toLowerCase() === p.name.toLowerCase())).map(p => ({name: p.name, type: p.type, of: SCA_TYPE[p.type], p})));
      return `<div class="sca-s"><div class="sca-h"><a class="sca-n" data-open="${esc(s.name)}" title="Open the script">${esc(s.name)}</a>` +
        (edit ? `<button class="ib" data-rms="${si}" title="Take the script off">${icon('x')}</button>` : '') + `</div>` +
        (rows.length ? `<table class="sca-t">` + rows.map(r => `<tr class="${r.p ? '' : 'unset'}"><td title="${esc(r.of || '')}${r.def ? ' = ' + esc(r.def) : ''}">${esc(r.name)}</td>` +
          `<td>${valueHtml(si, r.name, r.type, r.p ? r.p.value : undefined, !!r.p)}</td>` +
          `<td>${edit && r.p ? `<button class="ib" data-s="${si}" data-clear="${esc(r.name)}" title="Clear: the script's own default">${icon('x')}</button>` : ''}</td></tr>`).join('') + '</table>' :
          '<div class="empty-note">No properties to fill' + (declared[si].length ? '' : ' (or no source here to read them from)') + '</div>') + '</div>';
    }).join('') +
    (edit ? `<div class="sca-add"><input list="sca-dl" placeholder="Add a script by name…"><datalist id="sca-dl"></datalist><button data-act="add">${icon('plus')}</button></div>` :
      `<div class="empty-note">${esc(got.why || '')}</div>`) + '</div>';
  for (const a of card.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const a of card.querySelectorAll('[data-open]')) a.onclick = () => { scriptsOpen(); scOpen(a.dataset.open); };
  const bkb = card.querySelector('.sca-blocks');
  if (bkb) bkb.onclick = () => blocksOpen(key);
  if (!edit) return;
  const fill = card.querySelector('.sca-fill');
  if (fill) fill.onclick = async () => {
    const r = await post('/api/script/autofill', {key});
    if (r.error) return fail(r.error);
    showEdits(r.edits);
    scriptsCard(key);
    toast(r.filled.length ? 'Filled ' + r.filled.join(', ') + (r.left.length ? '. No record named ' + r.left.join(', ') : '') :
      'Nothing to fill: no record is named ' + r.left.join(', '), r.filled.length ? 'ok' : 'info', 6000);
  };
  const setProp = (si, name, t, value, label) => {
    const nv = copy(), s = nv.scripts[si];
    const p = s.props.find(x => x.name.toLowerCase() === name.toLowerCase());
    if (p){ p.value = value; p.status = 1; } else s.props.push({name, type: t, status: 1, value});
    return send(nv, label || 'Set ' + name);
  };
  for (const el of card.querySelectorAll('input[data-s]')){
    const si = +el.dataset.s, name = el.dataset.p, t = +el.dataset.t;
    el.onkeydown = e => { if (e.key === 'Enter') el.blur(); };
    el.onchange = () => {
      let val;
      if (t === 5) val = el.checked ? 1 : 0;
      else if (t === 3) { val = parseInt(el.value); if (isNaN(val)) return; }
      else if (t === 4) { val = parseFloat(el.value); if (isNaN(val)) return; }
      else if (t === 2) val = el.value;
      else { const parts = el.value.split(',').map(x => x.trim()).filter(Boolean); val = t === 12 ? parts : parts.map(x => t === 14 ? parseFloat(x) : parseInt(x)).filter(x => !isNaN(x)); }
      setProp(si, name, t, val);
    };
  }
  for (const b of card.querySelectorAll('[data-pick]')) b.onclick = () => {
    const si = +b.dataset.s, name = b.dataset.p, t = +b.dataset.t;
    const p = pickForm(true); if (!p) return;
    if (t === 1) return setProp(si, name, 1, [p.key, p.name, -1]);
    const cur = (v.scripts[si].props.find(x => x.name.toLowerCase() === name.toLowerCase()) || {}).value || [];
    setProp(si, name, 11, cur.concat([[p.key, p.name, -1]]));
  };
  for (const b of card.querySelectorAll('[data-rmj]')) b.onclick = () => {
    const si = +b.dataset.s, name = b.dataset.p;
    const cur = v.scripts[si].props.find(x => x.name.toLowerCase() === name.toLowerCase()).value;
    setProp(si, name, 11, cur.filter((_x, j) => j !== +b.dataset.rmj));
  };
  for (const b of card.querySelectorAll('[data-clear]')) b.onclick = () => {
    const nv = copy(); const s = nv.scripts[+b.dataset.s];
    s.props = s.props.filter(x => x.name.toLowerCase() !== b.dataset.clear.toLowerCase());
    send(nv, 'Clear ' + b.dataset.clear);
  };
  for (const b of card.querySelectorAll('[data-rms]')) b.onclick = () => {
    const nv = copy(); const gone = nv.scripts.splice(+b.dataset.rms, 1)[0];
    send(nv, 'Take off ' + gone.name);
  };
  const inp = card.querySelector('.sca-add input'), dl = card.querySelector('#sca-dl');
  let t;
  inp.oninput = () => { clearTimeout(t); t = setTimeout(async () => {
    const d = await get('/api/scripts?q=' + encodeURIComponent(inp.value.trim()));
    const re = typeof bkReusables === 'function' ? await bkReusables() : [];
    dl.innerHTML = re.filter(r => ('blocks: ' + r.name).toLowerCase().includes(inp.value.trim().toLowerCase())).map(r => `<option value="Blocks: ${esc(r.name)}">`).join('') +
      d.scripts.slice(0, 40).map(s => `<option value="${esc(s.name)}">`).join('');
  }, 200); };
  const add = async () => {
    const name = inp.value.trim();
    if (/^Blocks: /.test(name) && typeof bkAttach === 'function') return bkAttach(key, name.slice(8));
    if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(name)) return fail('A script name is letters, digits and _ only.');
    if (v.scripts.some(s => s.name.toLowerCase() === name.toLowerCase())) return fail(name + ' is on it already.');
    const have = await get('/api/script?name=' + encodeURIComponent(name)).catch(() => null);
    const nv = copy(); nv.scripts.push({name: have && !have.error ? have.name : name, status: 0, props: []});
    await send(nv, 'Attach ' + name);
    if (!have || have.error) toast('There\'s no source for ' + name + ' here: attached by name only');
  };
  inp.onkeydown = e => { if (e.key === 'Enter') add(); };
  card.querySelector('[data-act=add]').onclick = add;
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    if (key) scriptsCard(key);
  };
}

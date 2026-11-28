// ---------- Papyrus scripts (scripts.py): the list, an editor, compiling with the Creation Kit's compiler ----------
// A panel of its own (World › Scripts). The list shows yours first, then SKSE's and the game's (read straight out of
// Scripts.zip until its sources are unpacked, which is asked for once, as the CK does). Open one to edit it: Ctrl+S
// saves the source into Data\Source\Scripts, F7 saves and compiles into Data\Scripts; an error's line is a click away.
const SC = {view: 'list', q: '', name: null, text: '', saved: '', from: '', errors: [], busy: false};
const SC_BASES = ['ObjectReference', 'Actor', 'Quest', 'ReferenceAlias', 'ActiveMagicEffect', 'Form', 'Activator',
  'ObjectReference', 'MiscObject', 'Weapon', 'Armor', 'Book', 'Furniture', 'Door', 'Container', 'Faction', 'Spell', 'Scene', 'TopicInfo'];
const SC_FROM = {own: 'yours', skse: 'SKSE', game: 'game'};

const scBox = document.createElement('div');
scBox.className = 'sc';
panel('scripts', 'Scripts', 'file', scBox);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('scripts')) && !DOCK.layout.float.scripts &&
    !DOCK.layout.closed.includes('scripts')) DOCK.layout.closed.push('scripts');

function scriptsOpen(){
  const L = DOCK.layout;
  if (L.closed.includes('scripts') && !L.float.scripts){
    openPanel('scripts');
    const r = document.getElementById('render').getBoundingClientRect();
    floatPanel('scripts', r.left + 30, r.top + 30);           // (an editor wants room: over the Render Window)
    L.float.scripts.w = Math.max(320, Math.min(760, innerWidth - r.left - 50)); L.float.scripts.h = Math.min(640, r.height - 60);
    dockPlace(); dockSave();
  } else openPanel('scripts');
  if (SC.view === 'list') scList();
}

async function scList(){
  SC.view = 'list';
  const d = await get('/api/scripts?q=' + encodeURIComponent(SC.q));
  const st = d.status;
  const note = !st.compiler ? `<div class="sc-note">${icon('info')} To compile, install the Creation Kit (Steam › Library › Tools). You can read and edit scripts without it.</div>` :
    !st.unpacked ? `<div class="sc-note">${icon('info')} The game's script sources are still zipped (${st.in_zip.toLocaleString()} in Scripts.zip). Compiling needs them unpacked into Data\\Source\\Scripts.
      <button data-act="unpack">${icon('folder')} Unpack the game's sources</button></div>` : '';
  scBox.innerHTML = `<div class="sc-top"><span class="fi">${icon('search')}<input class="sc-q" placeholder="Filter" value="${esc(SC.q)}"></span>` +
    `<button data-act="new">${icon('plus')} New</button></div>${note}<div class="sc-list"><table>` +
    d.scripts.map(s => `<tr class="row" data-name="${esc(s.name)}"><td>${esc(s.name)}</td><td class="sc-from ${s.from}">${SC_FROM[s.from]}</td>` +
      `<td title="${s.compiled ? 'Compiled: in Data\\Scripts' : 'Not compiled here (the game\'s are in its archives)'}">${s.compiled ? icon('check') : ''}</td></tr>`).join('') +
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
  SC.name = r.name; SC.from = r.from; SC.text = SC.saved = r.text.replace(/\r\n/g, '\n'); SC.errors = [];
  scEditor();
}

function scDirty(){ return SC.text !== SC.saved; }

function scEditor(){
  SC.view = 'edit';
  const where = SC.from === 'zip' ? 'The game\'s own, read from Scripts.zip: saving writes your copy to Data\\Source\\Scripts.' :
    SC.from === 'skse' ? 'SKSE\'s, from Data\\Scripts\\Source: saving writes a copy to Data\\Source\\Scripts.' :
    SC.from === 'new' ? 'New: not saved yet.' : '';
  scBox.innerHTML = `<div class="sc-top"><button class="ib" data-act="back" title="Back to the list">${icon('undo')}</button>` +
    `<b class="sc-name" title="${esc(SC.name)}">${esc(SC.name)}</b><span class="sc-dirty"></span>` +
    `<button data-act="save" title="Save the source (Ctrl+S)">${icon('save')} Save</button>` +
    `<button data-act="compile" title="Save and compile (F7)">${icon('play')} Compile</button></div>` +
    (where ? `<div class="sc-note">${esc(where)}</div>` : '') +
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
    if (ctrl && e.key.toLowerCase() === 's'){ e.preventDefault(); e.stopPropagation(); scSave(); }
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
  SC.errors = got.errors || [];
  scErrors(got.ok ? 'Compiled: ' + SC.name + '.pex is in Data\\Scripts' : '');
  if (got.ok) toast('Compiled ' + SC.name, 'ok');
  else if (!SC.errors.length) fail('The compiler made nothing: ' + (got.log || '').trim().split('\n').slice(-2).join(' '));
  else toast(SC.errors.length + ' error' + (SC.errors.length > 1 ? 's' : '') + ': click one to go to its line');
}

// World › Scripts (Ctrl+Shift+P); right-click anywhere in the view has it under Tools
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

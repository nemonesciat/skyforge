// ---------- records in plain fields: items, leveled lists, recipes, containers (schema.py) ----------
// The Record panel shows the record's fields in words, each one changed where it stands: one Undo a change, saved
// into your plugin as an override with Save. A form field (an enchantment, a list's item) takes the record picked
// in the Object Window. Revert puts the record back as the game has it.
function pickedRecord(){
  const tr = $('obj-list') && $('obj-list').querySelector('tr.on');
  return tr ? {key: tr.dataset.key, name: (tr.cells[1] && tr.cells[1].textContent) || tr.cells[0].textContent} : null;
}
function needPicked(){
  const p = pickedRecord();
  if (!p) toast('Pick a record in the Object Window first, then use it here');
  return p;
}

function recordPlain(box, r){
  const send1 = async (set, label) => {
    // (a character's face is made for its race and sex: changing either shows the dark face until it's made again)
    if (r.type === 'NPC_' && ('RNAM' in set || ('ACBS.flags' in set && ((set['ACBS.flags'] ^ (r.plain.find(f => f.path === 'ACBS.flags') || {}).value) & 1))))
      toast('Its face in the game is made for the old race and sex: it will look dark until the face is made again (not in Skyforge yet)');
    const got = await post('/api/record/edit', {key: r.key, set, label});
    if (got.error){ fail(got.error); return draw(); }
    if (got.edits) showEdits(got.edits);
    r.plain = got.plain; r.changed = true;
    draw();
  };
  const draw = () => {
    const rows = r.plain.map((f, n) => {
      const id = `data-n="${n}"`;
      if (f.kind === 'text') return `<div class="rp-row${f.long ? ' long' : ''}"><span>${esc(f.label)}</span>` +
        (f.long ? `<textarea ${id} rows="4">${esc(f.value)}</textarea>` : `<input ${id} value="${esc(f.value)}">`) + `</div>`;
      if (f.kind === 'int' || f.kind === 'float') return `<div class="rp-row"><span>${esc(f.label)}</span><input ${id} type="number" step="${f.kind === 'int' ? 1 : 'any'}" value="${f.kind === 'float' ? +(+f.value).toPrecision(7) : f.value}"></div>`;
      if (f.kind === 'enum') return `<div class="rp-row"><span>${esc(f.label)}</span><select ${id}>${f.choices.map(([v, l]) => `<option value="${v}" ${v === f.value ? 'selected' : ''}>${esc(l)}</option>`).join('')}${f.choices.some(([v]) => v === f.value) ? '' : `<option selected value="${f.value}">${f.value}</option>`}</select></div>`;
      if (f.kind === 'flags') return `<div class="rp-row flags"><span>${esc(f.label)}</span><div class="rp-flags">${f.choices.map(([v, l]) => `<label><input type="checkbox" ${id} data-bit="${v}" ${(f.value & v) ? 'checked' : ''}>${esc(l)}</label>`).join('')}</div></div>`;
      if (f.kind === 'fid') return `<div class="rp-row"><span>${esc(f.label)}</span><div class="rp-fid">` +
        (f.value ? `<a data-go="${esc(f.value)}" title="${esc(f.value)}">${esc(f.name || f.value)}</a>` : '<em>none</em>') +
        `<button class="ib" ${id} data-act="pick" title="Use the record picked in the Object Window">${icon('pin')}</button>` +
        (f.value ? `<button class="ib" ${id} data-act="clear" title="Clear">${icon('x')}</button>` : '') + `</div></div>`;
      if (f.kind === 'fids') return `<div class="rp-row long"><span>${esc(f.label)}</span><div class="rp-chips">` +
        f.value.map(([k, nm], j) => `<span class="chip"><a data-go="${esc(k)}">${esc(nm || k)}</a><button class="ib" ${id} data-act="rm" data-j="${j}">${icon('x')}</button></span>`).join('') +
        `<button class="ib" ${id} data-act="add" title="Add the record picked in the Object Window">${icon('plus')}</button></div></div>`;
      if (f.kind === 'list') return `<div class="rp-row long"><span>${esc(f.label)} <em>${f.value.length}</em></span><table class="rp-list"><tr>${f.columns.map(c => `<th>${esc(c[1])}</th>`).join('')}<th></th></tr>` +
        f.value.map((row, j) => `<tr>${f.columns.map(([c, _l, k]) => k === 'fid' ? `<td><a data-go="${esc(row[c][0])}" title="${esc(row[c][0])}">${esc(row[c][1] || row[c][0])}</a>` +
            (row._conds ? ` <em title="Its conditions are kept as they are">if ${row._conds}</em>` : '') + `</td>` :
          `<td><input type="number" step="${k === 'float' ? 'any' : 1}" ${id} data-j="${j}" data-c="${c}" value="${k === 'float' ? +(+row[c]).toPrecision(7) : row[c]}"></td>`).join('')}<td><button class="ib" ${id} data-act="rmrow" data-j="${j}" title="Take it out">${icon('x')}</button></td></tr>`).join('') +
        `</table><button class="rp-add" ${id} data-act="addrow">${icon('plus')} Add the record picked in the Object Window</button></div>`;
      return '';
    }).join('');
    box.innerHTML = `<div class="card"><h5>${esc(r.type)} fields${r.new ? ' · new' : r.changed ? ' · changed' : ''}</h5><div class="cb rp">${rows}` +
      `<div class="rp-acts"><button data-act="dup" title="A new record of your own, a copy of this one (Duplicate)">${icon('copy')} Duplicate</button>` +
      (r.new ? `<button data-act="del" title="Take this new record away">${icon('trash')} Delete</button>` :
        r.changed ? `<button class="rp-revert" data-act="revert">${icon('revert')} Back to the game's own</button>` : '') + `</div></div></div>`;
    wire();
  };
  // (a list or keyword field as the server wants it back: plain keys)
  // (a row that came from the record keeps its _n, so the server keeps what the columns don't show: conditions)
  const listValue = f => f.value.map(row => Object.assign(Object.fromEntries(f.columns.map(([c, _l, k]) => [c, k === 'fid' ? row[c][0] : row[c]])),
    row._n !== undefined ? {_n: row._n} : {}));
  const wire = () => {
    for (const a of box.querySelectorAll('[data-go]')) a.onclick = () => a.dataset.go && showRecord(a.dataset.go);
    for (const el of box.querySelectorAll('input[data-n]:not([type=checkbox]), textarea[data-n], select[data-n]')){
      const f = r.plain[+el.dataset.n];
      el.onkeydown = e => { if (e.key === 'Enter' && el.tagName !== 'TEXTAREA') el.blur(); };
      el.onchange = () => {
        if (f.kind === 'list'){
          const col = f.columns.find(([c]) => c === el.dataset.c);
          const v = listValue(f); v[+el.dataset.j][el.dataset.c] = (col && col[2] === 'float' ? parseFloat(el.value) : parseInt(el.value)) || 0;
          return send1({[f.path]: v}, 'Change ' + f.label.toLowerCase());
        }
        const v = f.kind === 'int' || f.kind === 'enum' ? parseInt(el.value) : f.kind === 'float' ? parseFloat(el.value) : el.value;
        if (f.kind !== 'text' && isNaN(v)){ el.value = f.value; return; }
        send1({[f.path]: v}, f.label);
      };
    }
    for (const cb of box.querySelectorAll('input[type=checkbox][data-n]')){
      const f = r.plain[+cb.dataset.n];
      cb.onchange = () => send1({[f.path]: cb.checked ? (f.value | +cb.dataset.bit) : (f.value & ~+cb.dataset.bit)}, f.label);
    }
    for (const b of box.querySelectorAll('[data-act]')){
      const f = b.dataset.n !== undefined ? r.plain[+b.dataset.n] : null;
      b.onclick = async () => {
        const act = b.dataset.act;
        if (act === 'dup') return duplicateRecord(r.key);
        if (act === 'del') return deleteRecord(r.key);
        if (act === 'revert'){
          const got = await post('/api/record/revert', {key: r.key});
          if (got.error) return fail(got.error);
          showEdits(got.edits); r.plain = got.plain; r.changed = false; return draw();
        }
        if (act === 'clear') return send1({[f.path]: ''}, 'Clear ' + f.label.toLowerCase());
        if (act === 'pick'){ const p = needPicked(); if (p) send1({[f.path]: p.key}, f.label); return; }
        if (act === 'rm') return send1({[f.path]: f.value.filter((_x, j) => j !== +b.dataset.j).map(([k]) => k)}, 'Take out of ' + f.label.toLowerCase());
        if (act === 'add'){ const p = needPicked(); if (p) send1({[f.path]: f.value.map(([k]) => k).concat([p.key])}, 'Add to ' + f.label.toLowerCase()); return; }
        if (act === 'rmrow') return send1({[f.path]: listValue(f).filter((_x, j) => j !== +b.dataset.j)}, 'Take out of ' + f.label.toLowerCase());
        if (act === 'addrow'){
          const p = needPicked(); if (!p) return;
          const row = Object.fromEntries(f.columns.map(([c, _l, k]) => [c, k === 'fid' ? p.key : f.path === 'EFID' ? 0 : 1]));
          return send1({[f.path]: listValue(f).concat([row])}, 'Add to ' + f.label.toLowerCase());
        }
      };
    }
  };
  draw();
}

// ---------- new records: Duplicate (as the CK's Object Window has it), Delete ----------
let EDITABLE = new Set();      // (the types schema.py knows, as the server says)
get('/api/state').then(s => { EDITABLE = new Set(s.editable || []); });
async function objectsChanged(select){
  const tree = await get('/api/objects'); drawTree(tree);
  if (S.kind) await showKind(S.kind);
  const tr = select && [...$('obj-list').querySelectorAll('tr.row')].find(x => x.dataset.key === select);
  if (tr){ mark($('obj-list'), tr); tr.scrollIntoView({block: 'nearest'}); }
}
async function duplicateRecord(key){
  const got = await post('/api/record/new', {from: key});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  await objectsChanged(got.key);
  await showRecord(got.key);
  toast('A copy of your own: give it an editor ID and change what you like');
}
async function deleteRecord(key){
  const got = await post('/api/record/delete', {key});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  await objectsChanged();
  $('rec-body').innerHTML = '<div class="empty-note">Deleted (Undo brings it back).</div>';
  S.recordShown = null;
}
{
  const before = recordEntries;
  recordEntries = function(key, edid){
    const out = before(key, edid);
    if (key.startsWith('+R')){
      out.push({label: 'Delete', icon: 'trash', quick: true, run: () => deleteRecord(key)});
    }
    if (EDITABLE.has(S.kind)) out.splice(1, 0, {label: 'Duplicate', icon: 'copy', quick: true, run: () => duplicateRecord(key)});
    return out;
  };
}

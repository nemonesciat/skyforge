// ---------- AI packages: their data (where, what, yes/no settings) and procedure tree (schema.py 'pkdata', 'pktree') ----------
// A package is a procedure tree (Sequence › Travel › Sandbox…) fed by data inputs: a place to go, a thing to use, a
// radius, yes/no settings. Most of the game's packages take the tree from a template (Sandbox, Travel…) and only set
// the data: those show the template's tree to read and their own values to change. A package with a tree of its own
// changes its branches' conditions and flags, and copies or takes out branches; what isn't shown is kept as it was.
const PKG_TYPED = {Location: new Set([0, 1, 4, 6]), SingleRef: new Set([0, 1, 3]), TargetSelector: new Set([0, 1, 3])};
const PKG_OBJECTS = ['ACTI', 'FURN', 'DOOR', 'STAT', 'CONT', 'NPC_', 'FLST', 'SPEL', 'SHOU', 'FACT', ...ITEM_TYPES];
const pkgKey = v => Array.isArray(v) ? v[0] : (v || '');
// (what a value's form is picked from: a placed reference from the Render Window or the Object Window, else a search)
function pkgFormKinds(row){
  if (row.type === 'Location') return {0: 'ref', 1: ['CELL'], 4: PKG_OBJECTS, 6: ['KYWD']}[row.how];
  if (row.type === 'Topic') return ['DIAL'];
  return {0: 'ref', 1: PKG_OBJECTS, 3: ['KYWD']}[row.how];
}

RP_KINDS.pkdata = (el, f, r, send1) => {
  const rows = f.value.map(x => Object.assign({}, x));
  const kinds = f.kinds || {location: [], target: [], objects: []};
  const back = () => rows.map(x => { const o = Object.assign({}, x); delete o.words; delete o.name;
    for (const k of ['form', 'topic']) if (k in o) o[k] = pkgKey(o[k]); return o; });
  const save = label => send1({[f.path]: back()}, label);
  const opts = (pairs, v) => pairs.map(([k, l]) => `<option value="${k}" ${+k === v ? 'selected' : ''}>${esc(l)}</option>`).join('') +
    (pairs.some(([k]) => +k === v) ? '' : `<option selected value="${v}">${v}</option>`);
  const form = (x, j) => {
    const what = pkgFormKinds(x);
    return `<span class="pkg-f">${pkgKey(x.form || x.topic) ? `<a data-go="${esc(pkgKey(x.form || x.topic))}" title="${esc(pkgKey(x.form || x.topic))}">${esc((x.form || x.topic)[1] || pkgKey(x.form || x.topic))}</a>` : '<em>none</em>'}` +
      (what === 'ref' ? `<button class="ib" data-pin="${j}" title="Use the thing selected in the Render Window (or the record picked in the Object Window)">${icon('pin')}</button>`
        : `<button class="ib" data-pk="${j}" title="Choose: search for one">${icon('search')}</button>`) + `</span>`;
  };
  const body = (x, j) => {
    const t = x.type;
    if (t === 'Bool') return `<label class="pkg-b"><input type="checkbox" data-bool="${j}" ${x.value ? 'checked' : ''}>${x.value ? 'Yes' : 'No'}</label>`;
    if (t === 'Int' || t === 'Float') return `<input type="number" step="${t === 'Int' ? 1 : 'any'}" data-num="${j}" value="${t === 'Float' ? +(+x.value).toPrecision(7) : x.value}">`;
    if (t === 'Topic') return x.subtype !== undefined ? `<span>${esc(x.subtype)}</span>` : form(x, j);
    if (x.how === undefined) return `<em>${esc(t === 'ObjectList' ? 'a list (kept as it is)' : 'kept as it is')}</em>`;
    const loc = t === 'Location', typed = PKG_TYPED[t].has(x.how);
    const objtype = (loc && x.how === 5) || (!loc && x.how === 2), alias = (loc && (x.how === 8 || x.how === 9)) || (!loc && x.how === 4);
    return `<div class="pkg-l"><select data-how="${j}">${opts(loc ? kinds.location : kinds.target, x.how)}</select></div>` +
      `<div class="pkg-l">${typed ? form(x, j) : objtype ? `<select data-n2="${j}">${opts(kinds.objects, x.num)}</select>` :
        alias ? `<label title="The quest's alias, by its number">alias <input type="number" data-n2="${j}" value="${x.num}"></label>` : ''}` +
      `<label title="${loc ? 'How far around it counts (0: the place itself)' : 'How many (0: any)'}">${loc ? 'radius' : 'count'} <input type="number" data-x="${j}" value="${loc ? x.radius : x.count}"></label></div>`;
  };
  el.innerHTML = rows.length ? rows.map((x, j) => `<div class="pkg-r"><div class="pkg-h"><b title="Data input ${x.index}: ${esc(x.type)}">${esc(x.name || x.type)}</b><span>${esc(x.type)}</span></div>${body(x, j)}</div>`).join('')
    : '<em class="pkg-none">None</em>';
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const c of el.querySelectorAll('[data-bool]')) c.onchange = () => { rows[+c.dataset.bool].value = c.checked; save('Change a package setting'); };
  for (const i of el.querySelectorAll('[data-num]')) i.onchange = () => {
    const x = rows[+i.dataset.num], v = x.type === 'Int' ? parseInt(i.value) : parseFloat(i.value);
    if (isNaN(v)) return; x.value = v; save('Change a package setting');
  };
  for (const s of el.querySelectorAll('[data-how]')) s.onchange = () => {
    const x = rows[+s.dataset.how]; x.how = +s.value;
    if (PKG_TYPED[x.type].has(x.how)){ x.form = ''; delete x.num; } else { x.num = 0; delete x.form; }
    save(x.type === 'Location' ? 'Change where a package happens' : 'Change a package\'s target');
  };
  for (const s of el.querySelectorAll('[data-n2]')) s.onchange = () => { const x = rows[+s.dataset.n2]; x.num = parseInt(s.value) || 0; save('Change a package setting'); };
  for (const i of el.querySelectorAll('[data-x]')) i.onchange = () => {
    const x = rows[+i.dataset.x], v = parseInt(i.value); if (isNaN(v)) return;
    x[x.type === 'Location' ? 'radius' : 'count'] = v; save('Change a package setting');
  };
  for (const b of el.querySelectorAll('[data-pin]')) b.onclick = () => {
    const p = pickForm(true); if (!p) return;
    rows[+b.dataset.pin].form = [p.key, p.name]; save('Change where a package happens');
  };
  for (const b of el.querySelectorAll('[data-pk]')) b.onclick = async () => {
    const x = rows[+b.dataset.pk], types = pkgFormKinds(x);
    const k = await pickRecord(b, Array.isArray(types) ? types : null, x.name || x.type); if (!k) return;
    x[x.type === 'Topic' ? 'topic' : 'form'] = k; save(x.type === 'Location' ? 'Change where a package happens' : 'Change a package setting');
  };
};

RP_KINDS.pktree = (el, f, r, send1, redraw) => {
  const own = f.value.length > 0, rows = (own ? f.value : (f.shown || [])).map(x => JSON.parse(JSON.stringify(x)));
  const words = f.outline || [];
  r._pkopen = r._pkopen || new Set();
  const back = () => rows.map(x => { const o = {depth: x.depth, type: x.type, conds: x.conds};
    if ('_n' in x) o._n = x._n; else o._copy = x._copy;
    if ('flags' in x) o.flags = x.flags; if ('pflags' in x) o.pflags = x.pflags; return o; });
  const save = label => send1({[f.path]: back()}, label);
  const sub = j => { let k = j + 1; while (k < rows.length && rows[k].depth > rows[j].depth) k++; return k; };   // (end of its branches)
  const head = (f.line ? `<div class="pkg-line" title="${esc(f.line)}">${esc(f.line)}</div>` : '') +
    (own ? '' : f.template ? `<div class="pkg-note">${icon('info')}From its template <a data-go="${esc(f.template[0])}">${esc(f.template[1] || f.template[0])}</a>: change the tree there, this package's values under Data.</div>` : '');
  el.innerHTML = head + rows.map((x, j) => {
    const comp = !('proc' in x), open = r._pkopen.has(j);
    const ctl = !own ? '' : comp
      ? `<select data-type="${j}" title="How its branches run">${['Sequence', 'Stacked', 'Simultaneous', 'Random'].map(t => `<option ${t === x.type ? 'selected' : ''}>${t}</option>`).join('')}</select>` +
        `<label title="Starts again from the first branch when the last is done"><input type="checkbox" data-fl="${j}" ${x.flags & 1 ? 'checked' : ''}>Repeats</label>`
      : `<label title="When this procedure succeeds, the whole package is done"><input type="checkbox" data-pf="${j}" ${x.pflags & 1 ? 'checked' : ''}>Ends package</label>`;
    const acts = own && x.depth ? `<button class="ib" data-cp="${j}" title="Copy this branch (and what's under it) after it">${icon('copy')}</button>` +
      `<button class="ib" data-rm="${j}" title="Take this branch (and what's under it) out">${icon('x')}</button>` : '';
    return `<div class="pkg-br" style="margin-left:${x.depth * 14}px"><div class="pkg-h"><b title="${esc(words[j] || '')}">${esc(comp ? x.type : x.proc)}</b>` +
      `<a class="rp-if${open ? ' on' : ''}" data-if="${j}" title="Only when: this branch's conditions">${x.conds.length ? 'if ' + x.conds.length : own ? '+ if' : ''}</a>${acts}</div>` +
      (comp ? '' : `<div class="pkg-w">${esc((words[j] || '').replace(/^[^(]*\(?/, '').replace(/\)$/, ''))}</div>`) +
      (ctl ? `<div class="pkg-l">${ctl}</div>` : '') +
      (open ? `<div class="rp-conds pkg-c" data-c="${j}"></div>` : '') + `</div>`;
  }).join('') + (rows.length ? '' : '<em class="pkg-none">None</em>');
  for (const a of el.querySelectorAll('[data-go]')) a.onclick = () => showRecord(a.dataset.go);
  for (const a of el.querySelectorAll('[data-if]')) a.onclick = () => { const j = +a.dataset.if; r._pkopen.has(j) ? r._pkopen.delete(j) : r._pkopen.add(j); RP_KINDS.pktree(el, f, r, send1, redraw); };
  for (const c of el.querySelectorAll('[data-c]')){
    const j = +c.dataset.c;
    if (own) condEditor(c, rows[j].conds, v => { rows[j].conds = v; return save('Change a branch\'s conditions'); });
    else c.innerHTML = rows[j].conds.map(d => `<div class="pkg-w">${esc(d.name)} ${['==', '!=', '>', '>=', '<', '<='][d.op] || ''} ${d.glob ? esc(pkgKey(d.glob)) : d.value}</div>`).join('');
  }
  for (const s of el.querySelectorAll('[data-type]')) s.onchange = () => { rows[+s.dataset.type].type = s.value; save('Change a branch'); };
  for (const c of el.querySelectorAll('[data-fl]')) c.onchange = () => { const x = rows[+c.dataset.fl]; x.flags = c.checked ? x.flags | 1 : x.flags & ~1; save('Change a branch'); };
  for (const c of el.querySelectorAll('[data-pf]')) c.onchange = () => { const x = rows[+c.dataset.pf]; x.pflags = c.checked ? x.pflags | 1 : x.pflags & ~1; save('Change a branch'); };
  for (const b of el.querySelectorAll('[data-rm]')) b.onclick = () => { const j = +b.dataset.rm; rows.splice(j, sub(j) - j); r._pkopen.clear(); save('Take out a branch'); };
  for (const b of el.querySelectorAll('[data-cp]')) b.onclick = () => {
    const j = +b.dataset.cp, end = sub(j);
    const copy = rows.slice(j, end).map(x => { const o = JSON.parse(JSON.stringify(x)); o._copy = '_n' in x ? x._n : x._copy; delete o._n; return o; });
    rows.splice(end, 0, ...copy); r._pkopen.clear(); save('Copy a branch');
  };
};

// ---------- a package's and a scene's script fragments (server package_fragments / scene_fragments): the CK's PF_ /
// SF_ script. Compile saves the script and compiles it with the CK's compiler; only when it compiles does the record
// change (one Undo). Empty code and Compile takes the fragment away. fragBox draws one fragment, as quests.js's
// fragEditor and dialogue.js's response fragments do; what's typed and not compiled yet is kept in FRAG_DRAFT.
const FRAG_DRAFT = {};
function fragBox(box, o){
  const code = FRAG_DRAFT[o.id] !== undefined ? FRAG_DRAFT[o.id] : (o.frag && o.frag.code) || '';
  box.innerHTML = `<div class="qf-h"><span title="${esc(o.tip || o.title)}">${esc(o.title)}${o.frag ? ' · ' + esc(o.frag.function) : ''}</span>` +
    `<button data-fa="compile" title="Save the script and compile it (F7)">${icon('play')} Compile</button></div>` +
    `<textarea class="qf-ta" spellcheck="false" wrap="off" rows="${Math.min(10, Math.max(2, code.split('\n').length + 1))}" placeholder="${esc(o.placeholder || '')}">${esc(code)}</textarea><div class="sc-errs"></div>`;
  const ta = box.querySelector('textarea'), errs = box.querySelector('.sc-errs'), btn = box.querySelector('[data-fa=compile]');
  ta.oninput = () => { FRAG_DRAFT[o.id] = ta.value; };
  const run = () => pressing(btn, async () => {
    const got = await busy('Compiling ' + o.script, () => post(o.url, Object.assign({code: ta.value}, o.body)));
    if (got.error) return fail(got.error);
    if (!got.ok){
      errs.innerHTML = (got.errors || []).map(e => `<div class="sc-err">${icon('x')}<span class="mono">${e.line}:${e.col}</span> ${esc(e.text)}</div>`).join('') ||
        `<div class="sc-err">${icon('x')} ${esc((got.log || 'The compiler made nothing').trim().split('\n').slice(-2).join(' '))}</div>`;
      return toast('It didn\'t compile: the ' + o.what + ' is unchanged');
    }
    delete FRAG_DRAFT[o.id];
    showEdits(got.edits);
    toast(ta.value.trim() ? 'Compiled: it runs ' + o.when : 'The fragment is taken away', 'ok');
    o.done(got);
  });
  btn.onclick = e => { e.stopPropagation(); run(); };
  ta.onkeydown = e => {
    if (e.key === 'F7'){ e.preventDefault(); run(); }
    else if (e.key === 'Tab'){ e.preventDefault(); ta.setRangeText('\t', ta.selectionStart, ta.selectionEnd, 'end'); ta.oninput(); }
  };
}

const PK_FRAGS = [['begin', 'On Begin', 'when the package starts'], ['end', 'On End', 'when the package ends'],
                  ['change', 'On Change', 'when the actor changes from this package to another']];
// (into: the character sheet's Fragments tab; else a card in the Record panel, before the Scripts card)
async function packFragCard(key, into){
  const fr = await get('/api/package/fragments?key=' + encodeURIComponent(key)).catch(e => ({error: e.message}));
  if (!fr || fr.error){ if (into) into.innerHTML = `<div class="empty-note">${esc((fr && fr.error) || 'No fragments here')}</div>`; return; }
  let card = into ? into.querySelector('.pkf-card') : $('rec-body') && $('rec-body').querySelector('.pkf-card');
  if (!card){
    card = document.createElement('div');
    card.className = 'card ifr-card pkf-card';
    const body = into || $('rec-body');
    if (!body) return;
    const after = !into && (body.querySelector('.sca') || body.querySelector('details.card'));
    after ? body.insertBefore(card, after) : body.appendChild(card);
  }
  card.innerHTML = `<h5>${icon('file')}Fragments <em class="mono">${esc(fr.script)}</em></h5><div class="cb">` +
    (fr.missing ? `<div class="sc-note">${icon('info')} ${esc(fr.script)}'s source isn't here: unpack the game's sources (Scripts panel) to change it.</div>` : '') +
    PK_FRAGS.map(([w]) => `<div class="ifr" data-w="${w}"></div>`).join('') + `</div>`;
  for (const [w, title, when] of PK_FRAGS) fragBox(card.querySelector(`.ifr[data-w="${w}"]`), {
    id: key + ':' + w, title, tip: 'Papyrus run ' + when, frag: fr[w], script: fr.script, what: 'package', when,
    placeholder: '; akActor runs the package, e.g. akActor.EvaluatePackage()',
    url: '/api/package/fragment', body: {key, which: w},
    done: got => { if (into && typeof CS !== 'undefined' && CS.rec && CS.key === key) CS.rec.plain = got.plain; packFragCard(key, into); }});
}
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const b = $('rec-body') && $('rec-body').querySelector('.rc-head .badge');
    if (key && b && b.textContent === 'PACK') packFragCard(key);
  };
}
if (typeof SHEETS !== 'undefined' && SHEETS.PACK){
  SHEETS.PACK.push(['pkfrags', 'Fragments', 'file', null]);
  CS_DRAW.pkfrags = box => packFragCard(CS.key, box);
}

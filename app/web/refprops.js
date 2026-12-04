// ---------- the Reference card: a placed thing's properties, edited as the Creation Kit's Reference window does ----------
// Owner (faction with rank, or a person), lock (level, key, leveled), enable parent (opposite, pop in), linked references
// (keyword + reference), activate parents, location ref type, encounter zone, persistent, initially disabled, count,
// health, charge, level modifier, a light's radius and fade, map marker data, ignored by sandbox (server ref_props /
// ref_props_set, refprops.py). Each change is one Undo; with several things selected it goes to all of them. Records
// are picked with a search (records.js pickRecord); another reference by clicking it in the Render Window, as a door's
// link is (places.js). In place of cards.js's read-only Reference card, which isn't drawn while this file is loaded.
const RFP = {pick: null};
const RFP_ITEMS = ['WEAP', 'ARMO', 'AMMO', 'MISC', 'ALCH', 'INGR', 'BOOK', 'KEYM', 'SLGM', 'SCRL', 'LIGH'];

// the references a change goes to: every selected one when the shown thing is among several selected
function rfpKeys(key){
  const sel = W.sel.map(g => g.userData.thing.key);
  return sel.length > 1 && sel.includes(key) ? sel : [key];
}

// another reference, by clicking it in the Render Window (here or in another place); null when stopped
function rfpPickRef(what){
  if (RFP.pick) RFP.pick.done(null);
  return new Promise(done => {
    RFP.pick = {done, keep: W.sel.map(g => g.userData.thing.key)};
    $('placebar').innerHTML = `${icon('focus')}<span><b>${esc(what)}</b>: click the thing in the Render Window, here or in another place · Esc stops</span>`;
    $('placebar').classList.add('on');
  });
}
function rfpPickStop(){
  const p = RFP.pick; RFP.pick = null;
  $('placebar').classList.remove('on');
  if (p) p.done(null);
}
(() => {
  const _on = W.onSelect;
  W.onSelect = things => {
    if (RFP.pick){
      if (things.length !== 1) return;              // (an empty click while picking: keep picking)
      const p = RFP.pick; RFP.pick = null;
      $('placebar').classList.remove('on');
      p.done(things[0].key);
      return;
    }
    _on(things);
    // (several selected: the first one's card, whose Reference card changes all of them)
    if (things.length > 1 && things.every(t => t.key && !t.key.startsWith('+C'))) showRecord(things[0].key, things[0]);
  };
  addEventListener('keydown', e => { if (e.key === 'Escape' && RFP.pick){ e.stopPropagation(); rfpPickStop(); toast('Picking stopped'); } }, true);
})();

const rfpNum = v => v === null || v === undefined ? '' : +(+v).toPrecision(7);
const rfpLink = (k, names) => k ? `<a data-go="${esc(k)}" title="${esc(k)}">${esc(names[k] || k)}</a>` : '<em>none</em>';
const rfpBtn = (act, ico, title, extra) => `<button class="ib" data-act="${act}" ${extra || ''} title="${esc(title)}">${icon(ico)}</button>`;

function rfpHtml(d, n){
  const v = d.props, N = d.names, bt = d.base_type, L = d.lists;
  const row = (label, body, cls) => `<div class="rp-row${cls ? ' ' + cls : ''}"><span title="${esc(label)}">${esc(label)}</span>${body}</div>`;
  const chk = (act, on, label, title) => `<label title="${esc(title || label)}"><input type="checkbox" data-act="${act}" ${on ? 'checked' : ''}>${esc(label)}</label>`;
  const fid = (act, k, title, ref) => `<div class="rp-fid">${rfpLink(k, N)}` +
    rfpBtn(act, ref ? 'focus' : 'search', ref ? 'Pick: click it in the Render Window' : title) + (k ? rfpBtn(act + '-x', 'x', 'Clear') : '') + '</div>';
  let h = '';
  if ((n || 1) > 1) h += row('Editor IDs', `<div class="rfp-rep"><input data-k="find" placeholder="find" spellcheck="false" title="Text to find in each selected thing's editor ID"><input data-k="with" placeholder="replace with" spellcheck="false" title="What it becomes (empty: taken out)"><button data-act="edidrep" title="Replace it in the editor IDs of all ${n} selected (the Creation Kit's Batch Action › Replace Editor IDs): one Undo">Replace</button></div>`);
  if ((n || 1) === 1) h += row('Editor ID', `<input data-act="edid" value="${esc(v.edid || '')}" placeholder="none" spellcheck="false" title="The name scripts' properties, the console (prid) and other tools find this placed thing by: letters, digits and _ (the Creation Kit's Reference window). Empty = none">`);
  h += row('Flags', `<div class="rp-flags">` + chk('persistent', v.persistent, 'Persistent', 'Always loaded: scripts and quests can find it anywhere') +
    chk('disabled', v.disabled, 'Initially disabled') +
    (['FURN', 'IDLM'].includes(bt) || v.sandbox ? chk('sandbox', v.sandbox, 'Ignored by sandbox', 'People sandboxing nearby won\'t use it') : '') +
    (bt === 'DOOR' || v.opendefault ? chk('opendefault', v.opendefault, 'Open by default', 'Starts open') : '') +
    // (the rest of the Creation Kit's Reference window flags: the ones for this kind of thing, as xEdit lists them)
    (d.flag_list || []).map(([b, l, t]) => `<label title="${esc(t || l)}"><input type="checkbox" data-act="rflag" data-bit="${b}" ${(v.rflags || 0) & (2 ** b) ? 'checked' : ''}>${esc(l)}</label>`).join('') +
    '</div>', 'flags');
  const own = v.owner || {};
  h += row('Owner', fid('owner', own.owner, 'Choose a faction or a person'));
  if (d.faction) h += row('Rank', `<input type="number" step="1" data-act="rank" value="${rfpNum(own.rank)}" placeholder="any" title="The faction rank needed to use it freely">`);
  if (['DOOR', 'CONT'].includes(bt) || v.lock){
    const lk = v.lock;
    h += row('Lock', `<select data-act="lock">${'<option value="">Not locked</option>' + L.lock.map(([x, l]) =>
      `<option value="${x}" ${lk && (lk.level === x || (x === 1 && lk.level === 0)) ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`);
    if (lk){
      h += row('Key', fid('lockkey', lk.key, 'Choose the key that opens it'));
      h += row('', `<div class="rp-flags">${chk('leveled', lk.leveled, 'Leveled', 'Its level follows the player\'s')}</div>`, 'flags');
    }
  }
  const par = v.parent;
  h += row('Enable parent', fid('parent', par && par.ref, '', true));
  if (par) h += row('', `<div class="rp-flags">${chk('opposite', par.opposite, 'Opposite', 'Enabled while its parent is disabled')}${chk('popin', par.popin, 'Pop in', 'Appears at once, without fading in')}</div>`, 'flags');
  h += row('Linked refs' + (v.linked.length ? ` (${v.linked.length})` : ''), `<div class="rfp-list">` + v.linked.map((x, j) =>
    `<div class="rfp-li"><a data-act="lkw" data-j="${j}" class="rfp-kw" title="Keyword: click to choose">${esc(x.keyword ? N[x.keyword] || x.keyword : 'no keyword')}</a>${rfpLink(x.ref, N)}` +
    rfpBtn('lrm', 'x', 'Take it out', `data-j="${j}"`) + '</div>').join('') +
    `<button data-act="ladd">${icon('plus')}Add</button></div>`, 'long');
  const ap = v.activate || {parent_only: false, refs: []};
  h += row('Activate parents' + (ap.refs.length ? ` (${ap.refs.length})` : ''), `<div class="rfp-list">` + ap.refs.map((x, j) =>
    `<div class="rfp-li">${rfpLink(x.ref, N)}<input type="number" step="any" min="0" data-act="adelay" data-j="${j}" value="${rfpNum(x.delay)}" title="Delay, seconds">` +
    rfpBtn('arm', 'x', 'Take it out', `data-j="${j}"`) + '</div>').join('') +
    (ap.refs.length ? `<div class="rp-flags">${chk('aonly', ap.parent_only, 'Parent activate only', 'Only its parents can activate it, not the player')}</div>` : '') +
    `<button data-act="aadd">${icon('plus')}Add</button></div>`, 'long');
  h += row('Location ref type', `<div class="rp-chips">` + v.loctypes.map((k, j) => `<span class="chip">${rfpLink(k, N)}${rfpBtn('trm', 'x', 'Take it out', `data-j="${j}"`)}</span>`).join('') +
    rfpBtn('tadd', 'plus', 'Add one: search for it') + '</div>', 'long');
  h += row('Encounter zone', fid('zone', v.zone, 'Choose an encounter zone'));
  // (the CK's Emittance (gives off a light's or region's light), Multibound and Attach Ref: shown when set, or for the
  // kinds that use them; each a link like the enable parent)
  if (['LIGH', 'STAT', 'MSTT'].includes(bt) || v.emittance) h += row('Emittance', fid('emit', v.emittance, 'Choose a light or region whose light it gives off'));
  if (v.multibound || ['STAT', 'MSTT', 'SCOL'].includes(bt)) h += row('Multibound', fid('multi', v.multibound, '', true));
  if (v.attach) h += row('Attach ref', fid('attach', v.attach, '', true));
  // (the CK's Patrol Data, on idle markers and furniture a patrol package walks to: how long to stay, what to do, what
  // to say there; old script data kept)
  if (['IDLM', 'FURN', 'STAT', 'MSTT'].includes(bt) || v.patrol){
    const pt = v.patrol;
    h += row('Patrol', `<div class="rp-flags">${chk('patrol', !!pt, 'Patrol point', 'A patrol package stops here: how long, with which idle, saying what')}</div>`, 'flags');
    if (pt){
      h += row('Idle time', `<input type="number" step="any" min="0" data-act="ptime" value="${rfpNum(pt.time)}" title="Seconds spent here">`);
      h += row('Idle', fid('pidle', pt.idle, 'Choose an idle animation'));
      h += row('Topics' + (pt.topics.length ? ` (${pt.topics.length})` : ''), `<div class="rfp-list">` + pt.topics.map((x, j) =>
        `<div class="rfp-li">${x.type === 1 ? '<em>' + esc(x.subtype || 'subtype') + '</em>' : rfpLink(x.topic, N)}` + rfpBtn('ptrm', 'x', 'Take it out', `data-j="${j}"`) + '</div>').join('') +
        `<button data-act="ptadd">${icon('plus')}Add</button></div>`, 'long');
    }
  }
  if (RFP_ITEMS.includes(bt) || v.count !== null) h += row('Count', `<input type="number" step="1" min="1" data-act="count" value="${rfpNum(v.count)}" placeholder="1">`);
  if (['WEAP', 'ARMO'].includes(bt) || v.health !== null) h += row('Health', `<input type="number" step="any" data-act="health" value="${rfpNum(v.health)}" placeholder="the base's" title="The CK's Health (XHLP)">`);
  if (bt === 'WEAP' || v.charge !== null) h += row('Charge', `<input type="number" step="any" data-act="charge" value="${rfpNum(v.charge)}" placeholder="full" title="An enchanted weapon's charge">`);
  if (d.type === 'ACHR' || v.levelmod !== null) h += row('Level', `<select data-act="levelmod"><option value="">Not set</option>` +
    L.levelmod.map((l, x) => `<option value="${x}" ${v.levelmod === x ? 'selected' : ''}>${esc(l)}</option>`).join('') + '</select>');
  if (bt === 'LIGH' || v.radius !== null || v.light){
    const lg = v.light || {};
    h += row('Radius', `<input type="number" step="any" data-act="radius" value="${rfpNum(v.radius)}" placeholder="the base's">`);
    h += row('Light', `<div class="rfp-four">` + [['fov', 'FOV'], ['fade', 'Fade'], ['cap', 'End cap'], ['bias', 'Shadow bias']].map(([k, l]) =>
      `<label title="${l} offset">${l}<input type="number" step="any" data-act="light" data-k="${k}" value="${v.light ? rfpNum(lg[k]) : ''}"></label>`).join('') +
      (v.light ? rfpBtn('light-x', 'x', 'Take these away') : '') + '</div>', 'long');
  }
  if (d.map_marker || v.marker){
    const m = v.marker;
    h += row('Map marker', `<div class="rp-flags">${chk('marker', !!m, 'On the map')}</div>`, 'flags');
    if (m){
      h += row('Name', `<input data-act="mname" value="${esc(m.name || '')}" placeholder="What the map calls it">`);
      h += row('Type', `<select data-act="mtype">${L.marker.map((l, x) => `<option value="${x}" ${m.type === x ? 'selected' : ''}>${esc(l)}</option>`).join('')}</select>`);
      h += row('', `<div class="rp-flags">${[[1, 'Visible'], [2, 'Can travel to'], [4, 'Show all hidden']].map(([b, l]) =>
        `<label><input type="checkbox" data-act="mflag" data-bit="${b}" ${m.flags & b ? 'checked' : ''}>${esc(l)}</label>`).join('')}</div>`, 'flags');
    }
  }
  return `<h5>${icon('hash')}Reference${n > 1 ? ` · ${n} selected` : ''}</h5><div class="cb"><div class="rp">${h}</div>` +
    (n > 1 ? `<p class="note">A change here goes to all ${n}.</p>` : '') + '</div>';
}

async function rfpDraw(el, key, fresh){
  let d;
  try { d = await get('/api/refprops?key=' + encodeURIComponent(key)); } catch (e) { return false; }
  if (!fresh && !el.isConnected) return false;
  el.innerHTML = rfpHtml(d, rfpKeys(key).length);
  rfpWire(el, key, d);
  return true;
}

function rfpWire(el, key, d){
  const v = d.props;
  const pickRec = (btn, types, title) => pickRecord(btn, types, title);
  for (const a of el.querySelectorAll('a[data-go]')) a.onclick = () => openForm(a.dataset.go);
  for (const c of el.querySelectorAll('[data-act]')){
    const act = c.dataset.act, j = +c.dataset.j;
    const on = c.tagName === 'INPUT' || c.tagName === 'SELECT' ? 'onchange' : 'onclick';
    c[on] = async () => {
      // (which things it goes to, taken before a pick in the Render Window changes the selection)
      const keys = rfpKeys(key), keep = W.sel.map(g => g.userData.thing.key);
      const set = async (name, value, again) => {
        let r;
        try { r = await send('/api/refprops', {keys, set: {[name]: value}}); } catch (e) { if (el.isConnected) rfpDraw(el, key); return; }   // (refused: the card shows what's really set)
        if (r && r.skipped) toast(r.skipped + (name === 'edid_replace' ? ' of the selected don’t have that in their editor ID' : ' of the selected aren’t the kind that has that flag') + ': left as they were');
        if (again && again.some(k => W.byKey.has(k))) select(again); else if (el.isConnected) rfpDraw(el, key);
      };
      // (a reference picked in the Render Window: the selection goes back to what it was, which shows the card again)
      const viaRef = async (what, fn) => { const r = await rfpPickRef(what); if (!r){ select(keep); return; } await fn(r, keep); };
      const num = (x, int) => c.value === '' ? null : (int ? parseInt(c.value, 10) : parseFloat(c.value));
      switch (act){
        case 'persistent': case 'disabled': case 'sandbox': case 'opendefault': return set(act, c.checked);
        case 'rflag': return set('rflag', {bit: +c.dataset.bit, on: c.checked});
        case 'owner': { const k = await pickRec(c, ['FACT', 'NPC_'], 'Owner'); if (k) set('owner', {owner: k, rank: null}); return; }
        case 'owner-x': return set('owner', null);
        case 'rank': return set('owner', {owner: v.owner.owner, rank: num(c, true)});
        case 'lock': return set('lock', c.value === '' ? null : Object.assign({key: null, leveled: false}, v.lock || {}, {level: +c.value}));
        case 'lockkey': { const k = await pickRec(c, ['KEYM'], 'Key'); if (k) set('lock', Object.assign({}, v.lock, {key: k})); return; }
        case 'lockkey-x': return set('lock', Object.assign({}, v.lock, {key: null}));
        case 'leveled': return set('lock', Object.assign({}, v.lock, {leveled: c.checked}));
        case 'parent': return viaRef('Enable parent', (r, k) => set('parent', Object.assign({opposite: false, popin: false}, v.parent || {}, {ref: r}), k));
        case 'parent-x': return set('parent', null);
        case 'opposite': case 'popin': return set('parent', Object.assign({}, v.parent, {[act]: c.checked}));
        case 'ladd': return viaRef('Linked reference', (r, k) => set('linked', v.linked.concat([{keyword: null, ref: r}]), k));
        case 'lrm': return set('linked', v.linked.filter((_x, n) => n !== j));
        case 'lkw': { const k = await pickRec(c, ['KYWD'], 'Keyword of the link'); if (k !== null) set('linked', v.linked.map((x, n) => n === j ? Object.assign({}, x, {keyword: k}) : x)); return; }
        case 'aadd': return viaRef('Activate parent', (r, k) => set('activate', {parent_only: !!(v.activate && v.activate.parent_only), refs: (v.activate ? v.activate.refs : []).concat([{ref: r, delay: 0}])}, k));
        case 'arm': return set('activate', Object.assign({}, v.activate, {refs: v.activate.refs.filter((_x, n) => n !== j)}));
        case 'adelay': return set('activate', Object.assign({}, v.activate, {refs: v.activate.refs.map((x, n) => n === j ? {ref: x.ref, delay: num(c) || 0} : x)}));
        case 'aonly': return set('activate', Object.assign({}, v.activate, {parent_only: c.checked}));
        case 'tadd': { const k = await pickRec(c, ['LCRT'], 'Location ref type'); if (k) set('loctypes', v.loctypes.concat([k])); return; }
        case 'trm': return set('loctypes', v.loctypes.filter((_x, n) => n !== j));
        case 'zone': { const k = await pickRec(c, ['ECZN'], 'Encounter zone'); if (k) set('zone', k); return; }
        case 'zone-x': return set('zone', null);
        case 'emit': { const k = await pickRec(c, ['LIGH', 'REGN'], 'Emittance'); if (k) set('emittance', k); return; }
        case 'emit-x': return set('emittance', null);
        case 'multi': return viaRef('Multibound', (r, k) => set('multibound', r, k));
        case 'multi-x': return set('multibound', null);
        case 'attach': return viaRef('Attach reference', (r, k) => set('attach', r, k));
        case 'attach-x': return set('attach', null);
        case 'patrol': return set('patrol', c.checked ? {time: 0, idle: null, topics: []} : null);
        case 'ptime': return set('patrol', Object.assign({}, v.patrol, {time: num(c) || 0}));
        case 'pidle': { const k = await pickRec(c, ['IDLE'], 'Idle at the patrol point'); if (k) set('patrol', Object.assign({}, v.patrol, {idle: k})); return; }
        case 'pidle-x': return set('patrol', Object.assign({}, v.patrol, {idle: null}));
        case 'ptadd': { const k = await pickRec(c, ['DIAL'], 'Topic said at the patrol point'); if (k) set('patrol', Object.assign({}, v.patrol, {topics: v.patrol.topics.concat([{type: 0, topic: k}])})); return; }
        case 'ptrm': return set('patrol', Object.assign({}, v.patrol, {topics: v.patrol.topics.filter((_x, n) => n !== j)}));
        case 'edid': return set('edid', c.value.trim());
        case 'edidrep': {
          const box = c.closest('.rfp-rep'), find = box.querySelector('[data-k=find]').value, to = box.querySelector('[data-k=with]').value;
          if (!find) return toast('Type the part of the editor IDs to find');
          return set('edid_replace', {find, with: to});
        }
        case 'count': return set('count', num(c, true));
        case 'health': case 'charge': case 'radius': return set(act, num(c));
        case 'levelmod': return set('levelmod', c.value === '' ? null : +c.value);
        case 'light': return set('light', Object.assign({fov: 0, fade: 0, cap: 0, bias: 0}, v.light || {}, {[c.dataset.k]: num(c) || 0}));
        case 'light-x': return set('light', null);
        case 'marker': return set('marker', c.checked ? {name: '', flags: 1, type: 0} : null);
        case 'mname': return set('marker', Object.assign({}, v.marker, {name: c.value}));
        case 'mtype': return set('marker', Object.assign({}, v.marker, {type: +c.value}));
        case 'mflag': return set('marker', Object.assign({}, v.marker, {flags: c.checked ? v.marker.flags | +c.dataset.bit : v.marker.flags & ~+c.dataset.bit}));
      }
    };
    if (c.tagName === 'INPUT' && c.type !== 'checkbox') c.onkeydown = e => { if (e.key === 'Enter') c.blur(); if (e.key === 'Escape'){ c.value = c.defaultValue; c.blur(); } };
  }
}

// the card goes where cards.js put its read-only Reference card (or above the scripts / raw fields)
(() => {
  const _show = showRecord;
  showRecord = async (key, thing) => {
    await _show(key, thing);
    const k = thing && thing.key ? thing.key : key;
    if (!k || k.startsWith('+R') || k.startsWith('+C')) return;
    if (!thing && !(W.byKey && W.byKey.has(k)) && !/^(REFR|ACHR)$/.test(($('rec-body').querySelector('.badge') || {}).textContent || '')) return;
    const body = $('rec-body'), seq = RFP.seq = (RFP.seq || 0) + 1;
    const el = document.createElement('div');
    el.className = 'card rfp';
    if (!(await rfpDraw(el, k, true)) || !body.isConnected || seq !== RFP.seq) return;
    if (body.querySelector('.card.rfp')) body.querySelector('.card.rfp').remove();
    const old = [...body.querySelectorAll('.card')].find(x => !x.classList.contains('rfp') && x.querySelector('h5') && x.querySelector('h5').textContent === 'Reference');
    if (old){ old.replaceWith(el); return; }
    // (after its place and where it leads, before the scripts)
    const at = [...body.querySelectorAll('.card')].filter(x => x.querySelector('h5') && /^(Position|Leads to)/.test(x.querySelector('h5').textContent)).pop();
    if (at) at.after(el); else body.prepend(el);
  };
})();

// Reference Batch Action (the Creation Kit's - key): every selected thing's properties changed at once. Skyforge's
// Reference card already sends each change to the whole selection; - brings it forward for the selection, as the CK's
// key brings up its batch window (CK parity, 3 Dec 2026)
function rfpBatch(){
  const sel = (W.sel || []).map(g => g.userData.thing).filter(t => t && t.key && !t.key.startsWith('+C'));
  if (!sel.length) return toast('Select the things to change first (Ctrl+click or drag a box)');
  if (typeof openPanel === 'function') openPanel('record');
  showRecord(sel[0].key, sel[0]);
  setTimeout(() => {
    const card = document.querySelector('#rec-body .rp');
    if (card){ card.scrollIntoView({block: 'start'}); card.classList.add('rfp-flash'); setTimeout(() => card.classList.remove('rfp-flash'), 900); }
  }, 400);
  if (sel.length > 1) toast('Batch: what you change on this Reference card goes to all ' + sel.length + ' selected', 'ok', 5000);
}
addEventListener('keydown', e => {
  if (e.key !== '-' || e.ctrlKey || e.altKey || e.metaKey || typing(e) || (typeof GRB !== 'undefined' && GRB.on)) return;
  if (!(W.sel && W.sel.length)) return;
  e.preventDefault(); rfpBatch();
});
{
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (W.sel && W.sel.length > 1) E.push({label: 'Batch: change all ' + W.sel.length + ' selected…', icon: 'hash', group: 'Edit', key: '-', run: rfpBatch});
    return E;
  };
  const css = document.createElement('style');
  css.textContent = '.rp.rfp-flash{outline:2px solid var(--gold);outline-offset:4px;transition:outline-color .8s}' +
    '.rfp-rep{display:flex;gap:4px;min-width:0}.rfp-rep input{flex:1;min-width:0}';
  document.head.appendChild(css);
}

// Move to another cell (the CK's Edit › Move to cell): the selection keeps how its things stand to each other and lands
// in the middle of the chosen interior, keeping their form IDs; the cell opens with them selected (one Undo)
async function moveToCell(){
  const keys = (W.sel || []).map(g => g.userData.thing.key).filter(k => k && !k.startsWith('+C'));
  if (!keys.length) return toast('Select the things to move first');
  const all = (S.cells && S.cells.length ? S.cells : await get('/api/cells')).filter(c => c.id !== S.openCell);
  const box = document.createElement('div');
  box.innerHTML = `<input class="dlg-in" placeholder="Type an interior's name or editor ID" style="width:100%"><div class="list" style="max-height:320px;margin-top:8px"></div>`;
  const inp = box.querySelector('input'), list = box.querySelector('.list');
  let hits = [], at = 0;
  const draw = () => {
    const q = inp.value.toLowerCase();
    hits = all.filter(c => !q || (c.edid + ' ' + c.name).toLowerCase().includes(q)).slice(0, 60); at = 0;
    list.innerHTML = '<table>' + hits.map((c, i) => `<tr class="row${i ? '' : ' on'}" data-i="${i}"><td>${esc(c.name || c.edid || '(wilderness)')}</td><td class="mono">${esc(c.edid)}</td></tr>`).join('') + '</table>';
    for (const tr of list.querySelectorAll('tr.row')) tr.onclick = () => { at = +tr.dataset.i; list.querySelectorAll('tr.row').forEach(x => x.classList.toggle('on', x === tr)); };
    for (const tr of list.querySelectorAll('tr.row')) tr.ondblclick = () => document.querySelector('.dlg-back .primary').click();
  };
  inp.oninput = draw;
  const to = await dialog({title: 'Move ' + (keys.length > 1 ? keys.length + ' things' : 'it') + ' to another cell', body: box, width: 520,
    buttons: [['Cancel', null], ['Move', () => hits[at] && hits[at].id, true]], onOpen: draw});
  if (!to) return;
  const got = await post('/api/move/cell', {keys, cell: to});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  await openCellView(to);
  setTimeout(() => { const k = got.keys.filter(x => W.byKey.has(x)); if (k.length){ select(k); focusSel(); } }, 600);
  toast('Moved: they keep their form IDs, so scripts and links still find them', 'ok');
}
{
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  edit.push({label: 'Move to another cell…', run: moveToCell, off: () => !(W.sel && W.sel.length)});
  const _entries = viewEntries;
  viewEntries = function(key, point){
    const E = _entries(key, point);
    if (W.sel && W.sel.length) E.push({label: 'Move to another cell…', icon: 'door', group: 'Edit', run: moveToCell});
    return E;
  };
}

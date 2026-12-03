// Changes over time (changeserve.py; a tester and the owner, 3 Dec 2026: a place that changes in stages, as mods
// rebuild a ruin over the days): stage 0 is the place as the plugin leaves it; each later stage comes on its cue (a
// quest reaches a stage, or days after the stage before) and, unless told otherwise, only while the player is away.
// Each thing is there from one stage until another. See stage N shows the place as it will be then. One Undo a change.
const TC = {list: [], ch: null, cues: {}, view: null, names: {}};

function tcOpen(){
  let box = $('tcwin');
  if (!box){
    $('gb').insertAdjacentHTML('afterend', '<div id="tcwin"></div>');
    box = $('tcwin');
    const css = document.createElement('style');
    css.textContent = `#tcwin{position:absolute;right:12px;top:44px;width:min(560px, calc(100% - 24px));height:min(600px, calc(100% - 60px));display:none;flex-direction:column;gap:7px;z-index:8;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;box-shadow:var(--shadow);font-size:12.5px;min-width:min(440px, calc(100% - 24px));min-height:300px}
    #tcwin.on{display:flex}
    #tcwin.cardwin{overflow:hidden;max-width:calc(100% - 16px)}
    #tcwin .gb-h{display:flex;align-items:center;gap:7px;flex:none}
    #tcwin .gb-h b{flex:1}
    .tc-body{flex:1;min-height:0;overflow:auto;display:flex;flex-direction:column;gap:8px;padding-right:2px}
    .tc-top{display:flex;gap:6px;align-items:center}
    .tc-top select{flex:1;min-width:0}
    .tc-sec{font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--gold);margin-top:4px}
    .tc-st{display:grid;grid-template-columns:26px 1fr auto;gap:4px 6px;align-items:center;padding:6px;border:1px solid var(--line);border-radius:6px}
    .tc-n{border:1px solid var(--line);border-radius:10px;text-align:center;font-size:11.5px;padding:1px 0}
    .tc-cue{grid-column:2 / 4;display:flex;flex-wrap:wrap;gap:6px;align-items:center}
    .tc-cue input[type=number]{width:64px}
    .tc-cue .tc-q{max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .tc-qline{flex:1 0 100%;display:flex;flex-wrap:wrap;align-items:center;gap:6px}
    .tc-q.tc-need{border-color:var(--gold);color:var(--gold)}
    .tc-away{display:flex;align-items:center;gap:4px;color:var(--muted);white-space:nowrap}
    .tc-things table{width:100%;border-collapse:collapse;table-layout:fixed}
    .tc-things td{padding:2px 4px;border-bottom:1px solid var(--line);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .tc-things td select{width:100%}
    .tc-things tr.row{cursor:pointer}
    .tc-things tr.row:hover td{background:var(--hover)}
    .tc-see{display:flex;align-items:center;gap:8px}
    .tc-see input{flex:1}
    .tc-prob{color:#e0a060;font-size:12px}
    .tc-prob.ok{color:var(--muted)}`;
    document.head.appendChild(css);
  }
  if (!CARDWIN.tcwin) cardWindow(box, 'tcwin', 'Changes over time', 'clock', tcClose);
  box.classList.add('on');
  tcLoad();
}
function tcClose(){
  tcSee(null);
  const box = $('tcwin');
  if (box) box.classList.remove('on');
}
async function tcLoad(pick){
  const d = await get('/api/changes/time').catch(e => ({error: String(e)}));
  if (d.error || !Array.isArray(d.changes)){
    // (said in the window, not "No changes yet": after a Save, Skyforge may still be reading the game)
    const box = $('tcwin');
    if (box && box.classList.contains('on')){
      box.innerHTML = `<div class="gb-h">${icon('clock')}<b>Changes over time</b><button class="ib" data-tc="close" title="Close">${icon('x')}</button></div>` +
        `<div class="tc-body"><div class="empty-note">Couldn’t read the plugin’s changes yet${d.error ? ': ' + esc(d.error) : ''}.</div><div><button data-tc="retry">Try again</button></div></div>`;
      box.querySelector('[data-tc=close]').onclick = tcClose;
      box.querySelector('[data-tc=retry]').onclick = () => tcLoad(pick);
    }
    return;
  }
  TC.list = d.changes || []; TC.cues = d.cues || {};
  const want = pick || (TC.ch && TC.list.some(c => c.key === TC.ch.key) ? TC.ch.key : (TC.list[0] || {}).key);
  if (want){
    const c = await get('/api/changes/time/one?key=' + encodeURIComponent(want)).catch(e => ({error: String(e)}));
    TC.ch = c.error ? null : c;
  } else TC.ch = null;
  tcDraw();
}
async function tcNew(){
  const name = await askText('Changes over time', 'What changes (a name: The watchtower rebuilt)', '');
  if (!name) return;
  const got = await post('/api/changes/time/new', {name});
  if (got.error) return fail(got.error);
  showEdits(got.edits);
  tcLoad(got.key);
  toast('A new change: add its stages, then select the things of each stage and Add the selected', 'ok', 6000);
}
async function tcSend(label){
  const c = TC.ch;
  const got = await post('/api/changes/time', {key: c.key, name: c.name, stages: c.stages, label,
    things: c.things.map(t => ({key: t.key, from: t.from, until: t.until}))});
  if (got.error){ fail(got.error); return tcLoad(c.key); }
  showEdits(got.edits);
  TC.ch = got;
  await refresh();
  tcDraw();
}

function tcDraw(){
  const box = $('tcwin'); if (!box) return;
  const c = TC.ch, n = c ? c.stages.length : 0;
  const opt = (v, cur, label) => `<option value="${v}"${String(v) === String(cur) ? ' selected' : ''}>${esc(label)}</option>`;
  const stageName = i => i === 0 ? '0 · as the plugin leaves it' : i + (c.stages[i - 1].name ? ' · ' + c.stages[i - 1].name : '');
  let body = `<div class="tc-top"><select data-tc="pick" title="The plugin's changes over time">${TC.list.length ? TC.list.map(x => opt(x.key, c && c.key, x.name)).join('') : '<option>No changes yet</option>'}</select>` +
    `<button data-tc="new" title="A new change over time: a place that changes in stages">${icon('plus')} New</button>` +
    (c ? `<button class="ib" data-tc="drop" title="Remove this change: its things stay where they are, there all along (one Undo)">${icon('trash')}</button>` : '') + '</div>';
  if (!c){
    body += `<div class="empty-note">A place that changes in stages, as the game does it: a ruin rebuilt over the days, a camp that grows once a quest is done. New starts one.</div>`;
  } else {
    body += `<label class="gb-row"><span>Name</span><input data-tc="name" value="${esc(c.name)}" spellcheck="false"></label>`;
    body += `<div class="tc-sec" title="The stages of this change (not a quest's): stage 0 is how the place looks in your plugin">This change's stages</div><div class="tc-st"><span class="tc-n">0</span><span>Stage 0: as the plugin leaves it</span><span></span></div>`;
    c.stages.forEach((st, i) => {
      const cue = st.cue || 'days';
      const q = Array.isArray(st.quest) ? st.quest : st.quest ? [st.quest, TC.names[st.quest] || st.quest] : null;
      body += `<div class="tc-st" data-i="${i}"><span class="tc-n">${i + 1}</span>` +
        `<input data-f="name" value="${esc(st.name || '')}" placeholder="Stage ${i + 1}: what it is (walls up)" spellcheck="false">` +
        `<button class="ib" data-a="drop" title="Take this stage away (things set to it move to the one before)">${icon('x')}</button>` +
        `<div class="tc-cue"><select data-f="cue" title="What brings this stage">${Object.entries(TC.cues).map(([k, l]) => opt(k, cue, l)).join('')}</select>` +
        (cue === 'near' || cue === 'use'
          ? `<div class="tc-qline"><span>${cue === 'near' ? 'Comes near' : 'Uses'}</span><button class="tc-q${st.thing ? '' : ' tc-need'}" data-a="thing" title="Take the thing selected in the Render Window">${icon('focus')} ${esc(st.thing ? st.thing[1] : 'Selected')}</button>` +
            (cue === 'near' ? `<span>within</span><input type="number" data-f="radius" min="50" step="50" value="${+st.radius || 300}" title="Game units: 70 is about a metre (a door is about 128 across)"><span>units</span>` : '') + '</div>'
          : cue === 'quest'
          ? `<div class="tc-qline"><span>When quest</span><button class="tc-q${q ? '' : ' tc-need'}" data-a="quest" title="${esc(q ? q[1] : 'Choose the quest (any of the game’s, or your own)')}">${icon('search')} ${esc(q ? q[1] : 'Which quest?')}</button>` +
            `<span>reaches its stage</span><input type="number" data-f="stage" min="0" step="1" value="${+st.stage || 0}" title="The quest's own stage number, as its Stages tab lists them"></div>`
          : `<input type="number" data-f="days" min="0.1" step="0.5" value="${+st.days || 1}" title="Game days after the stage before"><span>days</span>`) +
        (cue === 'near' || cue === 'use' ? '' : `<label class="tc-away" title="On: it waits until the player is away from the place, so nothing changes before their eyes"><input type="checkbox" data-f="away"${st.away === false ? '' : ' checked'}> Only while away</label>`) + '</div></div>';
    });
    body += `<div><button data-tc="stage">${icon('plus')} Stage</button></div>`;
    body += `<div class="tc-sec">Things</div><div class="tc-things">` +
      (c.things.length ? `<table><colgroup><col><col style="width:28%"><col style="width:28%"><col style="width:26px"></colgroup>` +
        `<tr><th>Thing</th><th>Here from</th><th>Until</th><th></th></tr>` +
        c.things.map((t, j) => `<tr class="row" data-j="${j}"><td title="${esc(t.key)}">${esc(t.name)}</td>` +
          `<td><select data-t="from">${Array.from({length: n + 1}, (_x, i) => opt(i, t.from, stageName(i))).join('')}</select></td>` +
          `<td><select data-t="until">${opt(-1, t.until, 'for good')}${Array.from({length: n}, (_x, i) => opt(i + 1, t.until, stageName(i + 1))).join('')}</select></td>` +
          `<td><button class="ib" data-t="out" title="Out of the change (it stays where it is, there all along)">${icon('x')}</button></td></tr>`).join('') + '</table>'
        : '<div class="empty-note">Select things in the Render Window, then Add the selected</div>') +
      `<div class="tc-top" style="margin-top:6px"><button data-tc="add" title="The things selected in the Render Window: here from the last stage, for good">${icon('plus')} Add the selected</button>` +
      `<button data-tc="sel" title="Select the change's things in the Render Window">Select them</button></div></div>`;
    body += `<div class="tc-sec">See it</div><div class="tc-see"><span>Stage</span><input type="range" min="0" max="${n}" step="1" value="${TC.view === null ? 0 : TC.view}" data-tc="see">` +
      `<b>${TC.view === null ? '—' : TC.view}</b><button data-tc="seeoff" title="Show everything again">All</button></div>`;
    body += (c.problems || []).length ? c.problems.map(p => `<div class="tc-prob">${esc(p)}</div>`).join('')
      : '<div class="tc-prob ok">Ready: Save, then Play to see it in the game (stages come on their cues).</div>';
  }
  box.innerHTML = `<div class="gb-h">${icon('clock')}<b>Changes over time</b><button class="ib" data-win="dock" title="Dock it as a panel">${icon('layers')}</button>` +
    `<button class="ib" data-tc="close" title="Close">${icon('x')}</button></div><div class="tc-body">${body}</div>`;
  tcWire(box);
}

function tcWire(box){
  const c = TC.ch;
  const on = (sel, ev, fn) => { const el = box.querySelector(sel); if (el) el[ev] = fn; };
  on('[data-tc=close]', 'onclick', tcClose);
  on('[data-tc=new]', 'onclick', tcNew);
  on('[data-tc=drop]', 'onclick', async () => {
    const c0 = TC.ch; if (!c0) return;
    const ok = await ask('Remove ' + c0.name + '?', 'Its things stay where they are, there all along, and its markers go. Undo brings it back.', 'Remove');
    if (!ok) return;
    tcSee(null);
    const got = await post('/api/changes/time/drop', {key: c0.key});
    if (got.error) return fail(got.error);
    showEdits(got.edits);
    TC.ch = null;
    await refresh();
    tcLoad();
    toast('Removed ' + c0.name, 'ok');
  });
  on('[data-tc=pick]', 'onchange', e => { tcSee(null); tcLoad(e.target.value); });
  if (!c) return;
  on('[data-tc=name]', 'onchange', e => { c.name = e.target.value.trim(); tcSend('Change over time: name'); });
  on('[data-tc=stage]', 'onclick', () => { c.stages.push({name: '', cue: 'near', radius: 300, away: true}); tcSend('Change over time: a stage'); });
  for (const row of box.querySelectorAll('.tc-st[data-i]')){
    const i = +row.dataset.i, st = c.stages[i];
    for (const el of row.querySelectorAll('[data-f]')) el.onchange = () => {
      const f = el.dataset.f;
      st[f] = el.type === 'checkbox' ? el.checked : el.type === 'number' ? Math.max(0, +el.value || 0) : el.value;
      tcSend('Change over time: stage ' + (i + 1));
    };
    row.querySelector('[data-a=drop]').onclick = () => {
      c.stages.splice(i, 1);
      const k = i + 1;           // (things set to the stage taken away move to the one before; later ones move up)
      for (const t of c.things){
        if (t.from >= k) t.from = Math.max(0, t.from - 1);
        if (t.until >= k) t.until = t.until - 1 <= t.from ? (t.until - 1 > 0 ? t.until : -1) : t.until - 1;
      }
      tcSend('Change over time: stage taken away');
    };
    const tb = row.querySelector('[data-a=thing]');
    if (tb) tb.onclick = () => {
      const t = W.sel && W.sel.length === 1 ? W.sel[0].userData.thing : null;
      if (!t) return toast('Select one thing in the Render Window first, then press this');
      st.thing = [t.key, t.name || t.base || t.key];
      tcSend('Change over time: stage ' + (i + 1) + ' thing');
    };
    const qb = row.querySelector('[data-a=quest]');
    if (qb) qb.onclick = async () => {
      const k = await pickRecord(qb, ['QUST'], 'The quest');
      if (!k) return;
      // (not the change's own quest: it's what runs the change, and waiting for it to reach a stage waits forever;
      // the owner picked it, 3 Dec 2026, as the picker offered it first)
      if (k === c.key || (TC.list || []).some(x => x.key === k)) return toast('That’s a change’s own quest (it runs the change): pick a story quest, or use Days after the stage before', 'err', 6000);
      const rec = await get('/api/record?key=' + encodeURIComponent(k)).catch(() => null);
      const name = rec && !rec.error ? (rec.name ? rec.name + ' (' + rec.edid + ')' : rec.edid) : null;
      st.quest = [k, name || k];
      tcSend('Change over time: stage ' + (i + 1) + ' quest');
    };
  }
  for (const tr of box.querySelectorAll('.tc-things tr.row')){
    const t = c.things[+tr.dataset.j];
    for (const el of tr.querySelectorAll('select[data-t]')){
      el.onclick = e => e.stopPropagation();
      el.onchange = () => { t[el.dataset.t] = +el.value; tcSend('Change over time: ' + t.name); };
    }
    tr.querySelector('[data-t=out]').onclick = e => {
      e.stopPropagation();
      c.things.splice(+tr.dataset.j, 1);
      tcSend('Change over time: ' + t.name + ' out');
    };
    tr.onclick = () => { if (W.byKey.has(t.key)){ selectOnly([t.key]); focusSel(); } else toast('It isn’t in the place open now'); };
  }
  on('[data-tc=add]', 'onclick', () => {
    const keys = (W.sel || []).map(g => g.userData.thing.key).filter(k => !c.things.some(t => t.key === k));
    if (!keys.length) return toast(W.sel && W.sel.length ? 'They’re in the change already' : 'Select things in the Render Window first');
    const last = c.stages.length;
    for (const k of keys) c.things.push({key: k, name: (W.byKey.get(k).userData.thing.base || k), from: last, until: -1});
    tcSend('Change over time: ' + keys.length + ' added');
  });
  on('[data-tc=sel]', 'onclick', () => {
    const keys = c.things.map(t => t.key).filter(k => W.byKey.has(k));
    if (!keys.length) return toast('None of them is in the place open now');
    select(keys);
  });
  on('[data-tc=see]', 'oninput', e => { tcSee(+e.target.value); e.target.nextElementSibling.textContent = TC.view; });
  on('[data-tc=seeoff]', 'onclick', () => { tcSee(null); tcDraw(); });
}

// See stage N: the change's things shown as they'll be at that stage (the Render Window only; nothing changes)
function tcSee(n){
  const c = TC.ch;
  if (TC.seen){ for (const [k, v] of TC.seen){ const g = W.byKey.get(k); if (g) g.visible = v; } }
  TC.seen = null; TC.view = n;
  if (n === null || !c) return;
  TC.seen = new Map();
  for (const t of c.things){
    const g = W.byKey.get(t.key); if (!g) continue;
    TC.seen.set(t.key, g.visible);
    g.visible = t.from <= n && (t.until < 0 || n < t.until);
  }
}

{
  ICONS.clock = ICONS.clock || 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M12 7v5l3 2';
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Changes over time…', run: tcOpen});
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    E.push({label: 'Changes over time…', icon: 'clock', group: 'Tools', run: tcOpen});
    return E;
  };
  // (after a load or a Save the plugin's changes have new keys: read them again if the window is open)
  const _after = afterLoad;
  afterLoad = async (...a) => { const r = await _after(...a); if ($('tcwin') && $('tcwin').classList.contains('on')){ TC.ch = null; tcLoad(); } return r; };
  for (const n of ['save', 'saveAs']){
    const f = window[n]; if (typeof f !== 'function') continue;
    window[n] = async function(){ const r = await f.apply(this, arguments); if ($('tcwin') && $('tcwin').classList.contains('on')){ TC.ch = null; tcLoad(); } return r; };
  }
  // (a redraw of the place puts back what See it hid: see it again once it's drawn)
  const _refresh = refresh;
  refresh = async function(){ const v = TC.view; tcSee(null); const r = await _refresh.apply(this, arguments); if (v !== null) tcSee(v); return r; };
}

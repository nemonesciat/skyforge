// ---------- Blocks (blockserve.py / blocks.py; docs/blocks-api.md): a thing's scripts as nested cards ----------
// Designed with the owner 7 Dec 2026 (docs/visual-scripts.md): a When card holds the blocks that happen; an If holds
// what happens when its checks pass, its Else what happens when they don't; a Message box holds one Choice card a
// button. Every change sends the whole stack (one Undo); only the newest reply is shown. Skyforge picks the way it
// reaches the game (a link, the game's own script, or Skyforge's blocks) and says which in the header.
// Ways in: the Scripts card's Blocks button, right-click a placed thing › Blocks, Gameplay › Blocks (every thing in
// the plugin with blocks). Cards: click selects, ▾ folds, drag by the head (or from the palette) to move or add,
// Del, Ctrl+C / Ctrl+V, Ctrl+↑ / Ctrl+↓.
const BK = {key: null, host: null, label: '', why: '', stack: null, engine: 'skyforge', layer: null, game: '', problems: [],
  code: '', compiler: false, labels: {}, sel: null, fold: new Set(), view: 'stack', seq: 0, sending: null, clip: null,
  cat: null, q: '', loading: false, list: null};
const BK_DEMO = /[?&]blocksdemo\b/.test(location.search);

ICONS.blocks = ICONS.blocks || 'M4 4h7v5H4z M4 11h16v4H4z M8 17h12v4H8z M13 4h7v5h-7z';

const bkBox = document.createElement('div');
bkBox.className = 'bk';
bkBox.tabIndex = -1;
panel('blocks', 'Blocks', 'blocks', bkBox);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('blocks')) && !DOCK.layout.float.blocks &&
    !DOCK.layout.closed.includes('blocks')) DOCK.layout.closed.push('blocks');

// ---------- the server (or the page's own stand-in with ?blocksdemo, to try the panel without the routes) ----------
async function bkGet(path){ return BK_DEMO ? bkDemo('GET', path) : get(path); }
async function bkPost(path, body){ return BK_DEMO ? bkDemo('POST', path, body) : post(path, body); }

async function bkCatalogue(){
  if (!BK.cat) BK.cat = await bkGet('/api/blocks/catalogue');
  const c = BK.cat;
  c.ev = Object.fromEntries(c.events.map(x => [x.name, x]));
  c.chk = Object.fromEntries(c.checks.map(x => [x.name, x]));
  c.op = Object.fromEntries(c.ops.map(x => [x.name, x]));
  if (!c.op.gold) c.op.gold = {name: 'gold', label: 'gold', fields: [['n', 'int'], ['who', 'thing']]};
  return c;
}

// ---------- opening ----------
function bkPlace(){
  const r = document.getElementById('render').getBoundingClientRect();
  // (over the Render Window, inside it: the docks either side stay in sight)
  const want = {x: r.left + 24, y: r.top + 24, w: Math.max(420, Math.min(820, r.width - 48)), h: Math.max(360, Math.min(720, r.height - 48))};
  openPanel('blocks', want);
  // (a floating size remembered from a small window, or dragged down to a strip, leaves no room for cards: it opens at
  // its own size again, over the Render Window)
  const f = DOCK.layout.float.blocks;
  if (f && (f.w < 420 || f.h < 300)){
    Object.assign(f, want);
    dockPlace();
  }
}

async function blocksOpen(key){
  if (!key) return toast('Select one placed thing first');
  bkPlace();
  BK.view = 'stack'; BK.key = key; BK.sel = null; BK.loading = true; BK.fold = new Set();
  bkBox.innerHTML = `<div class="bk-empty">Reading its blocks…</div>`;
  let got;
  try { await bkCatalogue(); got = await bkGet('/api/blocks?key=' + encodeURIComponent(key)); }
  catch (e) { BK.loading = false; bkBox.innerHTML = `<div class="bk-empty">${esc(e.message || e)}</div>`; return; }
  BK.loading = false;
  if (BK.key !== key) return;
  bkTake(got, true);
  bkDraw();
  bkBox.focus({preventScroll: true});
}

function bkTake(got, all){
  if (all){
    BK.host = got.host; BK.label = got.label || got.key; BK.why = got.why || '';
    BK.stack = got.stack ? JSON.parse(JSON.stringify(got.stack)) : null;
    BK.engine = got.engine || 'skyforge';
  }
  BK.layer = got.layer || null; BK.game = got.game_script || ''; BK.problems = got.problems || [];
  BK.code = got.code || ''; BK.compiler = !!got.compiler;
  Object.assign(BK.labels, got.labels || {});
}

async function blocksList(){
  bkPlace();
  BK.view = 'list'; BK.key = null;
  bkBox.innerHTML = `<div class="bk-empty">Reading the plugin's blocks…</div>`;
  let got;
  try { got = await bkGet('/api/blocks/list'); } catch (e) { bkBox.innerHTML = `<div class="bk-empty">${esc(e.message || e)}</div>`; return; }
  BK.list = got.things || [];
  bkDrawList();
}

function bkDrawList(){
  const L = BK.list || [];
  const lay = {link: 'Link · no script', game: 'Game\'s own script', blocks: 'Skyforge blocks'};
  bkBox.innerHTML = `<div class="bk-h"><span class="bk-name">Blocks <em>everything in the plugin with blocks</em></span>` +
    `<button class="ib" data-a="refresh" title="Read the list again">${icon('refresh')}</button>` +
    `<button class="ib" data-a="help" title="Guide: Blocks">${icon('help')}</button></div>` +
    `<div class="bk-list" style="flex:1;overflow:auto;min-height:0">` + (L.length ? `<table><tr><th>Thing</th><th>Way</th><th>When</th><th>Where</th></tr>` +
      L.map((t, i) => `<tr class="row" data-i="${i}"><td title="${esc(t.key)}">${esc(t.label || t.key)}</td>` +
        `<td><span class="bk-layer ${esc(t.layer || '')}">${esc(lay[t.layer] || '—')}</span></td>` +
        `<td>${esc((Array.isArray(t.events) ? t.events : t.events ? [String(t.events)] : []).join(', '))}${t.reusable ? ' · <em>' + esc(t.reusable) + '</em>' : ''}</td><td>${esc(t.where || '')}</td></tr>`).join('') + '</table>'
      : `<div class="bk-empty">Nothing in this plugin has blocks yet. Right-click a placed thing › Blocks, or its Scripts card's Blocks button.</div>`) + '</div>';
  bkBox.querySelector('[data-a=refresh]').onclick = blocksList;
  bkBox.querySelector('[data-a=help]').onclick = () => { if (typeof guides === 'function') guides('blocks'); };
  bkReusables(true).then(rs => {
    if (!rs.length || BK.view !== 'list') return;
    const box = bkBox.querySelector('.bk-list');
    const sec = h('div'); sec.innerHTML = `<table><tr><th>Reusable</th><th>On</th><th>Blanks</th><th></th></tr>` +
      rs.map((r, i) => `<tr class="row" data-r="${i}"><td>${esc(r.name)}</td><td>${r.things.length} thing${r.things.length === 1 ? '' : 's'}</td>` +
        `<td>${esc((r.blanks || []).map(b => b.label).join(', ') || '—')}</td><td class="muted">click: put it on the selected thing</td></tr>`).join('') + '</table>';
    box.appendChild(sec);
    for (const tr of sec.querySelectorAll('tr.row')) tr.title = 'Put these blocks on the thing selected in the Render Window, or go to one that has them';
    for (const tr of sec.querySelectorAll('tr.row')) tr.onclick = () => {
      const r = rs[+tr.dataset.r], t = W.sel && W.sel.length === 1 && W.sel[0].userData.thing;
      bkMenu(tr, [[t ? 'Put ' + r.name + ' on ' + (t.name || t.base || t.key) : 'Select one placed thing in the Render Window to put it on', () => bkAttach(t.key, r.name), !t],
        ['Open the first thing that has it', async () => { await bkGo(r.things[0]); blocksOpen(r.things[0]); }, !r.things.length]]);
    };
  });
  for (const tr of bkBox.querySelectorAll('tr.row[data-i]')) tr.title = 'Go to it and open its blocks';
  for (const tr of bkBox.querySelectorAll('tr.row[data-i]')) tr.onclick = async () => {
    const t = L[+tr.dataset.i];
    await bkGo(t.key);
    blocksOpen(t.key);
  };
}

// (a placed thing: its cell opened and it selected; anything else: its record shown)
async function bkGo(key){
  if (BK_DEMO) return;
  const base = key.split('#')[0];
  if (typeof W !== 'undefined' && W.byKey && W.byKey.has(base)){ select([base]); focusSel(); return; }
  let r = null;
  try { r = await get('/api/ref/cell?key=' + encodeURIComponent(base)); } catch (e) {}
  if (r && r.cell){
    await openCellView(r.cell, {select: base});
    for (let i = 0; i < 40 && !W.byKey.has(base); i++) await new Promise(res => setTimeout(res, 250));
    if (W.byKey.has(base)){ select([base]); focusSel(); }
  } else { if (!sideOf('record')) openPanel('record'); showRecord(base); }
}

// ---------- paths: 'e<i>' an event; 'e<i>.<j>' a block; then 'd' / 'e' / 'c<k>' go into an If's do / else or a
// message box's choice k (docs/blocks-api.md), so 'e0.1d.0' = event 0, its block 1, that If's do, block 0 ----------
function bkList(cp){
  const st = BK.stack;
  let m = /^e(\d+)$/.exec(cp);
  if (m){ const ev = st.events[+m[1]]; return ev ? (ev.do = ev.do || []) : null; }
  m = /^(.*)(d|e|c(\d+))$/.exec(cp);
  if (!m) return null;
  const b = bkBlock(m[1]);
  if (!b) return null;
  if (m[2] === 'd') return b.do = b.do || [];
  if (m[2] === 'e') return b.else = b.else || [];
  return b.choices && b.choices[+m[3]] ? b.choices[+m[3]] : null;
}
function bkBlock(p){
  const m = /^(.*)\.(\d+)$/.exec(p);
  if (!m) return null;
  const L = bkList(m[1]);
  return L ? L[+m[2]] : null;
}
function bkSplit(p){ const m = /^(.*)\.(\d+)$/.exec(p); return m ? [m[1], +m[2]] : null; }
const bkIsEvent = p => /^e\d+$/.test(p || '');
const bkIsBlock = p => /\.\d+$/.test(p || '');
// (the cards above a path, outermost first: for the Path line and unfolding)
function bkAncestors(p){
  const out = [];
  let s = p;
  while (s){
    out.unshift(s);
    if (bkIsEvent(s)) break;
    if (bkIsBlock(s)){ s = bkSplit(s)[0]; const m = /^(.*)d$/.exec(s); if (m) s = m[1]; continue; }   // (an If's do is the If's own body)
    const m = /^(.*?)(e|c\d+)$/.exec(s);
    s = m ? m[1] : '';
  }
  return out;
}

// ---------- names ----------
const BK_WORD = {who: 'person', thing: 'thing', to: 'place', at: 'thing', glob: 'global', kw: 'keyword', loc: 'location', msg: 'message',
  form: 'thing to copy', from: 'caster', target: 'target', quest: 'quest', item: 'item', spell: 'spell', faction: 'faction',
  scene: 'scene', sound: 'sound', effect: 'effect', marker: 'map marker', stage: 'stage', n: 'number', rank: 'rank', secs: 'seconds'};
const bkWord = n => BK_WORD[n] || n;
const BK_TIP = {stage: 'The stage number', n: 'The number', rank: 'The rank (friendship: -4 enemy … 4 lover)', secs: 'Seconds',
  fade: 'Fade in or out instead of popping', travel: 'Let the player fast travel there at once', on: 'Ticked: blocked; unticked: usable again',
  delay: 'Seconds before the other thing is used'};
function bkName(key){ return BK.labels[key] || key; }
function bkThingText(v){
  if (!v || !v.t) return '';
  if (v.t === 'self') return 'this thing';
  if (v.t === 'player') return 'the player';
  if (v.t === 'who') return 'who did it';
  if (v.t === 'linked') return 'linked thing' + (v.kw ? ' · ' + bkName(v.kw) : '');
  return v.k ? bkName(v.k) : '';
}
function bkCardTitle(p){
  if (bkIsEvent(p)){ const ev = BK.stack.events[+p.slice(1)]; return 'When ' + ((BK.cat.ev[ev.when] || {}).label || ev.when || '…'); }
  if (bkIsBlock(p)){
    const b = bkBlock(p) || {};
    if (b.op === 'if'){ const c = (b.checks || [])[0]; return 'If ' + (c ? (c.not ? 'not ' : '') + ((BK.cat.chk[c.k] || {}).label || c.k) : ''); }
    if (b.op === 'menu') return 'Message box';
    return ((BK.cat.op[b.op] || {}).label || b.op);
  }
  if (/e$/.test(p)) return 'Else';
  const m = /c(\d+)$/.exec(p);
  return m ? 'Choice ' + (+m[1] + 1) : p;
}
function bkCount(list){
  let n = 0;
  for (const b of list || []){
    n++;
    if (b.op === 'if') n += bkCount(b.do) + (b.else ? 1 + bkCount(b.else) : 0);
    if (b.op === 'menu') for (const ch of b.choices || []) n += 1 + bkCount(ch);
  }
  return n;
}

// ---------- new blocks ----------
function bkDefault(name, kind){
  if (kind === 'thing' || kind === 'actor') return name === 'who' ? {t: 'player'} : {t: 'self'};
  if (kind === 'cmp') return '==';
  if (kind === 'bool') return false;
  if (kind === 'int') return name === 'n' || name === 'rank' ? 1 : 0;
  if (kind === 'float') return name === 'secs' ? 1 : 0;
  return kind === 'text' ? '' : '';
}
function bkNew(item){
  const c = BK.cat;
  if (item.kind === 'if') return {op: 'if', checks: [bkNewCheck(item.check || 'stagedone')], any: false, do: []};
  if (item.kind === 'menu') return {op: 'menu', msg: '', choices: [[], []]};
  if (item.kind === 'check') return {op: 'if', checks: [bkNewCheck(item.name)], any: false, do: []};
  const op = c.op[item.name], b = {op: item.name};
  for (const [n, k] of op.fields) { const d = bkDefault(n, k); if (d !== '') b[n] = d; }
  return b;
}
function bkNewCheck(name){
  const ch = BK.cat.chk[name], c = {k: name, not: false};
  for (const [n, k] of ch.fields) { const d = bkDefault(n, k); if (d !== '') c[n] = d; }
  return c;
}
function bkNewEvent(when){
  const evs = BK.cat.events.filter(x => !BK.host || (x.hosts || []).includes(BK.host));
  const w = when || (evs.find(x => x.name === 'used') || evs[0] || {}).name;
  return {when: w, who: {k: 'player'}, often: {k: 'every', after: '', single: false}, do: []};
}

// ---------- sending: the stack as it is now, one Undo; only the newest reply is shown ----------
function bkSend(label){
  const key = BK.key, seq = ++BK.seq, stack = JSON.parse(JSON.stringify(BK.stack)), engine = BK.engine;
  bkDraw();
  BK.sending = (BK.sending || Promise.resolve()).then(async () => {
    const got = await bkPost('/api/blocks', {key, stack, engine, label: 'Blocks: ' + label});
    if (got.error){ fail(got.error); if (BK.key === key && seq === BK.seq) blocksOpen(key); return; }
    if (got.edits && typeof showEdits === 'function') showEdits(got.edits);
    if (BK.key !== key || seq !== BK.seq) return;
    bkTake(got, false);
    bkDrawHead();
  });
  return BK.sending;
}

// ---------- drawing ----------
function h(tag, cls, text){ const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }

function bkDraw(){
  if (BK.view === 'list') return bkDrawList();
  const keepScroll = bkBox.querySelector('.bk-stack') ? bkBox.querySelector('.bk-stack').scrollTop : 0;
  bkBox.innerHTML = '';
  const head = h('div', 'bk-h'); head.id = 'bk-head';
  bkBox.appendChild(head);
  const path = h('div', 'bk-path'); bkBox.appendChild(path);
  const fills = BK.host && bkFillsLine(); if (fills) bkBox.appendChild(fills);
  if (!BK.host){
    bkDrawHead();
    path.textContent = '';      // (no cards to click here: the hint about them would only mislead)
    // (said plainly, as the window's one content: a tester read the small grey line as a blank window, 8 Dec 2026)
    const why = h('div', 'bk-empty bk-cant');
    why.innerHTML = `<b>Blocks can't go on this.</b><br>${esc(BK.why || '')}<br><a data-a="guide">How Blocks work</a>`;
    why.querySelector('[data-a=guide]').onclick = () => { if (typeof guides === 'function') guides('blocks'); };
    bkBox.appendChild(why);
    return;
  }
  const main = h('div', 'bk-main');
  main.appendChild(bkPalette());
  if (BK.view === 'code'){
    const pre = h('div', 'bk-code', BK.code || '(no script: ' + (BK.layer === 'link' ? 'links only' : 'nothing yet') + ')');
    main.appendChild(pre);
  } else {
    const st = h('div', 'bk-stack');
    if (!BK.stack || !BK.stack.events.length){
      const e = h('div', 'bk-empty');
      e.innerHTML = 'No blocks yet. Drag a When from the palette here, or ' + `<a data-a="first" title="Start with a When: used by the player">start with “When used by the player”</a>.`;
      e.querySelector('[data-a=first]').onclick = () => { BK.stack = BK.stack || {v: 1, events: []}; BK.stack.events.push(bkNewEvent()); BK.sel = 'e0'; bkSend('a When'); };
      st.appendChild(e);
      bkReusables().then(rs => {
        if (!rs.length) return;
        const r = h('div', 'bk-empty'); r.appendChild(document.createTextNode('Or reusable blocks: '));
        for (const x of rs){ const b = h('button', 'bk-f', x.name); b.title = 'Put ' + x.name + ' on this thing (' + x.things.length + ' have it); fill its blanks after'; b.onclick = () => bkAttach(BK.key, x.name); r.appendChild(b); r.appendChild(document.createTextNode(' ')); }
        st.appendChild(r);
      });
    } else BK.stack.events.forEach((ev, i) => st.appendChild(bkEventCard(ev, i)));
    bkDropZone(st, null);
    main.appendChild(st);
    requestAnimationFrame(() => { st.scrollTop = keepScroll; });
  }
  bkBox.appendChild(main);
  const probs = h('div', 'bk-probs'); probs.id = 'bk-probs'; bkBox.appendChild(probs);
  const foot = h('div', 'bk-foot'); foot.id = 'bk-foot'; bkBox.appendChild(foot);
  bkDrawHead();
}

function bkDrawHead(){
  const head = $('bk-head');
  if (!head) return;
  const lay = {link: ['link', 'Link · no script'], game: ['game', 'Game\'s own script'], blocks: ['blocks', 'Skyforge blocks']}[BK.layer];
  const bad = BK.problems.filter(p => !p.advice).length, adv = BK.problems.length - bad;
  head.innerHTML = `<span class="bk-name" title="${esc(BK.key || '')}">${esc(BK.label)}<em>${esc(BK.host ? {ref: 'placed thing', actor: 'person', alias: 'quest alias', effect: 'magic effect'}[BK.host] || BK.host : '')}</em></span>` +
    (lay ? `<span class="bk-layer ${lay[0]}" title="${esc(BK.layer === 'game' ? 'Written as the game\'s own ' + BK.game + ', its properties set' : BK.layer === 'link' ? 'Written as links between the things (Reference properties): no script' : 'Skyforge writes a script for these blocks')}">${lay[1]}</span>` : '') +
    (BK.host ? `<select class="bk-f" data-a="engine" title="How the blocks reach the game (when Skyforge writes a script)">` +
      `<option value="skyforge"${BK.engine === 'skyforge' ? ' selected' : ''}>Skyforge</option>` +
      `<option value="papyrus"${BK.engine === 'papyrus' ? ' selected' : ''}${BK.compiler ? '' : ' disabled'}>Papyrus${BK.compiler ? '' : ' (needs the Creation Kit)'}</option></select>` +
      `<button class="${BK.view === 'code' ? 'on' : ''}" data-a="code" title="The blocks as Papyrus, read only">Code</button>` +
      `<span class="bk-prob${bad ? ' bad' : ''}" title="${bad ? 'Click: the first problem' : 'Nothing stops it being made'}">Problems ${bad}${adv ? ' · advice ' + adv : ''}</span>` +
      `<button class="ib" data-a="off" title="Take the blocks off (one Undo)">${icon('trash')}</button>` : '') +
    `<button class="ib" data-a="list" title="Every thing in the plugin with blocks">${icon('list')}</button>` +
    `<button class="ib" data-a="help" title="Guide: Blocks">${icon('help')}</button>`;
  const eng = head.querySelector('[data-a=engine]');
  if (eng){
    eng.title = BK.compiler ? 'How the blocks reach the game: Skyforge (no Creation Kit) or Papyrus (an ordinary script, compiled)' : 'Papyrus needs the Creation Kit\'s compiler, which isn\'t installed: Skyforge\'s engine needs nothing';
    eng.onchange = () => { BK.engine = eng.value; bkSend('engine'); };
  }
  const code = head.querySelector('[data-a=code]');
  if (code) code.onclick = () => { BK.view = BK.view === 'code' ? 'stack' : 'code'; bkDraw(); };
  const pr = head.querySelector('.bk-prob');
  if (pr) pr.onclick = () => { const p = BK.problems.find(x => !x.advice); if (p) bkSelectWhere(p.where); };
  const off = head.querySelector('[data-a=off]');
  if (off) off.onclick = async () => {
    if (!BK.stack || !BK.stack.events.length) return toast('It has no blocks');
    if (!await ask('Take the blocks off?', 'Its blocks and what they made (the script, or the links) come off ' + esc(BK.label) + '. Undo puts them back.', 'Take off', 'Keep')) return;
    const got = await bkPost('/api/blocks/remove', {key: BK.key});
    if (got.error) return fail(got.error);
    if (got.edits && typeof showEdits === 'function') showEdits(got.edits);
    blocksOpen(BK.key);
  };
  head.querySelector('[data-a=list]').onclick = blocksList;
  head.querySelector('[data-a=help]').onclick = () => { if (typeof guides === 'function') guides('blocks'); };
  // (the Path line, problems, foot)
  const path = bkBox.querySelector('.bk-path');
  if (path){
    path.innerHTML = '';
    if (BK.sel && BK.stack){
      const pl = h('span', '', 'Path'); pl.title = 'Every card from the When down to the selected one: click one to select it'; path.appendChild(pl);
      const anc = bkAncestors(BK.sel);
      anc.forEach((p, i) => {
        if (i) path.appendChild(h('span', 'sep', '›'));
        const c = h('span', 'c' + (p === BK.sel ? ' on' : ''), bkCardTitle(p));
        c.title = 'Select ' + c.textContent;
        c.onclick = () => bkSelect(p);
        path.appendChild(c);
      });
    } else { const t = h('span', '', 'Click a card to select it; drag from the palette to add.'); t.title = 'The Path line: shows where the selected card sits'; path.appendChild(t); }
  }
  const probs = $('bk-probs');
  if (probs){
    probs.innerHTML = '';
    probs.style.display = BK.problems.length ? '' : 'none';
    for (const p of BK.problems){
      const d = h('div', 'p' + (p.advice ? ' adv' : ''), p.text);
      d.title = p.advice ? 'Advice: the game can do this without a script. Click: the card it\'s about' : 'A problem: click to go to the card';
      d.onclick = () => bkSelectWhere(p.where);
      probs.appendChild(d);
    }
    for (const c of bkBox.querySelectorAll('.bkc')) c.classList.toggle('bad', BK.problems.some(p => !p.advice && p.where === c.dataset.path));
  }
  const foot = $('bk-foot');
  if (foot){
    const n = BK.stack ? BK.stack.events.reduce((a, ev) => a + bkCount(ev.do), 0) : 0;
    let deep = 0;
    const walk = (list, d) => { for (const b of list || []){ deep = Math.max(deep, d); if (b.op === 'if'){ walk(b.do, d + 1); walk(b.else, d + 1); } if (b.op === 'menu') for (const ch of b.choices || []) walk(ch, d + 2); } };
    if (BK.stack) for (const ev of BK.stack.events) walk(ev.do, 2);
    foot.innerHTML = `<span title="How many When cards and blocks this thing has">${BK.stack ? BK.stack.events.length : 0} When · ${n} block${n === 1 ? '' : 's'}</span><span title="How many cards deep the deepest block sits">deepest: ${deep} cards</span><span style="flex:1"></span>` +
      (BK.stack && BK.stack.events.length && !BK.stack.reusable ? `<a class="bk-add" data-a="reuse" title="Make these blocks reusable: put them on other things, each filling its own blanks">Make reusable…</a>` : '') +
      `<span title="How these blocks reach the game">${BK.layer === 'link' ? 'Links only: no script made' : BK.layer === 'game' ? 'The game\'s own ' + esc(BK.game) + ', properties set' : BK.engine === 'papyrus' ? 'Papyrus: compiled with the Creation Kit\'s compiler' : 'Skyforge engine: no Creation Kit needed'}</span>`;
    const ru = foot.querySelector('[data-a=reuse]'); if (ru) ru.onclick = bkMakeReusable;
  }
}

function bkSelect(p){
  BK.sel = p;
  for (const a of bkAncestors(p)) if (a !== p) BK.fold.delete(a);
  bkDraw();
  const el = bkBox.querySelector(`.bkc[data-path="${CSS.escape(p)}"]`);
  if (el) el.scrollIntoView({block: 'nearest'});
}
function bkSelectWhere(w){
  if (!w || !BK.stack) return;
  // (a problem's place: the nearest card at or above it: an event, a block, an Else or a Choice)
  let p = w;
  const isCard = q => bkIsEvent(q) || bkIsBlock(q) || /\.\d+(e|c\d+)$/.test(q);
  while (p && !isCard(p)) p = p.slice(0, -1);
  if (p) bkSelect(p);
}

// ---------- the palette ----------
function bkPalette(){
  const c = BK.cat, pal = h('div', 'bk-pal');
  const q = h('input', 'dlg-in'); q.placeholder = 'Search'; q.value = BK.q; q.spellcheck = false;
  q.title = 'Search the palette: type part of a block\'s name';
  pal.appendChild(q);
  const list = h('div'); pal.appendChild(list);
  const groups = [
    ['Links', 'link', [{kind: 'link', name: 'works', label: 'works another thing'}]],
    ['Events', 'ev', c.events.filter(x => !BK.host || (x.hosts || []).includes(BK.host)).map(x => ({kind: 'event', name: x.name, label: x.label}))],
    ['Actions', 'act', c.ops.map(x => ({kind: 'op', name: x.name, label: x.label})).concat(c.ops.some(x => x.name === 'gold') ? [] : [{kind: 'op', name: 'gold', label: 'gold'}])],
    ['Checks', 'chk', c.checks.map(x => ({kind: 'check', name: x.name, label: x.label}))],
    ['Flow', 'flow', [{kind: 'if', label: 'if'}, {kind: 'menu', label: 'message box'}]],
  ];
  const draw = () => {
    const s = BK.q.trim().toLowerCase();
    list.innerHTML = '';
    for (const [title, col, items] of groups){
      const shown = items.filter(x => !s || x.label.toLowerCase().includes(s));
      if (!shown.length) continue;
      const gt = h('div', 'ph2', title); gt.title = {Links: 'Links: what the game does with no script', Events: 'Events: when the blocks happen', Actions: 'Actions: what happens', Checks: 'Checks: for an If', Flow: 'Flow: If / Else and message boxes'}[title]; list.appendChild(gt);
      for (const it of shown){
        const d = h('div', 'pi', it.label);
        d.style.setProperty('--c', `var(--bk-${col === 'flow' && it.kind === 'menu' ? 'menu' : col})`);
        d.draggable = true;
        d.title = {link: 'A link between things: the game does it with no script (Activate Parent)', event: 'A When: drag into the stack',
          op: 'An action: drag into a When, If, Else or Choice', check: 'A check: drag onto an If, or into a card to make an If with it',
          if: 'If / Else: holds what happens when its checks pass, and what happens when they don\'t', menu: 'A message box: one Choice card a button'}[it.kind];
        d.ondragstart = e => { e.dataTransfer.setData('text/plain', JSON.stringify({add: it})); e.dataTransfer.effectAllowed = 'copy'; };
        d.title += '. Double-click: add it to the selected card';
        d.ondblclick = () => bkAddHere(it);
        list.appendChild(d);
      }
    }
  };
  q.oninput = () => { BK.q = q.value; draw(); };
  draw();
  return pal;
}
// (double-click in the palette: into the selected card, else the last When)
function bkAddHere(it){
  if (!BK.stack) BK.stack = {v: 1, events: []};
  if (it.kind === 'event'){ BK.stack.events.push(bkNewEvent(it.name)); BK.sel = 'e' + (BK.stack.events.length - 1); return bkSend('a When'); }
  if (!BK.stack.events.length) BK.stack.events.push(bkNewEvent());
  let cp = 'e' + (BK.stack.events.length - 1), at = null;
  if (BK.sel){
    if (bkIsEvent(BK.sel)) cp = BK.sel;
    else if (bkIsBlock(BK.sel)){
      const b = bkBlock(BK.sel);
      if (it.kind === 'check' && b && b.op === 'if'){ b.checks.push(bkNewCheck(it.name)); return bkSend('a check'); }
      if (b && b.op === 'if') cp = BK.sel + 'd'; else { const s = bkSplit(BK.sel); cp = s[0]; at = s[1] + 1; }
    } else cp = BK.sel;
  }
  bkInsert(cp, at, bkMake(it));
}
function bkMake(it){
  if (it.kind === 'link'){
    // (“this works that”: used by anyone, use that: Skyforge makes it an Activate Parent, no script)
    return {op: 'use', thing: {t: 'ref', k: ''}};
  }
  return bkNew(it);
}
function bkInsert(cp, at, b){
  const L = bkList(cp);
  if (!L) return;
  const j = at === null || at === undefined ? L.length : Math.min(at, L.length);
  L.splice(j, 0, b);
  BK.sel = cp + '.' + j;
  bkSend('a ' + bkCardTitle(BK.sel).toLowerCase());
}

// ---------- cards ----------
function bkCard(cls, col, path){
  const c = h('div', 'bkc ' + cls);
  c.title = '';
  c.style.setProperty('--c', `var(--bk-${col})`);
  c.dataset.path = path;
  if (path === BK.sel) c.classList.add('sel');
  const hd = h('div', 'hd'); c.appendChild(hd);
  hd.title = 'Click to select this card (Del takes it out, Ctrl+C copies it with everything inside)';
  hd.onclick = e => { if (e.target === hd || e.target.classList.contains('n') || e.target.classList.contains('cnt')) bkSelect(path); };
  return [c, hd];
}
function bkFold(hd, path, count){
  const f = h('span', 'fold', BK.fold.has(path) ? '▸' : '▾');
  f.title = BK.fold.has(path) ? 'Unfold' : 'Fold';
  f.onclick = e => { e.stopPropagation(); BK.fold.has(path) ? BK.fold.delete(path) : BK.fold.add(path); bkDraw(); };
  hd.appendChild(f);
  return BK.fold.has(path);
}
function bkGrip(hd, path){
  const g = h('span', 'grip', '⠿');
  g.title = 'Drag to move it, with everything inside';
  g.draggable = true;
  g.ondragstart = e => { e.stopPropagation(); e.dataTransfer.setData('text/plain', JSON.stringify({move: path})); e.dataTransfer.effectAllowed = 'move'; };
  hd.insertBefore(g, hd.firstChild);
}
function bkRemoveBtn(hd, fn, tip){
  const x = h('span', 'bk-x', '✕'); x.title = tip || 'Take it out (Del)';
  x.onclick = e => { e.stopPropagation(); fn(); };
  hd.appendChild(x);
}
function bkBody(c, listPath, list){
  const bd = h('div', 'bd');
  bd.dataset.list = listPath;
  (list || []).forEach((b, j) => bd.appendChild(bkBlockCard(b, listPath + '.' + j)));
  if (!(list || []).length) { const s = h('div', 'bk-slot', 'drop a block here'); s.title = 'Empty: drag a block from the palette here'; bd.appendChild(s); }
  bkDropZone(bd, listPath);
  c.appendChild(bd);
}

function bkEventCard(ev, i){
  const path = 'e' + i, c0 = BK.cat;
  const [c, hd] = bkCard('ev', 'ev', path);
  const folded = bkFold(hd, path);
  bkGrip(hd, path);
  hd.appendChild(h('span', 'n', 'When'));
  hd.lastChild.title = 'When: what happens to this thing starts the blocks below';
  const evs = c0.events.filter(x => !BK.host || (x.hosts || []).includes(BK.host) || x.name === ev.when);
  hd.appendChild(bkSelectF(evs.map(x => [x.name, x.label]), ev.when, v => { ev.when = v; bkSend('when'); }, 'What happens'));
  const meta = c0.ev[ev.when] || {};
  if (meta.who !== false){
    hd.appendChild(h('span', '', 'by'));
    hd.lastChild.title = 'Who must do it for the blocks to run';
    ev.who = ev.who || {k: 'player'};
    hd.appendChild(bkSelectF(c0.who, ev.who.k, v => { ev.who = {k: v}; bkSend('who'); }, 'Who does it'));
    if (ev.who.k === 'person') hd.appendChild(bkRefBtn(ev.who.x, k => { ev.who.x = k; bkSend('who'); }, 'person'));
    if (ev.who.k === 'faction') hd.appendChild(bkFormBtn(ev.who.x, 'Faction', k => { ev.who.x = k; bkSend('who'); }, 'faction'));
  }
  if (folded) { const n = h('span', 'cnt', bkCount(ev.do) + ' blocks folded'); hd.appendChild(n); }
  bkRemoveBtn(hd, () => { BK.stack.events.splice(i, 1); BK.sel = null; bkSend('a When taken out'); }, 'Take this When out, with its blocks');
  if (!folded){
    const row = h('div', 'row2');
    row.title = 'How often the blocks may run, and what becomes of this thing afterwards';
    ev.often = ev.often || {k: 'every'};
    row.appendChild(h('span', '', 'How often'));
    row.appendChild(bkSelectF([['every', 'every time'], ['once', 'once'], ['times', 'at most']], ev.often.k || 'every', v => { ev.often.k = v; if (v === 'times' && !ev.often.n) ev.often.n = 3; bkSend('how often'); }, 'How often'));
    if (ev.often.k === 'times'){
      row.appendChild(bkNum(ev.often.n || 1, 'int', v => { ev.often.n = v; bkSend('how often'); }, 'How many times'));
      row.appendChild(h('span', '', 'times'));
    }
    row.appendChild(h('span', '', 'Afterwards'));
    row.appendChild(bkSelectF([['', 'stays'], ['off', 'switched off'], ['delete', 'deleted']], ev.often.after || '', v => { ev.often.after = v; bkSend('afterwards'); }, 'What becomes of this thing after it has run'));
    row.appendChild(bkTick(!!ev.often.single, 'one at a time', v => { ev.often.single = v; bkSend('one at a time'); }, 'Ignore it while the blocks are still running (quick clicks)'));
    if (ev.when === 'timer' || ev.when === 'hours'){
      row.appendChild(h('span', '', ev.when === 'timer' ? 'Seconds' : 'Hours'));
      row.appendChild(bkNum(ev.secs || 1, 'float', v => { ev.secs = v; bkSend('timer'); }, 'How long between'));
    }
    c.appendChild(row);
    bkBody(c, path, ev.do);
  }
  return c;
}

function bkBlockCard(b, path){
  const wrap = document.createDocumentFragment();
  if (b.op === 'if') return bkIfCards(b, path);
  if (b.op === 'menu') return bkMenuCard(b, path);
  const meta = BK.cat.op[b.op] || {label: b.op, fields: []};
  const [c, hd] = bkCard('leaf', 'act', path);
  bkGrip(hd, path);
  hd.appendChild(h('span', 'n', meta.label[0].toUpperCase() + meta.label.slice(1)));
  hd.lastChild.title = 'An action: ' + meta.label;
  for (const [n, k] of meta.fields) hd.appendChild(bkField(b, n, k));
  // (Use: what it becomes as a link, an Activate Parent: after how long, and whether only this can work it)
  const lf = meta.link_fields || (b.op === 'use' ? [['delay', 'float'], ['only', 'bool']] : []);
  for (const [n, k] of lf){
    if (n === 'delay'){ hd.appendChild(h('span', 'bk-lab', 'after')); const i = bkNum(b.delay || 0, 'float', v => { b.delay = v; bkSend('delay'); }, 'Seconds before the other thing is used: the link delay'); hd.appendChild(i); hd.appendChild(h('span', 'bk-lab', 's')); }
    else if (n === 'only') hd.appendChild(bkTick(!!b.only, 'only by this', v => { b.only = v; bkSend('only by this'); }, 'The other thing works only through this one, not by hand (“parent activate only”)'));
    else hd.appendChild(bkField(b, n, k));
  }
  bkRemoveBtn(hd, () => bkTakeOut(path));
  const lw = h('div', 'bk-leafwrap'); lw.appendChild(c); wrap.appendChild(lw);
  return lw;
}

function bkIfCards(b, path){
  const box = h('div');
  const [c, hd] = bkCard('', 'chk', path);
  const folded = bkFold(hd, path);
  bkGrip(hd, path);
  hd.appendChild(h('span', 'n', 'If'));
  hd.lastChild.title = 'If: the blocks inside happen only when its checks pass';
  b.checks = b.checks || [];
  if (b.checks.length > 1) hd.appendChild(bkSelectF([['all', 'all of these'], ['any', 'any of these']], b.any ? 'any' : 'all', v => { b.any = v === 'any'; bkSend('all or any'); }, 'Every check must pass, or one is enough'));
  if (folded){ hd.appendChild(h('span', '', bkCardTitle(path).slice(3))); hd.appendChild(h('span', 'cnt', bkCount(b.do) + ' blocks folded')); }
  if (!b.else){
    const add = h('span', 'bk-add', '+ Else'); add.title = 'What happens when the checks don\'t pass';
    add.onclick = e => { e.stopPropagation(); b.else = []; BK.sel = path + 'e'; bkSend('an Else'); };
    hd.appendChild(add);
  }
  bkRemoveBtn(hd, () => bkTakeOut(path), 'Take the If out, with everything inside (Del)');
  if (!folded){
    b.checks.forEach((ch, n) => {
      const row = h('div', 'chk');
      row.title = 'A check: the If passes when ' + (b.checks.length > 1 ? (b.any ? 'any of its checks is' : 'all its checks are') : 'it is') + ' so';
      row.appendChild(h('span', 'and', n === 0 ? '' : b.any ? 'or' : 'and'));
      const nt = h('button', 'bk-f not' + (ch.not ? ' on' : ''), 'not'); nt.title = 'Turn the check round: passes when it isn\'t so';
      nt.onclick = () => { ch.not = !ch.not; bkSend('not'); };
      row.appendChild(nt);
      row.appendChild(bkSelectF(BK.cat.checks.map(x => [x.name, x.label]), ch.k, v => { b.checks[n] = bkNewCheck(v); b.checks[n].not = ch.not; bkSend('check'); }, 'What to check'));
      for (const [fn, fk] of (BK.cat.chk[ch.k] || {fields: []}).fields) row.appendChild(bkField(ch, fn, fk));
      if (b.checks.length > 1) { const x = h('span', 'bk-x', '✕'); x.title = 'Take this check out'; x.onclick = () => { b.checks.splice(n, 1); bkSend('a check taken out'); }; row.appendChild(x); }
      c.appendChild(row);
    });
    const more = h('div', 'chk'); const a = h('span', 'bk-add', '+ check'); a.title = 'Another check (all or any of them)';
    a.onclick = () => { b.checks.push(bkNewCheck('stagedone')); bkSend('a check'); };
    more.appendChild(h('span', 'and', '')); more.appendChild(a); c.appendChild(more);
    // (a check dropped on the If joins its checks)
    c.addEventListener('drop', e => {
      const d = bkData(e); if (!d || !d.add || d.add.kind !== 'check' || e.target.closest('.bd') !== null && e.target.closest('.bkc') !== c) return;
      e.preventDefault(); e.stopPropagation(); b.checks.push(bkNewCheck(d.add.name)); bkSend('a check');
    });
    bkBody(c, path + 'd', b.do);
  }
  box.appendChild(c);
  if (b.else){
    const ep = path + 'e';
    const [ce, he] = bkCard('', 'chk', ep);
    const ef = bkFold(he, ep);
    he.appendChild(h('span', 'n', 'Else'));
    he.lastChild.title = 'Else: happens when the If\'s checks don\'t pass';
    if (ef) he.appendChild(h('span', 'cnt', bkCount(b.else) + ' blocks folded'));
    bkRemoveBtn(he, () => { delete b.else; BK.sel = path; bkSend('Else taken out'); }, 'Take the Else out, with everything inside');
    if (!ef) bkBody(ce, ep, b.else);
    box.appendChild(ce);
  }
  return box;
}

function bkMenuCard(b, path){
  const [c, hd] = bkCard('', 'menu', path);
  const folded = bkFold(hd, path);
  bkGrip(hd, path);
  hd.appendChild(h('span', 'n', 'Message box'));
  hd.lastChild.title = 'Message box: asks the player; each button is a Choice card below';
  hd.appendChild(bkFormBtn(b.msg, 'Message', k => { b.msg = k; bkSend('message box'); }, 'message'));
  b.choices = b.choices || [];
  if (folded) hd.appendChild(h('span', 'cnt', bkCount([b]) - 1 + ' blocks folded'));
  const add = h('span', 'bk-add', '+ Choice'); add.title = 'One Choice a button of the message';
  add.onclick = e => { e.stopPropagation(); b.choices.push([]); BK.sel = path + 'c' + (b.choices.length - 1); bkSend('a choice'); };
  hd.appendChild(add);
  bkRemoveBtn(hd, () => bkTakeOut(path), 'Take the message box out, with its choices (Del)');
  if (!folded){
    const bd = h('div', 'bd');
    b.choices.forEach((ch, k) => {
      const cp = path + 'c' + k;
      const [cc, ch2] = bkCard('', 'menu', cp);
      const cf = bkFold(ch2, cp);
      ch2.appendChild(h('span', 'n', 'Choice ' + (k + 1)));
      ch2.lastChild.title = 'What happens when the player presses button ' + (k + 1) + ' of the message';
      const btn = (BK.labels[b.msg + '#' + k] || '');
      if (btn) { ch2.appendChild(h('span', 'bk-f', btn)); ch2.lastChild.title = 'The button\'s words, from the message'; }
      if (cf) ch2.appendChild(h('span', 'cnt', bkCount(ch) + ' blocks folded'));
      bkRemoveBtn(ch2, () => { b.choices.splice(k, 1); BK.sel = path; bkSend('a choice taken out'); }, 'Take this choice out, with what it does');
      if (!cf){
        if (!ch.length) { const e = h('div', 'bk-slot', 'empty: does nothing'); e.title = 'This button does nothing: drag a block here to make it do something'; const bd2 = h('div', 'bd'); bd2.dataset.list = cp; bd2.appendChild(e); bkDropZone(bd2, cp); cc.appendChild(bd2); }
        else bkBody(cc, cp, ch);
      }
      bd.appendChild(cc);
    });
    c.appendChild(bd);
  }
  return c;
}

function bkTakeOut(path){
  const s = bkSplit(path); if (!s) return;
  const L = bkList(s[0]); if (!L) return;
  L.splice(s[1], 1);
  BK.sel = L.length ? s[0] + '.' + Math.min(s[1], L.length - 1) : (bkIsEvent(s[0]) ? s[0] : null);
  bkSend('a block taken out');
}

// ---------- fields: a picker by kind ----------
function bkSelectF(pairs, val, set, tip){
  const s = h('select', 'bk-f');
  s.innerHTML = pairs.map(([k, l]) => `<option value="${esc(k)}"${k === val ? ' selected' : ''}>${esc(l)}</option>`).join('');
  if (!pairs.some(([k]) => k === val)) s.insertAdjacentHTML('afterbegin', `<option value="" selected>…</option>`);
  if (tip) s.title = tip;
  s.onchange = () => set(s.value);
  return s;
}
function bkNum(val, kind, set, tip){
  const i = h('input', 'bk-f'); i.type = 'number'; i.step = kind === 'int' ? '1' : 'any'; i.value = val === undefined ? '' : val;
  if (tip) i.title = tip;
  i.onkeydown = e => { if (e.key === 'Enter') i.blur(); };
  i.onchange = () => { const v = kind === 'int' ? parseInt(i.value) : parseFloat(i.value); if (!isNaN(v)) set(v); };
  return i;
}
function bkTick(val, word, set, tip){
  const l = h('label', 'bk-tick'); const c = h('input'); c.type = 'checkbox'; c.checked = !!val;
  c.onchange = () => set(c.checked);
  l.appendChild(c); l.appendChild(document.createTextNode(word));
  if (tip) l.title = tip;
  return l;
}
function bkField(o, n, kind){
  const v = o[n];
  if (v && typeof v === 'object' && 'blank' in v) return bkBlankW(v.blank, kind, n, o);
  const w = bkValueW(v, kind, val => { o[n] = val; bkSend(bkWord(n)); }, n);
  w.oncontextmenu = e => {
    e.preventDefault(); e.stopPropagation();
    const re = BK.stack && BK.stack.reusable;
    bkMenu(w, [[re ? 'Blank: each thing fills it' : 'Blank (make the blocks reusable first: Make reusable, below)', () => bkMakeBlank(o, n, kind), !re]]);
  };
  return w;
}
function bkValueW(v, kind, set, n){
  if (kind === 'thing' || kind === 'actor') return bkThingBtn(v, set, n, kind === 'actor');
  if (kind.startsWith('form:')) return bkFormBtn(v, kind.slice(5), set, n);
  if (kind === 'int' || kind === 'float') { const i = bkNum(v, kind, set, BK_TIP[n] || 'The ' + bkWord(n)); i.placeholder = bkWord(n); return i; }
  if (kind === 'text'){
    const i = h('input', 'bk-f t'); i.value = v || ''; i.placeholder = 'the message'; i.spellcheck = false;
    i.title = 'The words shown in the corner of the screen';
    i.onkeydown = e => { if (e.key === 'Enter') i.blur(); };
    i.onchange = () => set(i.value);
    return i;
  }
  if (kind === 'bool') return bkTick(v, {fade: 'fade', travel: 'fast travel', on: 'blocked'}[n] || n, set, BK_TIP[n] || bkWord(n));
  if (kind === 'cmp') return bkSelectF((BK.cat.cmp || ['==', '!=', '>', '>=', '<', '<=']).map(x => [x, {'==': '=', '!=': '≠', '>': '>', '>=': '≥', '<': '<', '<=': '≤'}[x] || x]), v || '==', set, 'How to compare');
  return h('span', 'bk-f', String(v === undefined ? '' : v));
}
// (a blank of a reusable stack: gold and dashed; its value is this thing's fill, kept in stack.fills)
function bkBlankOf(id){ return ((BK.stack.reusable || {}).blanks || []).find(x => x.id === id) || {id, label: id}; }
function bkBlankW(id, kind, n, o){
  const st = BK.stack, b = bkBlankOf(id);
  st.fills = st.fills || {};
  const w = bkValueW(st.fills[id], b.kind || kind, val => { st.fills[id] = val; bkSend('blank ' + b.label); }, n);
  w.classList.add('blank');
  w.title = 'Blank “' + b.label + '”: this thing\'s own. Every thing with ' + ((st.reusable || {}).name || 'these blocks') + ' shares the blocks, each fills its blanks.';
  if (o) w.oncontextmenu = e => {
    e.preventDefault(); e.stopPropagation();
    bkMenu(w, [['Not a blank: this value on every thing', () => {
      o[n] = st.fills[id];
      if (!bkUses(id)){ st.reusable.blanks = st.reusable.blanks.filter(x => x.id !== id); delete st.fills[id]; }
      bkSend('blank taken away');
    }]]);
  };
  return w;
}
function bkUses(id){
  let n = 0;
  const walk = x => { if (Array.isArray(x)) x.forEach(walk); else if (x && typeof x === 'object'){ if (x.blank === id) n++; else Object.values(x).forEach(walk); } };
  for (const ev of BK.stack.events) walk(ev);
  return n;
}
async function bkMakeBlank(o, n, kind){
  const st = BK.stack;
  const label = await askText('Blank', 'Its name (each thing with these blocks fills it)', bkWord(n)[0].toUpperCase() + bkWord(n).slice(1));
  if (!label) return;
  const ids = (st.reusable.blanks || []).map(x => +String(x.id).slice(1) || 0);
  const id = 'b' + (Math.max(0, ...ids) + 1);
  st.reusable.blanks = (st.reusable.blanks || []).concat([{id, label, kind}]);
  st.fills = st.fills || {};
  st.fills[id] = o[n];
  o[n] = {blank: id};
  bkSend('a blank');
}

// ---------- reusable stacks: made from a thing's blocks, put on others; each thing fills the blanks ----------
async function bkReusables(fresh){
  if (fresh || !BK.reus) BK.reus = bkGet('/api/blocks/reusables').then(r => r.reusables || []).catch(() => []);
  return BK.reus;
}
async function bkMakeReusable(){
  if (!BK.stack || !BK.stack.events.length) return toast('Make some blocks first');
  const name = await askText('Make reusable', 'Its name (shown wherever it can be put on)', '', 'The placed things it names become blanks each thing fills in; changing the blocks later changes them on every thing that has them.');
  if (!name) return;
  const got = await bkPost('/api/blocks/reusable', {key: BK.key, name});
  if (got.error) return fail(got.error);
  if (got.edits && typeof showEdits === 'function') showEdits(got.edits);
  bkReusables(true);
  bkTake(got, true); bkDraw();
  toast(name + ' is reusable: put it on other things from Gameplay › Blocks or their Scripts card', 'ok');
}
async function bkAttach(key, name){
  if (!key) return toast('Select one placed thing first');
  const got = await bkPost('/api/blocks/attach', {key, name});
  if (got.error) return fail(got.error);
  if (got.edits && typeof showEdits === 'function') showEdits(got.edits);
  bkReusables(true);
  await blocksOpen(key);
}
function bkFillsLine(){
  const st = BK.stack, re = st && st.reusable;
  if (!re) return null;
  const line = h('div', 'bk-fills');
  line.title = 'Reusable blocks: shared by every thing that has them; each fills its own blanks';
  line.appendChild(h('span', 'lab', 'Reusable'));
  const rn = h('span', 'bk-f', re.name); rn.title = 'The reusable blocks\' name'; line.appendChild(rn);
  const on = h('span', 'lab', 'on … things'); line.appendChild(on);
  bkReusables().then(rs => { const r = rs.find(x => x.name === re.name); on.textContent = 'on ' + (r ? r.things.length : 1) + ' thing' + (r && r.things.length === 1 ? '' : 's'); });
  const bl = re.blanks || [];
  line.appendChild(h('span', 'lab', bl.length ? '· this one\'s blanks:' : '· no blanks (right-click a field › Blank)'));
  for (const b of bl){
    line.appendChild(h('span', 'lab', b.label));
    line.appendChild(bkBlankW(b.id, b.kind, b.label, null));
  }
  return line;
}

function bkFormBtn(key, ptype, set, word){
  const b = h('button', 'bk-f dd' + (key ? '' : ' none'), key ? bkName(key) : bkWord(word));
  b.title = (key ? bkName(key) + ' · ' + key + '\n' : '') + 'Pick a ' + bkWord(word) + ' (' + ptype + ')';
  b.onclick = async e => {
    e.stopPropagation();
    const types = (BK.cat.types || {})[ptype] || null;
    const k = await pickRecord(b, types, bkWord(word)[0].toUpperCase() + bkWord(word).slice(1));
    if (!k) return;
    if (!BK.labels[k]) try { const r = await get('/api/record?key=' + encodeURIComponent(k)); BK.labels[k] = r.name || r.edid || k; } catch (er) {}
    set(k);
  };
  return b;
}
// (a placed thing: the one selected in the Render Window, as the Scripts card's 📍)
function bkRefBtn(key, set, word){
  const b = h('button', 'bk-f' + (key ? '' : ' none'), (key ? bkName(key) : bkWord(word)) + ' 📍');
  b.title = 'Select it in the Render Window, then click here';
  b.onclick = e => { e.stopPropagation(); const p = bkPicked(); if (p) set(p); };
  return b;
}
function bkPicked(){
  if (BK_DEMO){ BK.labels['Demo.esp:00A001'] = 'Picked thing (demo)'; return 'Demo.esp:00A001'; }
  const p = typeof pickForm === 'function' ? pickForm(true) : null;
  if (!p) return null;
  BK.labels[p.key] = p.name || p.key;
  return p.key;
}
function bkThingBtn(v, set, word, actor){
  v = v || {};
  const b = h('button', 'bk-f dd' + (v.t ? '' : ' none'), v.t ? bkThingText(v) + (v.t === 'ref' ? ' 📍' : '') : bkWord(word));
  b.title = (actor ? 'A person: ' : 'A thing: ') + 'this thing, the player, who did it, the linked thing, or one selected in the Render Window';
  b.onclick = e => {
    e.stopPropagation();
    bkMenu(b, [
      ['this thing', () => set({t: 'self'})],
      ['the player', () => set({t: 'player'})],
      ['who did it', () => set({t: 'who'})],
      ['linked thing', () => set({t: 'linked'})],
      ['linked thing, by keyword…', async () => { const k = await pickRecord(b, ['KYWD'], 'Keyword'); if (k){ if (!BK.labels[k]) try { const r = await get('/api/record?key=' + encodeURIComponent(k)); BK.labels[k] = r.edid || k; } catch (er) {} set({t: 'linked', kw: k}); } }],
      ['the thing selected in the Render Window 📍', () => { const k = bkPicked(); if (k) set({t: 'ref', k}); }],
    ]);
  };
  return b;
}
function bkMenu(anchor, items){
  document.querySelectorAll('.bk-menu').forEach(x => x.remove());
  const m = h('div', 'bk-menu');
  for (const [l, fn, dim] of items){
    const d = h('div', dim ? 'dim' : '', l);
    d.title = dim ? 'Not now' : l;
    if (!dim) d.onclick = () => { m.remove(); fn(); };
    m.appendChild(d);
  }
  document.body.appendChild(m);
  const r = anchor.getBoundingClientRect();
  m.style.left = Math.min(r.left, innerWidth - m.offsetWidth - 8) + 'px';
  m.style.top = (r.bottom + m.offsetHeight + 8 < innerHeight ? r.bottom + 2 : r.top - m.offsetHeight - 2) + 'px';
  const out = e => { if (!m.contains(e.target)){ m.remove(); removeEventListener('pointerdown', out, true); } };
  setTimeout(() => addEventListener('pointerdown', out, true), 0);
}

// ---------- dragging: from the palette, or a card by its head, into a card's body; a gold line shows where ----------
function bkData(e){ try { return JSON.parse(e.dataTransfer.getData('text/plain')); } catch (er) { return null; } }
function bkDropZone(el, listPath){
  el.addEventListener('dragover', e => {
    if (e.target.closest('.bd') !== (listPath === null ? null : el) && listPath !== null) return;
    if (listPath === null && e.target.closest('.bd')) return;
    e.preventDefault(); e.stopPropagation();
    e.dataTransfer.dropEffect = e.dataTransfer.effectAllowed === 'move' ? 'move' : 'copy';
    bkLine(el, bkIndexAt(el, e.clientY));
  });
  el.addEventListener('dragleave', e => { if (!el.contains(e.relatedTarget)) bkLine(null); });
  el.addEventListener('drop', e => {
    if (listPath !== null && e.target.closest('.bd') !== el) return;
    if (listPath === null && e.target.closest('.bd')) return;
    const d = bkData(e); bkLine(null);
    if (!d) return;
    e.preventDefault(); e.stopPropagation();
    const at = bkIndexAt(el, e.clientY);
    if (listPath === null) return bkDropRoot(d, at);
    bkDropInto(d, listPath, at);
  });
}
// (the children of a body that count as places: cards and leaf wraps, not slots)
function bkKids(el){ return [...el.children].filter(x => x.classList.contains('bkc') || x.classList.contains('bk-leafwrap') || (x.tagName === 'DIV' && x.querySelector(':scope > .bkc'))); }
function bkIndexAt(el, y){
  const kids = bkKids(el);
  for (let i = 0; i < kids.length; i++){ const r = kids[i].getBoundingClientRect(); if (y < r.top + r.height / 2) return i; }
  return kids.length;
}
function bkLine(el, at){
  bkBox.querySelectorAll('.bk-drop').forEach(x => x.remove());
  if (!el) return;
  const kids = bkKids(el), line = h('div', 'bk-drop');
  line.title = 'The block lands here';
  if (at < kids.length) el.insertBefore(line, kids[at]); else {
    const slot = el.querySelector(':scope > .bk-slot');
    slot ? el.insertBefore(line, slot) : el.appendChild(line);
  }
}
function bkDropRoot(d, at){
  BK.stack = BK.stack || {v: 1, events: []};
  const evs = BK.stack.events;
  if (d.add && d.add.kind === 'event'){ evs.splice(at, 0, bkNewEvent(d.add.name)); BK.sel = 'e' + at; return bkSend('a When'); }
  if (d.move && bkIsEvent(d.move)){
    const from = +d.move.slice(1); const [ev] = evs.splice(from, 1); const to = at > from ? at - 1 : at;
    evs.splice(to, 0, ev); BK.sel = 'e' + to; return bkSend('a When moved');
  }
  if (d.add){                                    // (a block dropped beside the Whens: a new When for it)
    evs.splice(at, 0, bkNewEvent()); BK.sel = 'e' + at;
    return bkInsert('e' + at, 0, bkMake(d.add));
  }
}
function bkDropInto(d, listPath, at){
  if (d.add){
    if (d.add.kind === 'event') return toast('A When goes at the top level, not inside another card');
    return bkInsert(listPath, at, bkMake(d.add));
  }
  if (!d.move || bkIsEvent(d.move)) return toast('A When goes at the top level, not inside another card');
  if (listPath === d.move || listPath.startsWith(d.move + '.') || listPath.startsWith(d.move + 'd') || listPath.startsWith(d.move + 'e') || listPath.startsWith(d.move + 'c'))
    return toast('A card can\'t go inside itself');
  const [fromList, fromJ] = bkSplit(d.move);
  const src = bkList(fromList), dst = bkList(listPath);
  if (!src || !dst) return;
  // (take it out first; a later place in the same list moves up one)
  const same = fromList === listPath;
  const [b] = src.splice(fromJ, 1);
  // (the target list's path may have shifted when the source sat before it in the same parent list: find it again)
  const dst2 = bkList(bkShift(listPath, fromList, fromJ)) || dst;
  let j = same && at > fromJ ? at - 1 : at;
  j = Math.min(j, dst2.length);
  dst2.splice(j, 0, b);
  BK.sel = bkShift(listPath, fromList, fromJ) + '.' + j;
  bkSend('a block moved');
}
// (a path after the block at <list>.<j> was taken out: later siblings and what's inside them move up one)
function bkShift(path, list, j){
  const pre = list + '.';
  if (!path.startsWith(pre)) return path;
  const m = /^(\d+)(.*)$/.exec(path.slice(pre.length));
  if (!m || +m[1] <= j) return path;
  return pre + (+m[1] - 1) + m[2];
}

// ---------- keys, while the panel has the focus ----------
bkBox.addEventListener('mousedown', e => { if (!/INPUT|SELECT|TEXTAREA|BUTTON/.test(e.target.tagName)) bkBox.focus({preventScroll: true}); });
bkBox.addEventListener('keydown', e => {
  if (typing(e) || BK.view !== 'stack' || !BK.stack) return;
  const ctrl = e.ctrlKey || e.metaKey, p = BK.sel;
  const stop = () => { e.preventDefault(); e.stopPropagation(); };
  if (e.key === 'Escape' && p){ stop(); BK.sel = null; return bkDraw(); }
  if (!p) return;
  if (e.key === 'Delete'){
    stop();
    if (bkIsEvent(p)){ BK.stack.events.splice(+p.slice(1), 1); BK.sel = null; return bkSend('a When taken out'); }
    if (bkIsBlock(p)) return bkTakeOut(p);
    if (/e$/.test(p)){ const b = bkBlock(p.slice(0, -1)); if (b){ delete b.else; BK.sel = p.slice(0, -1); return bkSend('Else taken out'); } }
    return;
  }
  if (ctrl && !e.shiftKey && e.key.toLowerCase() === 'c'){
    stop();
    const o = bkIsEvent(p) ? BK.stack.events[+p.slice(1)] : bkIsBlock(p) ? bkBlock(p) : null;
    if (!o) return toast('Select a When or a block to copy');
    BK.clip = {event: bkIsEvent(p), o: JSON.parse(JSON.stringify(o))};
    return toast('Copied ' + bkCardTitle(p) + (bkIsEvent(p) || o.op === 'if' || o.op === 'menu' ? ', with everything inside' : ''));
  }
  if (ctrl && !e.shiftKey && e.key.toLowerCase() === 'v'){
    stop();
    if (!BK.clip) return toast('Copy a card first (Ctrl+C)');
    const o = JSON.parse(JSON.stringify(BK.clip.o));
    if (BK.clip.event){ const at = bkIsEvent(p) ? +p.slice(1) + 1 : BK.stack.events.length; BK.stack.events.splice(at, 0, o); BK.sel = 'e' + at; return bkSend('pasted'); }
    if (bkIsEvent(p)) return bkInsert(p, null, o);
    if (bkIsBlock(p)){ const b = bkBlock(p); if (b && b.op === 'if') return bkInsert(p + 'd', null, o); const s = bkSplit(p); return bkInsert(s[0], s[1] + 1, o); }
    return bkInsert(p, null, o);
  }
  if (ctrl && (e.key === 'ArrowUp' || e.key === 'ArrowDown')){
    stop();
    const d = e.key === 'ArrowUp' ? -1 : 1;
    if (bkIsEvent(p)){
      const i = +p.slice(1), j = i + d, evs = BK.stack.events;
      if (j < 0 || j >= evs.length) return;
      [evs[i], evs[j]] = [evs[j], evs[i]]; BK.sel = 'e' + j; return bkSend('a When moved');
    }
    if (!bkIsBlock(p)) return;
    const [lp, i] = bkSplit(p), L = bkList(lp), j = i + d;
    if (!L || j < 0 || j >= L.length) return;
    [L[i], L[j]] = [L[j], L[i]]; BK.sel = lp + '.' + j; return bkSend('a block moved');
  }
});

// ---------- after a load or a Save keys change: read it again if it's open ----------
{
  const again = () => { if (BK.view === 'list' && bkBox.offsetWidth) blocksList(); else if (BK.key && bkBox.offsetWidth) blocksOpen(BK.key); };
  if (typeof afterLoad === 'function'){ const _after = afterLoad; afterLoad = async (...a) => { const r = await _after(...a); again(); return r; }; }
  for (const n of ['save', 'saveAs']){
    const f = window[n]; if (typeof f !== 'function') continue;
    window[n] = async function(){ const r = await f.apply(this, arguments); again(); return r; };
  }
}

// ---------- ways in: right-click a placed thing › Blocks; Gameplay › Blocks ----------
{
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const t = W.sel.length === 1 && W.sel[0].userData.thing;
    if (t) E.splice(1, 0, {label: 'Blocks', icon: 'blocks', run: () => blocksOpen(t.key)});
    return E;
  };
  const gp = MENUS.find(m => m[0] === 'Gameplay') || MENUS.find(m => m[0] === 'World');
  gp[1].push({label: 'Blocks', run: blocksList});
}

// ---------- ?blocksdemo: the page's own stand-in for the routes (to try the panel; never used otherwise) ----------
function bkDemo(method, path, body){
  const D = bkDemo;
  if (!D.cat){
    const T = (n, k) => [n, k];
    D.cat = {events: [
      ['used', 'used', 1], ['walkin', 'walked into', 1], ['walkout', 'walked out of', 1], ['loaded', 'loaded', 0], ['hit', 'hit', 1],
      ['opened', 'opened', 1], ['read', 'read', 0], ['pickedup', 'picked up', 1], ['death', 'death', 1], ['timer', 'timer (seconds)', 0]]
      .map(([name, label, who]) => ({name, label, hosts: ['ref', 'actor', 'alias', 'effect'], who: !!who, trigger: name.startsWith('walk')})),
      checks: [['stagedone', 'stage done', [T('quest', 'form:Quest'), T('stage', 'int')]], ['global', 'global', [T('glob', 'form:GlobalVariable'), T('cmp', 'cmp'), T('n', 'float')]],
        ['items', 'item count', [T('who', 'thing'), T('item', 'form:Form'), T('cmp', 'cmp'), T('n', 'float')]], ['level', 'level', [T('who', 'actor'), T('cmp', 'cmp'), T('n', 'float')]],
        ['dead', 'dead', [T('who', 'actor')]], ['chance', 'chance (%)', [T('n', 'float')]]].map(([name, label, fields]) => ({name, label, fields})),
      ops: [['stage', 'stage', [T('quest', 'form:Quest'), T('stage', 'int')]], ['unlock', 'unlock', [T('thing', 'thing')]], ['open', 'open', [T('thing', 'thing')]],
        ['note', 'message', [T('text', 'text')]], ['globadd', 'global add', [T('glob', 'form:GlobalVariable'), T('n', 'float')]],
        ['sound', 'sound', [T('sound', 'form:Sound'), T('at', 'thing')]], ['enable', 'enable', [T('thing', 'thing'), T('fade', 'bool')]],
        ['use', 'use', [T('thing', 'thing')]], ['wait', 'wait', [T('secs', 'float')]], ['give', 'give', [T('who', 'thing'), T('item', 'form:Form'), T('n', 'int')]]]
        .map(([name, label, fields]) => ({name, label, fields})),
      who: [['player', 'the player'], ['anyone', 'anyone'], ['allies', 'the player and followers'], ['notplayer', 'anyone but the player'], ['person', 'a person'], ['faction', 'a faction']],
      often: ['every', 'once', 'times'], cmp: ['==', '!=', '>', '>=', '<', '<='], types: {Quest: ['QUST'], GlobalVariable: ['GLOB'], Sound: ['SOUN'], Message: ['MESG'], Form: ['MISC', 'WEAP']}};
    const R = k => ({t: 'ref', k}), V = 'Demo.esp:000D01';
    D.state = {key: 'Demo.esp:000801', host: 'ref', label: 'Mouth of the vault · MyVaultMouth', engine: 'skyforge', compiler: true,
      labels: {[V]: 'Vault Door', 'Demo.esp:000Q01': 'MyVaultQuest', 'Demo.esp:000G01': 'MyVaultTries', 'Demo.esp:000M01': 'MyVaultMouthMsg',
        'Demo.esp:000M01#0': 'Speak the word', 'Demo.esp:000M01#1': 'Force it', 'Demo.esp:000M01#2': 'Leave', 'Skyrim.esm:0B1F7A': 'AMBRumbleShake'},
      stack: {v: 1, events: [{when: 'used', who: {k: 'player'}, often: {k: 'every', after: '', single: true}, do: [
        {op: 'menu', msg: 'Demo.esp:000M01', choices: [
          [{op: 'if', checks: [{k: 'stagedone', quest: 'Demo.esp:000Q01', stage: 10}], do: [
            {op: 'if', checks: [{k: 'global', glob: 'Demo.esp:000G01', cmp: '<', n: 3}], do: [
              {op: 'unlock', thing: R(V)}, {op: 'open', thing: R(V)}, {op: 'stage', quest: 'Demo.esp:000Q01', stage: 20}],
              else: [{op: 'note', text: 'Too many wrong words.'}]}],
            else: [{op: 'note', text: 'You don\'t know the word.'}, {op: 'globadd', glob: 'Demo.esp:000G01', n: 1},
              {op: 'if', checks: [{k: 'global', glob: 'Demo.esp:000G01', cmp: '>=', n: 3}], do: [
                {op: 'sound', sound: 'Skyrim.esm:0B1F7A', at: {t: 'self'}}, {op: 'note', text: 'Dust falls from the ceiling.'}]}]}],
          [{op: 'if', checks: [{k: 'level', who: {t: 'player'}, cmp: '>=', n: 20}], do: [{op: 'unlock', thing: R(V)}, {op: 'open', thing: R(V)}],
            else: [{op: 'note', text: 'It won\'t give.'}]}],
          []]}]}]}};
  }
  const answer = st => Object.assign({}, st, {layer: 'blocks', game_script: '', problems: bkDemoProblems(st.stack),
    code: 'Scriptname SF_Demo_MyVaultMouth extends ObjectReference\n; (demo: the server writes the real Papyrus here)\n', edits: null});
  return new Promise(res => setTimeout(() => {
    if (path === '/api/blocks/catalogue') return res(JSON.parse(JSON.stringify(D.cat)));
    if (path === '/api/blocks/list') return res({things: [{key: D.state.key, label: D.state.label, host: 'ref', layer: 'blocks', events: ['used'], where: 'MyVault'}]});
    if (method === 'POST' && path === '/api/blocks/remove'){ D.state.stack = null; return res(answer(D.state)); }
    if (path === '/api/blocks/reusables') return res({reusables: D.state.stack && D.state.stack.reusable ? [{name: D.state.stack.reusable.name, things: [D.state.key], blanks: D.state.stack.reusable.blanks, fills: D.state.stack.fills, stack: D.state.stack}] : []});
    if (method === 'POST' && path === '/api/blocks/reusable'){ D.state.stack.reusable = {name: body.name, blanks: []}; D.state.stack.fills = {}; return res(answer(D.state)); }
    if (method === 'POST' && path === '/api/blocks/attach') return res(answer(D.state));
    if (method === 'POST'){ D.state.stack = body.stack; D.state.engine = body.engine; return res(answer(D.state)); }
    res(answer(JSON.parse(JSON.stringify(D.state))));
  }, 120));
}
function bkDemoProblems(st){
  const out = [];
  const walk = (list, p) => (list || []).forEach((b, j) => {
    const q = p + '.' + j;
    for (const [n, k] of ((BK.cat && BK.cat.op[b.op]) || {fields: []}).fields)
      if ((k.startsWith('form:') && !b[n]) || ((k === 'thing' || k === 'actor') && b[n] && b[n].t === 'ref' && !b[n].k)) out.push({where: q, text: 'Pick the ' + bkWord(n) + '.'});
    if (b.op === 'if'){ walk(b.do, q + 'd'); walk(b.else, q + 'e'); }
    if (b.op === 'menu') (b.choices || []).forEach((c, k) => walk(c, q + 'c' + k));
  });
  ((st || {}).events || []).forEach((ev, i) => walk(ev.do, 'e' + i));
  return out;
}
if (BK_DEMO) addEventListener('load', () => setTimeout(() => blocksOpen('Demo.esp:000801'), 1200));

// (Undo / Redo, Save and a load change what a thing's blocks are: the open panel reads them again. After a load the
// thing may not be there at all: then the panel says so rather than showing blocks that no longer exist)
if (!BK_DEMO){
  const bkReread = async () => {
    if (!BK.key || BK.view !== 'stack' || !DOCK.panels.blocks || DOCK.layout.closed.includes('blocks')) return;
    try { bkTake(await bkGet('/api/blocks?key=' + encodeURIComponent(BK.key)), true); bkDraw(); }
    catch (e) { bkBox.innerHTML = `<div class="bk-empty">${esc(e.message || e)}</div>`; }
  };
  const _undoRedo = undoRedo;
  undoRedo = async (...a) => { const r = await _undoRedo(...a); await bkReread(); return r; };
  const _afterLoad = afterLoad;
  afterLoad = async (...a) => { const r = await _afterLoad(...a); await bkReread(); return r; };
  for (const n of ['save', 'saveAs']){
    const f = window[n]; if (typeof f !== 'function') continue;
    window[n] = async function(){ const r = await f.apply(this, arguments); await bkReread(); return r; };
  }
}

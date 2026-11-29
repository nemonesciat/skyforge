// ---------- the character sheet: everything about a person, in a window over the view (after MWWS's person card) ----------
// Right-click someone › Character sheet (or the Object Window's right-click on a character, or double-click one in the
// view). Tabs: Details, Looks, Stats, Gear (outfit with what's in it, inventory), Factions, Magic, Behaviour, Talk,
// Keywords. Every field changes where it stands (records.js recordPlain on the character's base record: one Undo a
// change, an override in your plugin at Save); every link (race, class, voice, outfit, items, spells…) has a search box.
// The window drags by its title, resizes from its corner and remembers where it was.
const CS = {el: null, key: null, ref: null, tab: localStorage.getItem('skyforge-cs-tab') || 'details'};
const CS_TABS = [
  ['details', 'Details', 'person', ['FULL', 'SHRT', 'RNAM', 'CNAM', 'VTCK', 'ACBS.flags', 'ACBS.level', 'ACBS.minlevel', 'ACBS.maxlevel', 'TPLT', 'ACBS.uses', 'CRIF', 'ZNAM', 'INAM']],
  ['looks', 'Looks', 'eye', ['RNAM', 'HCLF', 'NAM6', 'NAM7', 'WNAM']],
  ['stats', 'Stats', 'star', ['ACBS.health', 'ACBS.magicka', 'ACBS.stamina', 'ACBS.speed', 'DNAM']],
  ['gear', 'Gear', 'cube', ['DOFT', 'SOFT', 'CNTO']],
  ['factions', 'Factions', 'layers', ['SNAM', 'CRIF']],
  ['magic', 'Magic', 'star', ['SPLO', 'PRKR']],
  ['ai', 'Behaviour', 'info', ['AIDT', 'PKID']],
  ['talk', 'Talk', 'person', null],
  ['keywords', 'Keywords', 'record', ['KWDA']],
];

function csPlace(){
  const p = JSON.parse(localStorage.getItem('skyforge-cs-at') || 'null');
  const w = Math.min(760, innerWidth - 40), h = Math.min(620, innerHeight - 120);
  const at = p && p.x < innerWidth - 120 && p.y < innerHeight - 80 ? p : {x: Math.round((innerWidth - w) / 2), y: 90, w, h};
  Object.assign(CS.el.style, {left: at.x + 'px', top: at.y + 'px', width: (at.w || w) + 'px', height: (at.h || h) + 'px'});
}
function csSave(){
  const r = CS.el.getBoundingClientRect();
  localStorage.setItem('skyforge-cs-at', JSON.stringify({x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height)}));
}

// key: a placed person (a reference) or a character record (NPC_)
async function characterSheet(key){
  let ref = null, base = key;
  if (!/^\+R/.test(key)){
    const c = await get('/api/card?key=' + encodeURIComponent(key)).catch(() => null);
    if (c && c.base && c.type !== 'NPC_'){ ref = key; base = c.base.key; CS.card = c; }
    else CS.card = c;
  }
  const rec = await get('/api/record?key=' + encodeURIComponent(base)).catch(e => ({error: e.message}));
  if (rec.error || rec.type !== 'NPC_') return fail(rec.error || 'That isn\'t a character');
  CS.key = base; CS.ref = ref; CS.rec = rec;
  if (!CS.el){
    CS.el = document.createElement('div');
    CS.el.className = 'csheet';
    document.body.appendChild(CS.el);
    csPlace();
    new ResizeObserver(() => CS.el && CS.el.isConnected && csSave()).observe(CS.el);
  }
  csDraw();
}

function csClose(){ if (CS.el){ csSave(); CS.el.remove(); CS.el = null; } }

function csDraw(){
  const r = CS.rec, b = (CS.card && CS.card.base) || {};
  const sub = [b.race && (b.race.name || b.race.edid), b.class && (b.class.name || b.class.edid),
               b.level !== undefined ? 'level ' + b.level : null, CS.ref ? S.openName : null].filter(Boolean).map(esc).join(' · ');
  const uses = (r.plain.find(f => f.path === 'ACBS.uses') || {}).value || 0;
  const tpl = (r.plain.find(f => f.path === 'TPLT') || {}).value;
  CS.el.innerHTML = `<div class="cs-h">${icon('person')}<b>${esc(r.name || r.edid)}</b><span>${sub}</span>` +
    `<button class="ib" data-a="rec" title="The whole record in the Record panel">${icon('record')}</button>` +
    (CS.ref ? `<button class="ib" data-a="focus" title="Look at them (F)">${icon('focus')}</button>` : '') +
    `<button class="ib" data-a="x" title="Close (Esc)">${icon('x')}</button></div>` +
    `<div class="cs-tabs">${CS_TABS.map(([id, label, ico]) => `<button class="cs-tab${CS.tab === id ? ' on' : ''}" data-t="${id}">${icon(ico)}<span>${label}</span></button>`).join('')}</div>` +
    (tpl && uses ? `<div class="cs-note">${icon('info')}Some of this comes from its template (${esc(tpl)}): the parts ticked under "From its template" in Details.</div>` : '') +
    `<div class="cs-b"></div>`;
  CS.el.querySelector('.cs-h').onpointerdown = e => {
    if (e.target.closest('button')) return;
    const r0 = CS.el.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => { CS.el.style.left = Math.max(0, Math.min(innerWidth - 80, r0.left + ev.clientX - x0)) + 'px'; CS.el.style.top = Math.max(0, Math.min(innerHeight - 40, r0.top + ev.clientY - y0)) + 'px'; };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); csSave(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  };
  for (const btn of CS.el.querySelectorAll('[data-a]')) btn.onclick = () => {
    const a = btn.dataset.a;
    if (a === 'x') return csClose();
    if (a === 'rec'){ openPanel('record'); return showRecord(CS.key); }
    if (a === 'focus' && W.byKey.has(CS.ref)){ select([CS.ref]); focusSel(); }
  };
  for (const t of CS.el.querySelectorAll('.cs-tab')) t.onclick = () => { CS.tab = t.dataset.t; localStorage.setItem('skyforge-cs-tab', CS.tab); csDraw(); };
  csTab(CS.el.querySelector('.cs-b'));
}

async function csTab(box){
  const tab = CS_TABS.find(t => t[0] === CS.tab) || CS_TABS[0];
  if (tab[0] === 'talk'){
    if (!CS.ref){ box.innerHTML = '<div class="empty-note">Open the sheet from someone placed in the world to see what they say.</div>'; return; }
    box.innerHTML = '';
    return dialogueCard(CS.ref, false, box);
  }
  const part = document.createElement('div');
  box.appendChild(part);
  // (one record shared by every tab: a change made in one shows in all; the title bar follows the name)
  const r = Object.assign(CS.rec, {only: tab[3], bare: true});
  recordPlain(part, r);
  const redraw = () => { const h = CS.el && CS.el.querySelector('.cs-h b'); if (h) h.textContent = (CS.rec.plain.find(f => f.path === 'FULL') || {}).value || CS.rec.edid; };
  part.addEventListener('change', () => setTimeout(redraw, 400));
  if (tab[0] === 'looks')
    box.insertAdjacentHTML('beforeend', `<p class="note">The face in the game is a baked FaceGen head made for the race and sex: change either and it looks wrong until it's made again (Skyforge does that at Save once FaceGen export lands).</p>`);
  if (tab[0] === 'gear'){
    // (what the outfit puts on them: its own list, changed where it stands too)
    const doft = (CS.rec.plain.find(f => f.path === 'DOFT') || {}).value;
    if (doft){
      const o = await get('/api/record?key=' + encodeURIComponent(doft)).catch(() => null);
      if (o && o.plain){
        const head = document.createElement('div');
        head.className = 'cs-sub';
        head.innerHTML = `${icon('cube')}What the outfit <a data-go="${esc(doft)}">${esc(o.name || o.edid)}</a> puts on them`;
        head.querySelector('a').onclick = () => { openPanel('record'); showRecord(doft); };
        box.appendChild(head);
        const ob = document.createElement('div');
        box.appendChild(ob);
        recordPlain(ob, Object.assign(o, {only: ['INAM'], bare: true}));
      }
    }
  }
}

{
  // right-click a person › Character sheet: this window (it used to bring the Record panel forward)
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    const at = E.findIndex(x => x.label === 'Character sheet');
    if (one && (one.actor || one.type === 'NPC_')){
      const it = {label: 'Character sheet', icon: 'person', quick: true, run: () => characterSheet(one.key)};
      if (at >= 0) E[at] = it; else E.unshift(it);
    }
    return E;
  };
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && CS.el && !document.querySelector('.dlg-back') && !document.querySelector('.pick-pop') && CS.el.contains(document.activeElement)) csClose();
  });
  // (another record opened elsewhere: the sheet stays as it is; after Undo or Redo it reads its record again)
  const _undo = undoRedo;
  undoRedo = async which => { await _undo(which); if (CS.el && CS.key) characterSheet(CS.ref || CS.key); };
}
{
  // the Object Window's right-click on a character record: its sheet too
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (S.kind === 'NPC_') E.splice(1, 0, {label: 'Character sheet', icon: 'person', quick: true, run: () => characterSheet(key)});
    return E;
  };
}

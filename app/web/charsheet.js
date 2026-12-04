// ---------- the character sheet: everything about a person, in a window over the view (after MWWS's person card) ----------
// Right-click someone › Character sheet (or the Object Window's right-click on a character, or double-click one in the
// view). Tabs: Details, Looks, Stats, Gear (outfit with what's in it, inventory), Factions, Magic, Behaviour, Animations (looks.js), Talk,
// Keywords. Every field changes where it stands (records.js recordPlain on the character's base record: one Undo a
// change, an override in your plugin at Save); every link (race, class, voice, outfit, items, spells…) has a search box.
// The window drags by its title, resizes from its corner and remembers where it was.
// The same window is a race's sheet (Details, Body, Stats, Skills, Abilities, Looks, Head, Animations, Keywords), a perk's and
// an AI package's (Details, Schedule, Where, Procedure, Only when): SHEETS by
// record type; a link to a record that has a sheet opens it in the window (Alt+← goes back).
const CS = {el: null, key: null, ref: null, tab: {}, back: [], fwd: []};
try { CS.tab = JSON.parse(localStorage.getItem('skyforge-cs-tabs') || '{}'); } catch (e) {}
const SKILL_PATHS = [0, 1, 2, 3, 4, 5, 6].flatMap(k => ['DATA.skill' + k, 'DATA.boost' + k]);
const SHEETS = {};
const CS_DRAW = {};      // (tabs drawn by other files (paths null): relations.js, skilltree.js: fn(box))
SHEETS.RACE = [
  ['details', 'Details', 'person', ['FULL', 'DESC', 'DATA.flags', 'DATA.size']],
  ['body', 'Body', 'eye', ['DATA.mheight', 'DATA.fheight', 'DATA.mweight', 'DATA.fweight', 'DATA.mass', 'WNAM', 'GNAM', 'NAM4', 'NAM5', 'NAM7', 'ONAM', 'LNAM', 'UNES', 'NAM8', 'RNAM', 'ANAM', 'NAM3', 'QNAM']],
  ['moves', 'Movement', 'play', ['WKMV', 'RNMV', 'SWMV', 'FLMV', 'SNMV', 'SPMV']],
  ['stats', 'Stats', 'star', ['DATA.health', 'DATA.magicka', 'DATA.stamina', 'DATA.hregen', 'DATA.mregen', 'DATA.sregen', 'DATA.carry', 'DATA.unarmed', 'DATA.reach']],
  ['skills', 'Skills', 'star', SKILL_PATHS],
  ['abilities', 'Abilities', 'star', ['SPLO']],
  ['looks', 'Voices and hair', 'person', ['VTCK', 'HCLF']],
  ['head', 'Head', 'eye', ['NAM0']],
  ['anims', 'Animations', 'play', null],
  ['attacks', 'Attacks', 'turn', ['ATKD']],
  ['biped', 'Biped slots', 'person', ['NAME']],
  ['keywords', 'Keywords', 'record', ['KWDA']],
];
SHEETS.PERK = [
  ['details', 'Details', 'star', ['FULL', 'DESC', 'DATA', 'NNAM']],
  ['effects', 'Effects', 'layers', ['PRKE']],
  ['conds', 'Only when', 'info', ['CTDA']],
];
SHEETS.PACK = [
  ['details', 'Details', 'record', ['QNAM', 'PKCU', 'PKDT', 'CNAM']],
  ['schedule', 'Schedule', 'info', ['PSDT']],
  ['where', 'Where', 'pin', ['ANAM']],
  ['procedure', 'Procedure', 'layers', ['PRCB']],
  ['conds', 'Only when', 'info', ['CTDA']],
];
SHEETS.AVIF = [
  ['details', 'Details', 'star', ['FULL', 'DESC', 'ANAM', 'AVSK']],
  ['tree', 'Skill tree', 'layers', null],
];
const CS_TABS = SHEETS.NPC_ = [
  ['details', 'Details', 'person', ['FULL', 'SHRT', 'RNAM', 'CNAM', 'VTCK', 'ACBS.flags', 'ACBS.level', 'ACBS.minlevel', 'ACBS.maxlevel', 'TPLT', 'ACBS.uses', 'CRIF', 'ZNAM', 'INAM']],
  ['looks', 'Looks', 'eye', ['RNAM', 'PNAM', 'HCLF', 'FTST', 'NAM6', 'NAM7', 'WNAM', 'NAM9']],
  ['stats', 'Stats', 'star', ['ACBS.health', 'ACBS.magicka', 'ACBS.stamina', 'ACBS.speed', 'DNAM']],
  ['gear', 'Gear', 'cube', ['DOFT', 'SOFT', 'CNTO']],
  ['factions', 'Factions', 'layers', ['SNAM', 'CRIF']],
  ['relations', 'Relationships', 'person', null],
  ['magic', 'Magic', 'star', ['SPLO', 'PRKR']],
  ['ai', 'Behaviour', 'info', ['AIDT', 'PKID']],
  ['anims', 'Animations', 'play', null],
  ['attacks', 'Attacks', 'turn', ['ATKR', 'ATKD']],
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

function csBack(){ if (CS.back.length) return characterSheet(CS.back.pop(), 'back'); }
function csFwd(){ if (CS.fwd.length) return characterSheet(CS.fwd.pop(), 'fwd'); }
// Alt+← / Alt+→ while the mouse is over the sheet or you're in it. Taken before the Render Window's Alt+← (back to the
// last place), which had it when the keyboard wasn't inside the sheet (a tester, 2 Dec 2026).
addEventListener('keydown', e => {
  if (!e.altKey || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') || !CS.el || !CS.el.isConnected) return;
  if (!(CS.el.matches(':hover') || CS.el.contains(document.activeElement))) return;
  e.preventDefault(); e.stopImmediatePropagation();
  e.key === 'ArrowLeft' ? csBack() : csFwd();
}, true);

// key: a placed person (a reference), a character record (NPC_), a race, a perk… (from: keep the one shown now, for Back)
async function characterSheet(key, from){
  let ref = null, base = key;
  if (!/^\+R/.test(key)){
    const c = await get('/api/card?key=' + encodeURIComponent(key)).catch(() => null);
    if (c && c.base && c.type !== c.base.type && (c.type === 'ACHR' || c.type === 'REFR')){ ref = key; base = c.base.key; CS.card = c; }
    else CS.card = c;
  }
  const rec = await get('/api/record?key=' + encodeURIComponent(base)).catch(e => ({error: e.message}));
  if (rec.error || !SHEETS[rec.type] || !rec.plain) return fail(rec.error || 'That has no sheet yet');
  // (Back and Forward as a browser's: going back puts the one shown on Forward; a link clears Forward; opened afresh,
  // both start empty. Before 2 Dec 2026 Back pushed the one shown onto Back again, so it bounced between two.)
  const now = CS.ref || CS.key;
  if (!from){ CS.back = []; CS.fwd = []; }
  else if (CS.key && CS.key !== base){
    if (from === 'back') CS.fwd.push(now);
    else { CS.back.push(now); if (from !== 'fwd') CS.fwd = []; }
  }
  CS.key = base; CS.ref = ref; CS.rec = rec;
  if (!CS.el){
    CS.el = document.createElement('div');
    CS.el.className = 'csheet';
    if (CS.docked) csHold().appendChild(CS.el), CS.el.classList.add('cs-docked');
    else { document.body.appendChild(CS.el); csPlace(); }
    new ResizeObserver(() => CS.el && CS.el.isConnected && !CS.docked && csSave()).observe(CS.el);
  }
  if (CS.docked) csShowDocked();
  csDraw();
}

function csClose(){
  if (!CS.el) return;
  if (CS.docked) closePanel('sheet'); else csSave();
  CS.el.remove(); CS.el = null;
}

// (docked: the sheet is a panel of the docks, 'Sheet', tabbed, floated or closed like any other; undocked: its own
// window over the view. Remembered. The owner, 29 Nov 2026: windows move, close, dock and resize)
CS.docked = localStorage.getItem('skyforge-cs-docked') === '1';
function csHold(){
  if (!DOCK.panels.sheet){
    const hold = document.createElement('div');
    hold.className = 'cs-hold';
    panel('sheet', 'Sheet', 'person', hold);
  }
  return DOCK.panels.sheet.el.querySelector('.cs-hold');
}
function csShowDocked(){
  const L = DOCK.layout;
  if (!sideOf('sheet') && !L.float.sheet) dockPanel('sheet', 'right');
  openPanel('sheet');
}
function csDock(on){
  CS.docked = !!on;
  localStorage.setItem('skyforge-cs-docked', on ? '1' : '0');
  if (!CS.el) return;
  if (on){
    csSave();
    CS.el.classList.add('cs-docked');
    CS.el.style.cssText = '';
    csHold().appendChild(CS.el);
    csShowDocked();
  } else {
    CS.el.classList.remove('cs-docked');
    document.body.appendChild(CS.el);
    csPlace();
    if (DOCK.panels.sheet) closePanel('sheet');
  }
  csDraw();
}

function csDraw(){
  const r = CS.rec, b = (CS.card && CS.card.base) || {}, tabs = SHEETS[r.type];
  const kind = typeof otLabel === 'function' ? otLabel(r.type).name : r.type;
  const sub = (r.type === 'NPC_' ? [b.race && (b.race.name || b.race.edid), b.class && (b.class.name || b.class.edid),
               b.level !== undefined ? 'level ' + b.level : null, CS.ref ? S.openName : null] : [kind, r.edid]).filter(Boolean).map(esc).join(' · ');
  if (!tabs.some(t => t[0] === CS.tab[r.type])) CS.tab[r.type] = tabs[0][0];
  const tab = CS.tab[r.type];
  const uses = (r.plain.find(f => f.path === 'ACBS.uses') || {}).value || 0;
  const tpl = (r.plain.find(f => f.path === 'TPLT') || {}).value;
  CS.el.innerHTML = `<div class="cs-h">${CS.back.length || CS.fwd.length ? `<button class="ib" data-a="back" title="Back (Alt+←)"${CS.back.length ? '' : ' disabled'}>${icon('left')}</button><button class="ib" data-a="fwd" title="Forward (Alt+→)"${CS.fwd.length ? '' : ' disabled'}>${icon('chev')}</button>` : ''}${icon(r.type === 'NPC_' ? 'person' : 'record')}<b>${esc(r.name || r.edid)}</b><span>${sub}</span>` +
    `<button class="ib" data-a="rec" title="The whole record in the Record panel">${icon('record')}</button>` +
    `<button class="ib" data-a="dock" title="${CS.docked ? 'Undock: a window of its own over the view' : 'Dock: into the right dock, as a panel'}">${icon(CS.docked ? 'full' : 'layers')}</button>` +
    (CS.ref ? `<button class="ib" data-a="focus" title="Look at them (F)">${icon('focus')}</button>` : '') +
    `<button class="ib" data-a="x" title="Close (Esc)">${icon('x')}</button></div>` +
    `<div class="cs-tabs">${tabs.map(([id, label, ico]) => `<button class="cs-tab${tab === id ? ' on' : ''}" data-t="${id}" title="${label}">${icon(ico)}<span>${label}</span></button>`).join('')}</div>` +
    (tpl && uses ? `<div class="cs-note">${icon('info')}Some of this comes from its template (${esc(tpl)}): the parts ticked under "From its template" in Details.</div>` : '') +
    `<div class="cs-b"></div>`;
  CS.el.querySelector('.cs-h').onpointerdown = e => {
    if (e.target.closest('button') || CS.docked) return;
    const r0 = CS.el.getBoundingClientRect(), x0 = e.clientX, y0 = e.clientY;
    const mv = ev => { CS.el.style.left = Math.max(0, Math.min(innerWidth - 80, r0.left + ev.clientX - x0)) + 'px'; CS.el.style.top = Math.max(0, Math.min(innerHeight - 40, r0.top + ev.clientY - y0)) + 'px'; };
    const up = () => { removeEventListener('pointermove', mv); removeEventListener('pointerup', up); csSave(); };
    addEventListener('pointermove', mv); addEventListener('pointerup', up);
  };
  for (const btn of CS.el.querySelectorAll('[data-a]')) btn.onclick = () => {
    const a = btn.dataset.a;
    if (a === 'x') return csClose();
    if (a === 'dock') return csDock(!CS.docked);
    if (a === 'back') return csBack();
    if (a === 'fwd') return csFwd();
    if (a === 'rec'){ openPanel('record'); return showRecord(CS.key); }
    if (a === 'focus' && W.byKey.has(CS.ref)){ select([CS.ref]); focusSel(); }
  };
  for (const t of CS.el.querySelectorAll('.cs-tab')) t.onclick = () => { CS.tab[r.type] = t.dataset.t; localStorage.setItem('skyforge-cs-tabs', JSON.stringify(CS.tab)); csDraw(); };
  csTab(CS.el.querySelector('.cs-b'));
}

async function csTab(box){
  const tabs = SHEETS[CS.rec.type], tab = tabs.find(t => t[0] === CS.tab[CS.rec.type]) || tabs[0];
  // (a link to a record with a sheet of its own (a race from a character, a perk) opens it here; others the Record panel)
  box.addEventListener('click', async e => {
    const a = e.target.closest('[data-go]');
    if (!a || !a.dataset.go) return;
    e.preventDefault(); e.stopPropagation();
    const k = a.dataset.go, t = await get('/api/record?key=' + encodeURIComponent(k)).catch(() => null);
    if (t && SHEETS[t.type] && t.plain) characterSheet(k, 'link'); else { openPanel('record'); showRecord(k); }
  }, true);
  if (!tab[3] && CS_DRAW[tab[0]]){ box.innerHTML = ''; return CS_DRAW[tab[0]](box); }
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
  if (tab[0] === 'looks' && CS.rec.type === 'NPC_'){
    await csHeadParts(box);       // (racehead.js)
    box.insertAdjacentHTML('beforeend', `<p class="note" title="Save makes the head mesh (race, sex, head parts, face shape sliders and presets, hair colour, scars' skin colour) and the face tint (skin colour and tint layers). Not remade: normals after reshaping, the race's morph presets, characters that take their looks from a template.">The face in the game is a baked FaceGen head: Save makes it again for every character whose looks changed. The Render Window shows the game's head until then, with the hair colour as it stands.</p>`);
  }
  if (tab[0] === 'gear' && CS.rec.type === 'NPC_'){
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
  undoRedo = async which => {
    await _undo(which);
    if (CS.el && CS.key){ if (CS.rec && CS.rec.type === 'NPC_' && typeof redrawActors === 'function') redrawActors(CS.key); characterSheet(CS.ref || CS.key, 'same'); }
  };
}
{
  // the Object Window's right-click on a character record: its sheet too
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    if (SHEETS[S.kind]) E.splice(1, 0, {label: S.kind === 'NPC_' ? 'Character sheet' : (otLabel(S.kind).name || S.kind) + ' sheet', icon: S.kind === 'NPC_' ? 'person' : 'record', quick: true, run: () => characterSheet(key)});
    return E;
  };
}

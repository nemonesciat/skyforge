// ---------- the Groups tab: every group by name, its pieces, take some out (a tester, 30 Nov 2026: "once we group
// multiple objects it will register to [a] Group Tab ... rename it, e.g. WhiterunHouse01, and it has [the] list of
// objects ... so I could un-select some of the objects that I don't need") ----------
// Groups are handling.js's (Ctrl+G, kept in this browser for the active file: groupsAll / groupsKey); a group may now
// carry a name. A row: the name (click selects the whole group, double-click renames), how many, and a fold showing
// its pieces: a click selects that one piece, its × takes it out of the group (a group left with one piece ends).
// Ungroup takes the group away; the pieces stay where they are.
const grBox = document.createElement('div');
grBox.className = 'grp-pane';
panel('groups', 'Groups', 'layers', grBox, [['refresh', 'Read again', () => grDraw()]]);
if (!['left', 'right'].some(s => DOCK.layout[s].panels.includes('groups')) && !DOCK.layout.float.groups &&
    !DOCK.layout.closed.includes('groups')) DOCK.layout.right.panels.push('groups');
const GR = {open: new Set()};

function grSave(all){ localStorage.setItem(groupsKey(), JSON.stringify(all)); grHidden(); grDraw(); }
// (a group hidden from its row's eye: its own hiding, apart from H / Shift+H, so showing everything hidden doesn't bring
// it back and it comes back when its eye is clicked again; a tester, 8 Dec 2026)
const GRHIDE = {keys: new Set()};
function grHidden(){
  const was = GRHIDE.keys, now = new Set(groupsAll().filter(g => g.hidden).flatMap(g => g.keys));
  if (now.size === was.size && [...now].every(k => was.has(k))) return;
  GRHIDE.keys = now;
  restyle();
}
function grName(g, n){ return g.name || 'Group ' + (n + 1); }
function grThing(k){ const g = W.byKey && W.byKey.get(k); return g && g.userData.thing; }

function grDraw(){
  grHidden();
  const all = groupsAll();
  const sel = new Set((W.sel || []).map(g => g.userData.thing.key));
  if (!all.length){
    grBox.innerHTML = `<div class="empty-note">No groups yet. Select two or more things and press <b>Ctrl+G</b> (or right-click › Transform › Group): a click on one then selects them all, and they're listed here.</div>`;
    return;
  }
  grBox.innerHTML = all.map((g, n) => {
    const here = g.keys.filter(k => grThing(k)).length;
    const open = GR.open.has(n);
    const picked = g.keys.length && g.keys.every(k => sel.has(k));
    return `<div class="grp-g${picked ? ' on' : ''}${g.hidden ? ' grp-off' : ''}" data-n="${n}">` +
      `<div class="grp-h"><button class="ib grp-f" data-fold="${n}" title="${open ? 'Fold' : 'Show its pieces'}">${icon(open ? 'down' : 'chev')}</button>` +
      `<span class="grp-name" data-sel="${n}" title="Click: select the group · double-click: rename">${esc(grName(g, n))}</span>` +
      `<em class="grp-c" title="${here < g.keys.length ? (g.keys.length - here) + ' of them in another place' : 'pieces'}">${here < g.keys.length ? here + '/' : ''}${g.keys.length}</em>` +
      `<button class="ib" data-hide="${n}" title="${g.hidden ? 'Hidden: click to show the group again' : 'Hide the group (apart from H and Shift+H: it stays hidden until shown here)'}">${icon(g.hidden ? 'eyeoff' : 'eye')}</button>` +
      `<button class="ib" data-ren="${n}" title="Rename">${icon('record')}</button>` +
      `<button class="ib" data-ungroup="${n}" title="Ungroup (the pieces stay where they are)">${icon('x')}</button></div>` +
      (open ? `<div class="grp-m">${g.keys.map(k => {
        const t = grThing(k);
        return `<div class="grp-r${sel.has(k) ? ' on' : ''}" data-key="${esc(k)}" title="${esc(k)}">` +
          `<span class="grp-rn">${esc(t ? (t.name || t.base || k) : k)}</span><em>${t ? esc(t.base || '') : 'in another place'}</em>` +
          `<button class="ib" data-out="${n}" data-k="${esc(k)}" title="Take it out of the group">${icon('x')}</button></div>`;
      }).join('')}</div>` : '') + `</div>`;
  }).join('');
}

grBox.onclick = e => {
  const t = e.target.closest('[data-fold],[data-sel],[data-hide],[data-ren],[data-ungroup],[data-out],.grp-r');
  if (!t) return;
  const all = groupsAll();
  if (t.dataset.fold !== undefined){ const n = +t.dataset.fold; GR.open.has(n) ? GR.open.delete(n) : GR.open.add(n); return grDraw(); }
  if (t.dataset.sel !== undefined){
    const keys = all[+t.dataset.sel].keys.filter(k => grThing(k));
    if (!keys.length) return toast('Its pieces are in another place: open it first');
    select(keys); focusSel(); return;
  }
  if (t.dataset.hide !== undefined){
    const g = all[+t.dataset.hide];
    g.hidden = !g.hidden;
    if (g.hidden && W.sel && W.sel.some(x => g.keys.includes(x.userData.thing.key))) select([]);
    grSave(all);
    return toast(grName(g, +t.dataset.hide) + (g.hidden ? ' hidden' : ' shown'), 'ok', 1500);
  }
  if (t.dataset.ren !== undefined) return grRename(+t.dataset.ren);
  if (t.dataset.ungroup !== undefined){
    const n = +t.dataset.ungroup, name = grName(all[n], n);
    all.splice(n, 1); GR.open.clear(); grSave(all);
    return toast('Ungrouped ' + name + ' (the pieces stay where they are)');
  }
  if (t.dataset.out !== undefined){
    e.stopPropagation();
    const n = +t.dataset.out, g = all[n];
    g.keys = g.keys.filter(k => k !== t.dataset.k);
    if (g.keys.length < 2){ all.splice(n, 1); GR.open.delete(n); toast(grName(g, n) + ' had one piece left: it is no longer a group'); }
    grSave(all);
    return;
  }
  if (t.classList.contains('grp-r')){
    const k = t.dataset.key;
    if (!grThing(k)) return toast('That piece is in another place');
    // (just this piece, not its group: a click in the Render Window would bring the rest along)
    // (selectOnly, not W.sel set by hand: that left the move/turn/scale handles on the whole group's middle, so the
    // piece couldn't be moved alone (a tester, 2 Dec 2026))
    selectOnly([k]);
    focusSel();                       // (the camera goes to it, as a Changes row does; a tester had to press F)
    if (typeof showRecord === 'function') showRecord(k, grThing(k));
  }
};
grBox.ondblclick = e => { const t = e.target.closest('[data-sel]'); if (t) grRename(+t.dataset.sel); };

async function grRename(n){
  const all = groupsAll(), g = all[n];
  if (!g) return;
  const name = await askText('Rename group', 'Name', grName(g, n));
  if (name === null || name === undefined) return;
  g.name = String(name).trim().slice(0, 80) || undefined;
  grSave(all);
}

{
  // (a new group gets a name at once, from what it's made of: "WRHouse01 and 11 more"; the tab follows every change)
  const _group = groupSel, _ungroup = ungroupSel;
  groupSel = (...a) => {
    const keys = (W.sel || []).map(g => g.userData.thing.key);
    const r = _group(...a);
    const all = groupsAll(), g = all.find(x => x.keys.length === keys.length && x.keys.every(k => keys.includes(k)));
    if (g && !g.name){
      const first = grThing(keys[0]);
      g.name = (first ? first.base || first.name : 'Group') + (keys.length > 1 ? ' and ' + (keys.length - 1) + ' more' : '');
      localStorage.setItem(groupsKey(), JSON.stringify(all));
    }
    grDraw();
    return r;
  };
  ungroupSel = (...a) => { const r = _ungroup(...a); grDraw(); return r; };
  const _sel = select;
  select = (...a) => { const r = _sel(...a); if (grBox.isConnected) grDraw(); return r; };
  if (typeof afterLoad === 'function'){ const _al = afterLoad; afterLoad = async (...a) => { const r = await _al(...a); grDraw(); return r; }; }
  addEventListener('load', () => setTimeout(grDraw, 0));
}

// (a hidden group's pieces aren't drawn or picked)
{
  const _vis = thingVisible;
  thingVisible = function(t){ return _vis(t) && !GRHIDE.keys.has(t.key); };
  const st = document.createElement('style');
  st.textContent = '.grp-g.grp-off .grp-name{opacity:.5;text-decoration:line-through}';
  document.head.appendChild(st);
  addEventListener('load', () => setTimeout(grHidden, 0));
}

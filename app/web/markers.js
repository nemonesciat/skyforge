// ---------- markers by kind (markers.py) ----------
// M still shows or hides every marker, as in the Creation Kit; View › Markers (and the toolbar button's right-click,
// and the view's right-click › Markers) also shows or hides each kind on its own: light bulbs, idle markers, dragon
// markers, trigger boxes… The kinds come from the server (/api/state marker_kinds); every placed marker carries its
// kind as t.mk. What's switched off is remembered (localStorage); a hidden kind can't be clicked in the view.
const MK = {
  off: (() => { try { return JSON.parse(localStorage.getItem('skyforge-marker-kinds')) || {}; } catch (e) { return {}; } })(),
};
W.show.mk = {};
for (const k of Object.keys(MK.off)) W.show.mk[k] = false;
const mkKinds = () => (S.state && S.state.marker_kinds) || [];
const mkLabel = id => (mkKinds().find(([k]) => k === id) || [id, 'Markers'])[1];
// ("Light bulbs" -> "light bulbs" in a sentence; XMarkers, COC and Civil War keep their capitals)
const mkLower = l => /^[A-Z]{2}|^Civil War/.test(l) ? l : l[0].toLowerCase() + l.slice(1);
function mkSave(){ localStorage.setItem('skyforge-marker-kinds', JSON.stringify(Object.fromEntries(Object.entries(W.show.mk).filter(([, v]) => v === false)))); }

// how many of each kind the open place has (things standing in it, not deleted ones)
function mkCounts(){
  const n = {};
  for (const g of W.byKey.values()){
    const t = g.userData.thing;
    if (t.mk && t.state !== 'removed') n[t.mk] = (n[t.mk] || 0) + 1;
  }
  return n;
}
function mkShown(id){ return W.show.mk[id] !== false; }
function mkSet(id, on, quiet){
  W.show.mk[id] = on; mkSave();
  if (on && !W.show.markers) setShow('markers', true); else restyle();
  syncToggles();
  if (!quiet) toast(mkLabel(id) + (on ? ' shown' : ' hidden'));
}
function mkEvery(){
  W.show.mk = {}; mkSave();
  if (!W.show.markers) setShow('markers', true); else restyle();
  syncToggles(); toast('Every kind of marker shown');
}
// (Select all / Deselect all, at the top of the list: a tester, 2 Dec 2026; "Every kind" at its foot was easy to miss)
function mkNone(){
  W.show.mk = Object.fromEntries(mkKinds().map(([id]) => [id, false])); mkSave();
  restyle(); syncToggles(); toast('Every kind of marker hidden');
}
// (one entry a kind; for the menu bar (checked: a function) or the right-click (checked: a value))
function mkItems(menu){
  const n = S.openCell ? mkCounts() : {};
  return mkKinds().map(([id, label]) => {
    const tip = n[id] ? n[id].toLocaleString() : '';
    return menu
      ? {label, key: tip, checked: () => mkShown(id), run: () => mkSet(id, !mkShown(id))}
      : {label, icon: 'marker', group: 'Markers', gicon: 'marker', key: tip, checked: mkShown(id), run: () => mkSet(id, !mkShown(id))};
  });
}
function mkMenu(){
  const anyOff = mkKinds().some(([id]) => !mkShown(id));
  return [{label: 'All', key: 'M', checked: () => !!W.show.markers, run: () => toggleShow('markers')},
    {label: 'Select all', run: mkEvery, off: () => !anyOff}, {label: 'Deselect all', run: mkNone, off: () => !mkKinds().some(([id]) => mkShown(id))},
    {sep: true}].concat(mkItems(true));
}

// View › Markers becomes the list of kinds (All = M, as before)
(() => {
  const view = MENUS.find(([n]) => n === 'View')[1];
  const i = view.findIndex(it => it.label === 'Markers');
  if (i >= 0) view[i] = {label: 'Markers', sub: mkMenu};
})();

// the toolbar button: click = all (M), right-click = by kind
(() => {
  const b = $('t-markers');
  b.title = 'Markers (M) · right-click: by kind';
  const open = at => {
    // (it stays open while ticking: each entry redraws the list where it was)
    const again = () => {
      const list = CM.el && CM.el.querySelector('.cm-list'), top = list ? list.scrollTop : 0;
      open(at);
      const now = CM.el && CM.el.querySelector('.cm-list');
      if (now) now.scrollTop = top;               // (scrolled where it was: the list is long)
    };
    const quick = mkItems(false).map(en => Object.assign(en, {quick: true, group: undefined, stay: true, reopen: again}));
    cmShow(at, [{label: 'All markers', icon: 'marker', quick: true, key: 'M', checked: !!W.show.markers, stay: true, reopen: again,
                 run: () => toggleShow('markers')},
                {label: 'Select all', icon: 'eye', quick: true, stay: true, reopen: again,
                 disabled: !mkKinds().some(([id]) => !mkShown(id)), run: mkEvery},
                {label: 'Deselect all', icon: 'eyeoff', quick: true, stay: true, reopen: again,
                 disabled: !mkKinds().some(([id]) => mkShown(id)), run: mkNone}]
      .concat(quick),
      {title: 'Markers'});
  };
  b.oncontextmenu = e => {
    e.preventDefault();
    open({clientX: e.clientX, clientY: e.clientY, preventDefault(){}, target: b});
  };
})();

// right-click in the view: Hide <kind> on a marker, and Markers › each kind
(() => {
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const g = key && W.byKey.get(key), t = g && g.userData.thing;
    if (t && t.mk) E.push({label: 'Hide ' + mkLower(mkLabel(t.mk)), icon: 'eyeoff', quick: true,
      hint: 'Hides every one of them; View › Markers brings them back', run: () => mkSet(t.mk, false)});
    E.push(...mkItems(false));
    E.push({label: 'Show every kind of marker', icon: 'eye', group: 'Markers', disabled: !mkKinds().some(([id]) => !mkShown(id)), run: mkEvery});
    E.push({label: 'Hide every kind of marker', icon: 'eyeoff', group: 'Markers', disabled: !mkKinds().some(([id]) => mkShown(id)), run: mkNone});
    return E;
  };
})();

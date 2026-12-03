// ---------- A person's right-click: Character sheet, then one Character › submenu (the owner, 30 Nov 2026: "having a
// whole 'merchant' entry of its own is poor design … it could easily go in the character sheet") ----------
// Face…, Dialogue, Companion… and Merchant… were each an entry of their own on a person's right-click (and Companion…
// fell to the bottom). Now they sit under Character ›, and each opens the character sheet on its tab (Face… its
// window, from the Looks tab too). The Merchant card is the sheet's Merchant tab. Loaded after every file that adds
// one of them, before menus.js.
CM_GROUP_ORDER.unshift('Character');
{
  const at = SHEETS.NPC_.findIndex(t => t[0] === 'companion');
  SHEETS.NPC_.splice(at >= 0 ? at + 1 : SHEETS.NPC_.length, 0, ['merchant', 'Merchant', 'coin', null]);
}
CS_DRAW.merchant = async box => {
  const inner = document.createElement('div');
  inner.className = 'cs-merch';
  box.appendChild(inner);
  // (the placed person when the sheet came from one: their chest goes under their feet)
  await merchantOpen(CS.ref || CS.key, inner);
};
const PERSON_TABS = {'Merchant…': 'merchant', 'Companion…': 'companion', 'Dialogue': 'talk'};
const PERSON_ENTRIES = ['Face…', 'Dialogue', 'Companion…', 'Merchant…'];
function personSheet(key, tab){
  CS.tab.NPC_ = tab;
  localStorage.setItem('skyforge-cs-tabs', JSON.stringify(CS.tab));
  characterSheet(key);
}
function personGroup(E, key){
  for (const en of E){
    if (!PERSON_ENTRIES.includes(en.label)) continue;
    en.group = 'Character'; en.gicon = 'person'; en.quick = false;
    if (PERSON_TABS[en.label] && key) en.run = () => personSheet(key, PERSON_TABS[en.label]);
  }
  // (in the order named)
  const mine = PERSON_ENTRIES.map(l => E.find(en => en.label === l && en.group === 'Character')).filter(Boolean);
  const rest = E.filter(en => !mine.includes(en));
  E.splice(0, E.length, ...rest, ...mine);
  return E;
}
// (Character › Merchant… for the person selected: the sheet's tab too, not a card of its own)
addEventListener('load', () => setTimeout(() => {
  // (wherever menus.js put it: the Character menu)
  const it = MENUS.map(m => m[1]).flat().find(x => x && x.label === 'Merchant…');
  if (it) it.run = () => {
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    if (one && (one.actor || one.type === 'NPC_')) return personSheet(one.key, 'merchant');
    const picked = typeof pickedRecord === 'function' ? pickedRecord() : null;
    if (picked && S.kind === 'NPC_') return personSheet(picked.key, 'merchant');
    toast('Select a person in the Render Window (or a character in the Object Window) first');
  };
}, 50));
{
  const _entries = viewEntries;
  viewEntries = (key, point) => {
    const E = _entries(key, point);
    const one = W.sel.length === 1 ? W.sel[0].userData.thing : null;
    return one && (one.actor || one.type === 'NPC_') ? personGroup(E, one.key) : E;
  };
  const _rec = recordEntries;
  recordEntries = (key, edid) => {
    const E = _rec(key, edid);
    return S.kind === 'NPC_' ? personGroup(E, key) : E;
  };
}

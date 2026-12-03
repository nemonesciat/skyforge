// ---------- Game settings (GMST): the game's tuning values, as the CK's Gameplay › Settings ----------
// Gameplay › Game settings. Every setting by its name, its value (whole number, decimal, text or true/false: the name's
// first letter says which, i f s b) and the game's own value beside it. A change is made where it stands: one Undo,
// an override in your plugin at Save. "Only changed" shows those that differ from the game's.
// (by subject, from the first word of the name, as the game's own names are grouped: fCombat…, fMagic…, iXP…;
// text settings (s…) are the words menus and messages show. The game files carry no descriptions: each name is
// spelt out in words under it instead)
const GM_GROUPS = [
  ['Combat', /^(Combat|Weapon|Damage|Block|Stagger|Armor|Shield|Power|Bow|Arrow|Projectile|Critical|Bash|Attack|Kill|Death|Blood|Explosion|Melee|Ranged|Hit|Dodge|Recoil|Iron|Gun|VATS)/],
  ['Magic', /^(Magic|Shout|Enchant|Soul|Spell|Ward|Dual|Absorb|Reflect|Resist|Summon|Dispel|Conc|Effect|Effects)/],
  ['Skills and levels', /^(XP|Skill|Level|PC|Player|Stats|Training|Perk|Legendary|Avoid|Exp)/],
  ['Stealth and crime', /^(Sneak|Crime|Lock|Lockpick|Pick|Detection|Bounty|Jail|Steal|Trespass|Assault|Murder|Arrest|Guard)/],
  ['Trade and items', /^(Barter|Repair|Constructible|Ingredient|Alchemy|Smith|Value|Gold|Vendor|Weight|Item|Inventory|Container|Book|Potion|Poison|Food|Key)/],
  ['People and AI', /^(AI|Sandbox|Favor|Follower|Relationship|Speech|Persuasion|Bribe|Intimidate|Actor|Dialog|Dialogue|Greet|Comment|Package|Flee|Morality|Assist|Pursue)/],
  ['Movement and body', /^(Jump|Move|Stamina|Health|Fall|Swim|Sprint|Horse|Mount|Run|Walk|Sit|Fatigue|Knock|Ragdoll|Gravity|Carry|Encumbrance|Regen)/],
  ['Time and world', /^(Time|Day|Month|Holiday|Sun|Water|Weather|Hour|Cell|Respawn|Grass|Lod|LOD|Tree|Light|Fog|Sky|Wind)/],
  ['Camera and display', /^(Eye|HUD|Menu|Camera|Over|Pitch|Zoom|Fov|FOV|Fade|Hud|Map|Compass|Crosshair|Screen|Tutorial)/],
  ['Faces and looks', /^(RSM|Hair|Face|Sex|Race|Morph|Tint|Head)/],
];
function gmWords(edid){
  const parts = (edid.slice(1).match(/[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+/g) || [edid]);
  const s = parts.map((w, i) => /^[A-Z]{2,}$/.test(w) ? w : i ? w.toLowerCase() : w).join(' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}
function gmGroup(s){
  if (s.kind === 'text') return 'Words in menus';
  const first = (s.edid.slice(1).match(/[A-Z]+(?![a-z])|[A-Z][a-z]+/) || [''])[0];
  const g = GM_GROUPS.find(([, re]) => re.test(first));
  return g ? g[0] : 'Other';
}
async function gameSettings(){
  let data;
  try { data = await busy('Reading game settings', () => get('/api/gmst')); } catch (e){ fail(e); return; }
  let q = localStorage.getItem('skyforge-gm-q') || '', only = localStorage.getItem('skyforge-gm-only') === '1';
  let grp = localStorage.getItem('skyforge-gm-grp') || '';
  for (const s of data.settings){ s.group = gmGroup(s); s.words = gmWords(s.edid); s.desc = GM_DESC[s.edid] || ''; s.unused = gmUnused(s.edid); }
  const counts = {};
  for (const s of data.settings) counts[s.group] = (counts[s.group] || 0) + 1;
  const order = GM_GROUPS.map(g => g[0]).concat(['Other', 'Words in menus']).filter(g => counts[g]);
  if (grp && !counts[grp]) grp = '';
  const LIMIT = 300;
  const box = document.createElement('div');
  box.className = 'gm';
  box.innerHTML = `<div class="gm-top"><div class="filter">${icon('search')}<input class="gm-q" placeholder="Find a setting" spellcheck="false" data-noenter value="${esc(q)}"></div>` +
    `<label class="gm-only" title="Only those whose value differs from the game's own"><input type="checkbox" ${only ? 'checked' : ''}>Only changed</label></div>` +
    `<div class="gm-grps">${['', ...order].map(g => `<button class="gm-grp${g === grp ? ' on' : ''}" data-g="${esc(g)}">${esc(g || 'All')}<em>${g ? counts[g] : data.settings.length}</em></button>`).join('')}</div>` +
    `<div class="gm-head"><span>Setting</span><span>Value</span><span>Game's</span><span></span></div><div class="gm-list"></div>` +
    `<div class="gm-foot"><span class="note">One Undo each, saved into your plugin · what they do: after the CK wiki (ck.uesp.net)</span><span class="gm-count"></span></div>`;
  const list = box.querySelector('.gm-list');
  const show = (s, v) => v === null || v === undefined ? '' : s.kind === 'float' ? String(+(+v).toPrecision(7)) : s.kind === 'bool' ? (+v ? 'True' : 'False') : String(v);
  const control = (s, n) => s.kind === 'bool'
    ? `<select data-n="${n}"><option value="0" ${+s.value ? '' : 'selected'}>False</option><option value="1" ${+s.value ? 'selected' : ''}>True</option></select>`
    : `<input data-n="${n}" data-noenter ${s.kind === 'text' ? '' : `type="number" step="${s.kind === 'int' ? 1 : 'any'}"`} value="${esc(show(s, s.value))}" spellcheck="false">`;
  let shown = [];
  const draw = () => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = data.settings.filter(s => (!only || s.changed) && (!grp || s.group === grp) &&
      words.every(w => s.edid.toLowerCase().includes(w) || s.words.toLowerCase().includes(w) || s.desc.toLowerCase().includes(w) || (s.kind === 'text' && String(s.value).toLowerCase().includes(w))));
    shown = hits.slice(0, LIMIT);
    list.innerHTML = shown.map((s, n) => `<div class="gm-row${s.changed ? ' ch' : ''}${s.unused ? ' unused' : ''}" title="${esc(s.edid)} · ${esc(s.kind)} · from ${esc(s.plugin)}">` +
      `<span class="gm-name">${esc(s.edid)}<small>${s.unused ? '<b>Not used in Skyrim</b> · ' : ''}${esc(s.desc || s.words)}</small></span><span class="gm-v">${control(s, n)}</span>` +
      `<span class="gm-game" title="The game's own value">${esc(show(s, s.game))}</span>` +
      `<span>${s.edited ? `<button class="ib" data-back="${n}" title="Back to how it was before your changes">${icon('revert')}</button>` : ''}</span></div>`).join('') ||
      `<div class="empty-note">${only ? 'No setting differs from the game\'s' : 'Nothing found'}</div>`;
    box.querySelector('.gm-count').textContent = (hits.length > LIMIT ? `${LIMIT} of ${hits.length} shown: type to narrow` : `${hits.length} settings`);
    for (const el of list.querySelectorAll('[data-n]')){
      const s = shown[+el.dataset.n];
      el.onkeydown = e => { if (e.key === 'Enter'){ e.preventDefault(); el.blur(); } };
      el.onchange = async () => {
        const v = s.kind === 'text' ? el.value : s.kind === 'float' ? parseFloat(el.value) : parseInt(el.value);
        if (s.kind !== 'text' && isNaN(v)){ el.value = show(s, s.value); return; }
        const got = await post('/api/record/edit', {key: s.key, set: {DATA: v}, label: 'Game setting ' + s.edid});
        if (got.error){ el.value = show(s, s.value); return fail(got.error); }
        showEdits(got.edits);
        s.value = v; s.edited = true;
        s.changed = s.kind === 'float' ? Math.fround(v) !== Math.fround(s.game) : String(v) !== String(s.game);
        const row = el.closest('.gm-row');
        row.classList.toggle('ch', s.changed);
        if (!row.querySelector('[data-back]')){ row.lastElementChild.innerHTML = `<button class="ib" data-back="${el.dataset.n}" title="Back to how it was before your changes">${icon('revert')}</button>`; wireBack(); }
      };
    }
    wireBack();
  };
  const wireBack = () => {
    for (const b of list.querySelectorAll('[data-back]')) b.onclick = async () => {
      const s = shown[+b.dataset.back];
      const got = await post('/api/record/revert', {key: s.key});
      if (got.error) return fail(got.error);
      showEdits(got.edits);
      const fresh = await get('/api/gmst').catch(() => null);
      if (fresh) data = fresh;
      draw();
    };
  };
  const qi = box.querySelector('.gm-q');
  let timer = null;
  qi.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { q = qi.value; localStorage.setItem('skyforge-gm-q', q); draw(); }, 120); };
  for (const b of box.querySelectorAll('.gm-grp')) b.onclick = () => {
    grp = b.dataset.g; localStorage.setItem('skyforge-gm-grp', grp);
    for (const x of box.querySelectorAll('.gm-grp')) x.classList.toggle('on', x === b);
    draw();
  };
  box.querySelector('.gm-only input').onchange = e => { only = e.target.checked; localStorage.setItem('skyforge-gm-only', only ? '1' : '0'); draw(); };
  draw();
  await dialog({title: 'Game settings', body: box, width: 760, buttons: [['Close', true]]});
}
(() => {
  const edit = MENUS.find(m => m[0] === 'Edit')[1];
  const at = edit.findIndex(x => x.label === 'Skyrim settings…');
  edit.splice(at + 1, 0, {label: 'Game settings…', run: gameSettings});
})();

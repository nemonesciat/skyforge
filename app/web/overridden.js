// ---------- Overridden by: a later plugin than yours changes this (checkmod.py overridden) ----------
// Where you work: a small badge in the Object Window's rows, a line in the Record panel's header (for records and
// placed things alike), and a note over the Render Window while a selected thing is one: "Overridden by X.esp: your
// change won't show in game". Asked of the server for just the keys on show (GameData.versions, built at load), so
// it costs nothing at load-order scale; remembered until the next load.
const OVR = {got: new Map(), token: 0};

async function ovrAsk(keys){
  if (!S.state || !S.state.active) return new Map();
  const want = [...new Set(keys.filter(k => k && !k.startsWith('+') && k.includes(':') && !OVR.got.has(k)))];
  for (let i = 0; i < want.length; i += 400){
    const part = want.slice(i, i + 400);
    const r = await post('/api/overridden', {keys: part});
    if (r.error) break;
    for (const k of part) OVR.got.set(k, (r.overridden || {})[k] || null);
  }
  return new Map(keys.filter(k => OVR.got.get(k)).map(k => [k, OVR.got.get(k)]));
}
// the sentence for one: whether the active file (or this session's edits) has its own version, and who wins
// (short: the one line the Render Window's note has room for; the rest goes in its tooltip)
function ovrText(o, edited, short){
  const act = S.state && S.state.active || 'your plugin';
  const later = o.after.length > 1 ? ` (${o.after.join(', ')} all load after ${act})` : ` (it loads after ${act})`;
  if (short) return o.mine || edited ? `Overridden by ${o.by}: your change won't show in game` : `Changed by ${o.by}, which loads after yours`;
  return o.mine || edited ? `Overridden by ${o.by}: your change won't show in game${later}.`
                          : `${o.by} changes this and loads after ${act}: a change here won't show in game.`;
}
function ovrEdited(key){
  const g = W.byKey && W.byKey.get(key);
  return !!(g && g.userData.thing && g.userData.thing.state);
}

// the Object Window: a badge before the editor ID of each row a later plugin changes
{
  const _show = showKind;
  showKind = async (...a) => {
    const r = await _show(...a);
    const token = ++OVR.token;
    const rows = [...document.querySelectorAll('#obj-list tr.row')];
    const got = await ovrAsk(rows.map(tr => tr.dataset.key));
    if (token !== OVR.token) return r;
    for (const tr of rows){
      const o = got.get(tr.dataset.key);
      if (!o || tr.querySelector('.ovr-b')) continue;
      const b = document.createElement('span');
      b.className = 'ovr-b';
      b.title = ovrText(o);
      b.innerHTML = icon('layers');
      tr.cells[0].prepend(b);
    }
    return r;
  };
}

// the Record panel: under the header, for records and placed things
{
  const _show = showRecord;
  showRecord = async (key, thing) => {
    const r = await _show(key, thing);
    const body = $('rec-body');
    const shown = body.querySelector('.rc-s [data-copy]');
    const k = shown ? shown.dataset.copy : key;
    const got = await ovrAsk([k]);
    const o = got.get(k);
    const head = body.querySelector('.rc-head');
    if (!o || !head || body.querySelector('.ovr-note') || (body.querySelector('.rc-s [data-copy]') || {}).dataset?.copy !== k) return r;
    const n = document.createElement('div');
    n.className = 'ovr-note';
    n.innerHTML = `${icon('warn')}<span></span>`;
    n.querySelector('span').textContent = ovrText(o, ovrEdited(k) || (S.edits && S.edits.dirty && thing && thing.state));
    n.title = 'The game uses the last plugin that changes a record. Versions (below) shows each file\'s side by side.';
    head.after(n);
    return r;
  };
}

// the Render Window: a note while the selection holds a thing a later plugin changes
{
  const note = document.createElement('div');
  note.id = 'ovr-sel';
  note.innerHTML = `${icon('warn')}<span></span>`;
  $('render').appendChild(note);
  note.onclick = () => { const k = note.dataset.key; if (k){ openPanel('record'); showRecord(k, (W.byKey.get(k) || {userData: {}}).userData.thing); } };
  const _on = W.onSelect;
  let token = 0;
  W.onSelect = things => {
    _on(things);
    const mine = ++token;
    note.classList.remove('on');
    const keys = (things || []).map(t => t.key).filter(k => k && !k.startsWith('+'));
    if (!keys.length || !S.state || !S.state.active) return;
    ovrAsk(keys).then(got => {
      if (mine !== token || !got.size) return;
      const [k, o] = got.entries().next().value;
      note.dataset.key = k;
      const one = ovrText(o, ovrEdited(k));
      note.querySelector('span').textContent = got.size > 1 ? `${got.size} of ${keys.length} overridden by later plugins: changes won't show in game` : ovrText(o, ovrEdited(k), true);
      note.title = (got.size > 1 ? `${o.by} and others load after ${S.state.active} and change them. First: ` : '') + one + ' Click for its record.';
      note.classList.add('on');
    });
  };
  const _after = afterLoad;
  afterLoad = async (...a) => { OVR.got.clear(); note.classList.remove('on'); return _after(...a); };
}

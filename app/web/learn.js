// ---------- Learn from the game (server survey_*; survey.py): the generators' measurements of the game's own
// interiors, made once a load order in a low-priority process of its own. The busy line says how far it has got; the
// rest of the page keeps working. learnReady() is what a generator awaits before it makes anything.
const LEARN = {busy: false, state: null, waiters: []};
const LEARN_WHY = 'Skyforge measures the game’s own interiors (what stands where, on what, near what) so furnishing and ' +
  'new dungeons place things the way the game does. It runs once per load order and is kept afterwards.';

async function learnWatch(){
  if (!S.state || S.state.loading || !S.state.forms) return;
  // (asked once, then only while learning runs or a generator waits on it: it was asked every 1.5 s all session)
  // (an agent's tool may start it server-side: asked again while an agent or the Agent chat works, else that
  // agent's dungeon sat "working 489 s" with nothing saying why: the owner, 9 Dec 2026)
  const agentWorks = (typeof AG !== 'undefined' && AG.working) || (typeof ACH !== 'undefined' && ACH.busy);
  if (LEARN.state !== null && LEARN.state !== 'running' && !LEARN.waiters.length && LEARN.stamp === S.stamp && !agentWorks) return;
  LEARN.stamp = S.stamp;
  let st;
  try { st = await get('/api/survey'); } catch (e) { return; }
  LEARN.state = st.state;
  const el = $('busy');
  if (st.state === 'running'){
    if (!LEARN.busy){ LEARN.busy = true; busyStart('Learning from the game'); }
    // (its count, about how long is left, then "N%" last: the bar at the foot follows a closing percentage)
    const left = st.left ? ' · ~' + Math.max(1, Math.round(st.left / 60)) + ' min left' : '';
    if (el){
      el.querySelector('span').textContent = 'Learning from the game ' + (st.total ? st.done + '/' + st.total + left + ' · ' +
        Math.min(99, Math.round(100 * st.done / st.total)) + '%' : '');
      el.title = LEARN_WHY + ' Click for more.';
      el.style.cursor = 'pointer';
      el.onclick = () => dialog({title: 'Learn from the game', width: 460, body: '<p>' + esc(LEARN_WHY) + '</p><p>' +
        esc(st.total ? `${st.done} of ${st.total} interiors measured${st.left ? ', about ' + Math.max(1, Math.round(st.left / 60)) + ' minutes left' : ''}.` : 'Starting.') +
        ' It runs in the background at low priority: keep working meanwhile.</p>', buttons: [['OK', true, true]]});
    }
    return;
  }
  if (LEARN.busy){
    LEARN.busy = false; busyEnd();
    if (el){ el.title = ''; el.style.cursor = ''; el.onclick = null; }
    if (st.state === 'ready') toast('Learnt from the game’s interiors: furnishing can use it now');
    else if (st.state === 'error') fail('Learning from the game stopped: ' + (st.error || 'unknown'));
  }
  if (st.state === 'ready' || st.state === 'error'){
    for (const w of LEARN.waiters.splice(0)) w(st.state === 'ready');
  }
}
setInterval(learnWatch, 1500);

// (start it if need be; resolves true once it's learnt, false if it failed)
async function learnReady(){
  const st = await get('/api/survey');
  if (st.state === 'ready') return true;
  if (st.state !== 'running'){ const r = await post('/api/survey', {}); if (r.error){ fail(r.error); return false; } }
  learnWatch();
  return new Promise(done => LEARN.waiters.push(done));
}

async function learnStart(){
  const st = await get('/api/survey');
  if (st.state === 'ready'){ toast('Already learnt for this load order'); return; }
  if (st.state === 'running'){ toast('Learning already: the line at the bottom says how far'); return; }
  const r = await post('/api/survey', {});
  if (r.error){ fail(r.error); return; }
  toast('Learning from the game’s interiors: a few minutes, in the background');
  learnWatch();
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Learn from the game', checked: () => LEARN.state === 'ready', run: learnStart});
}

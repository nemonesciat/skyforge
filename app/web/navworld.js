// ---------- NavMesh › Navmesh the whole world… (navjob.py, 6 Dec 2026): every land cell of a world of one's own, as a
// job in the background. Each cell is kept as soon as it is made (in a store beside the height map; the edits only point
// at it, one Undo); Stop drops only the cells in hand, Carry on goes on from the first cell not made and makes again only
// cells whose ground or things changed. The card says how far it has got and how long is left; the busy line too while
// the card is closed.
const NAVW = {st: null, watch: 0, busy: false, card: null};

function navwWorld(){ return typeof OUT !== 'undefined' && OUT.world && String(OUT.world).startsWith('+C') ? OUT.world : null; }

function navwTime(s){
  if (s == null) return '…';
  if (s < 90) return Math.round(s) + ' s';
  if (s < 5400) return Math.round(s / 60) + ' min';
  const h = Math.floor(s / 3600), m = Math.round((s - h * 3600) / 60);
  return h + ' h' + (m ? ' ' + m + ' min' : '');
}

function navwLine(st){
  if (!st || st.state === 'none') return 'Not started';
  const pct = st.total ? Math.floor(100 * st.done / st.total) : 0;
  const head = `${(st.done || 0).toLocaleString()} of ${(st.total || 0).toLocaleString()} land cells (${pct}%)`;
  if (st.state === 'running') return `${head} · ${st.on ? 'cell ' + st.on.join(', ') : esc(st.what || '')} · ${navwTime(st.left)} left`;
  if (st.state === 'stopping') return head + ' · stopping';
  if (st.state === 'done') return head + ' · done';
  if (st.state === 'error') return head + ' · stopped: ' + esc(st.error || 'unknown');
  return head + ' · stopped';
}

function navwDraw(){
  const box = NAVW.card;
  if (!box || !box.isConnected) return;
  const st = NAVW.st || {state: 'none'};
  const run = st.state === 'running' || st.state === 'stopping';
  const pct = st.total ? 100 * st.done / st.total : 0;
  box.querySelector('.nw-l').innerHTML = navwLine(st);
  box.querySelector('.nw-bar i').style.width = pct.toFixed(1) + '%';
  box.querySelector('.nw-n').textContent = st.cell_seconds ? `${st.cell_seconds} s a cell · ${st.workers || 1} worker${st.workers === 1 ? '' : 's'}` +
    (st.made != null ? ` · ${st.made.toLocaleString()} navmeshes kept` : '') : (st.made ? `${st.made.toLocaleString()} navmeshes kept` : '');
  const go = box.querySelector('[data-nw=go]'), stop = box.querySelector('[data-nw=stop]');
  go.disabled = run; stop.disabled = !run || st.state === 'stopping';
  go.textContent = st.state === 'stopped' || st.state === 'error' ? 'Carry on' : st.state === 'done' ? 'Again' : 'Start';
  go.title = st.state === 'done' ? 'Makes again only cells whose ground or things changed since' :
    st.state === 'stopped' ? 'Goes on from the first cell not made; cells made before are kept' : 'Every land cell, row by row from the south-west';
}

async function navwPoll(){
  const w = navwWorld() || (NAVW.st && NAVW.st.world);
  if (!w) return;
  let st;
  try { st = await get('/api/navmesh/world?world=' + encodeURIComponent(w)); } catch (e) { return; }
  const was = NAVW.st && NAVW.st.state, made = NAVW.st && NAVW.st.made;
  NAVW.st = st;
  // (the Changes panel's row counts the store's cells: the job doesn't change the edits, so it's told here)
  if (made !== st.made && typeof chDraw === 'function') chDraw();
  navwDraw();
  const run = st.state === 'running' || st.state === 'stopping';
  if (run){
    if (!NAVW.busy){ NAVW.busy = true; busyStart('World navmesh'); }
    const el = $('busy');
    if (el && !(NAVW.card && NAVW.card.isConnected)) el.querySelector('span').innerHTML = 'World navmesh · ' + navwLine(st);
  } else if (NAVW.busy){
    NAVW.busy = false; busyEnd();
    if (st.state === 'done') toast('World navmesh done: ' + (st.made || 0).toLocaleString() + ' cells', 'ok');
    else if (st.state === 'error') fail('World navmesh stopped: ' + (st.error || 'unknown'));
  }
  if (was && was !== st.state && typeof navReload === 'function') navReload();
  if (!run && !(NAVW.card && NAVW.card.isConnected) && NAVW.watch){ clearInterval(NAVW.watch); NAVW.watch = 0; }
}

function navwWatch(){
  if (!NAVW.watch) NAVW.watch = setInterval(navwPoll, 2000);
  navwPoll();
}

async function navwOpen(){
  const w = navwWorld();
  if (!w) return toast('Open a world of your own first (World › New worldspace…, or one from a height map)');
  if (!document.getElementById('navw-css')){
    const css = document.createElement('style'); css.id = 'navw-css';
    css.textContent = `.nw-bar{height:8px;border-radius:4px;background:var(--hover);overflow:hidden;margin:8px 0 6px}
    .nw-bar i{display:block;height:100%;width:0;background:var(--accent);transition:width .4s}
    .nw-l{min-height:18px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.nw-n{color:var(--muted);font-size:11.5px;min-height:16px}
    .nw-b{display:flex;gap:6px;margin-top:10px}.nw-b button{min-width:86px}`;
    document.head.appendChild(css);
  }
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">Every land cell of this world, made in the background and kept as it goes; cells all under water get none. ` +
    `Stop keeps what's made; Carry on goes on from there. One Undo takes the whole of it.</p>` +
    `<div class="nw-l"></div><div class="nw-bar"><i></i></div><div class="nw-n"></div>` +
    `<div class="nw-b"><button data-nw="go" class="primary">Start</button><button data-nw="stop">Stop</button></div>`;
  NAVW.card = box;
  box.addEventListener('click', async e => {
    const b = e.target.closest('[data-nw]'); if (!b || b.disabled) return;
    if (b.dataset.nw === 'go') await pressing(b, async () => {
      const r = await post('/api/navmesh/world', {world: w});
      if (r.error) return fail(r.error);
      NAVW.st = r; navwDraw(); navwWatch();
      if (r.edits) showEdits(r.edits);
    });
    else await pressing(b, async () => {
      const r = await post('/api/navmesh/world/stop', {world: w});
      if (r.error) return fail(r.error);
      NAVW.st = r; navwDraw(); navwPoll();
    });
  });
  NAVW.st = null; navwDraw(); navwWatch();
  await dialog({title: 'Navmesh the whole world', body: box, width: 470, buttons: [['Close', null, true]]});
  NAVW.card = null;
  navwPoll();
}

{
  const world = MENUS.find(m => m[0] === 'World')[1];
  world.push({label: 'Navmesh the whole world…', run: navwOpen, off: () => !navwWorld()});
  // (a job started by a coding agent or before a reload: the busy line shows it)
  setTimeout(() => { if (navwWorld()) navwPoll().then(() => { if (NAVW.st && NAVW.st.state === 'running') navwWatch(); }); }, 4000);
}

// ---------- Live link (liveserve.py, link/; docs/live-link.md) ----------
// Preferences › Live link (off by default): a game started with Play gets SkyforgeLink.dll for that run and connects
// back to Skyforge. The status bar then says "● Game linked"; a click sends a console line to the game, right-click
// a message. Placing, moving, turning, scaling and removing things shows in the game as you do it (steps 1 and 2).
// Asked of the server only while the game runs.
const LV = {on: false, linked: false, asking: false};

async function liveAsk(){
  if (LV.asking) return;
  LV.asking = true;
  try {
    const r = await get('/api/live');
    if (r && !r.error){ LV.on = r.on; LV.linked = r.linked; LV.game = r.game; LV.shipped = r.shipped; }
  } finally { LV.asking = false; liveDraw(); }
}

function liveDraw(){
  const el = $('st-live');
  if (!el) return;
  const p = S.state && S.state.play;
  const show = LV.on && p && p.running;
  el.classList.toggle('on', !!(show && LV.linked));
  el.textContent = !show ? '' : LV.linked ? '● Game linked' : '○ Linking…';
  el.title = !show ? '' : LV.linked ? `The game (Skyrim ${(LV.game && LV.game.version) || ''}) is linked: placing, moving, scaling and removing show there as you do them. Click: a console line. Right-click: a message.`
    : 'Waiting for the game to finish loading and connect (it needs SKSE).';
}

async function liveSend(body){
  const r = await post('/api/live/send', Object.assign({wait: 5}, body));
  if (r.error) return fail(r.error);
  if (!r.done) return toast('Sent; the game hasn\'t answered yet (it may be in a menu or loading).');
  if (!r.done.ok) return fail('The game couldn\'t: ' + (r.done.error || 'no reason given'));
  toast('Done in the game.');
}

async function liveConsole(){
  const line = await askText('Console line in the game', 'Command', '', 'Runs as if typed in the game\'s console, nothing selected.');
  if (line) liveSend({kind: 'console', line});
}

async function liveMessage(){
  const text = await askText('Message in the game', 'Text', 'Hello from Skyforge');
  if (text) liveSend({kind: 'notify', text});
}

{
  const play = $('st-play');
  if (play && !$('st-live')){
    const el = document.createElement('span');
    el.id = 'st-live';
    play.after(el);
    el.onclick = () => LV.linked && liveConsole();
    el.oncontextmenu = e => { e.preventDefault(); if (LV.linked) liveMessage(); };
  }
  PREF_ROWS.push({
    html: () => `<span class="lab">Live link</span><label title="When Play starts Skyrim (through SKSE), Skyforge puts its SkyforgeLink.dll in for that game only and takes it away after; the game then connects back to Skyforge, and the status bar says Game linked. Placing, moving, turning, scaling and removing things then shows in the game as you do it. Never for a game you start yourself"><input type="checkbox" id="pf-live" ${LV.on ? 'checked' : ''}> Link the game Play starts</label>`,
    wire: box => {
      box.querySelector('#pf-live').onchange = async e => {
        const r = await post('/api/live', {on: e.target.checked});
        if (r.error) return fail(r.error);
        LV.on = r.on;
        if (r.on && !r.shipped) toast('This Skyforge has no SkyforgeLink.dll yet: the link can\'t start.', 'err');
        liveDraw();
      };
    },
  });
  const _poll = showEdits;
  showEdits = e => {
    _poll(e);
    const p = S.state && S.state.play;
    if (LV.on && p && p.running) liveAsk(); else liveDraw();
  };
  liveAsk();
}

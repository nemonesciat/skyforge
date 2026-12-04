// ---------- when Skyforge itself has closed (4 Dec 2026, a Linux tester: "quit button from the task bar also seems to be
// not working") ----------
// On Windows the tray's Quit closes Skyforge's own Edge window; in a browser tab (Linux, Wine, "Open in my web browser")
// nothing can close the tab, so the page stayed as it was and looked as if Quit had done nothing. When the page's
// own requests stop being answered at all (the server gone, not busy) a card over everything says so. If a Skyforge
// answers again, Open it again reloads.
const CLOSED = {el: null};
function closedShow(on){
  if (on && !CLOSED.el){
    const el = document.createElement('div');
    el.className = 'closed-back';
    el.innerHTML = `<div class="closed-card"><div class="closed-t">Skyforge has closed</div>` +
      `<p>Its window here can be closed. Edits that weren't saved are kept in its recovery copy: Skyforge offers them back when it starts.</p>` +
      `<p class="closed-n">Waiting in case it starts again…</p><button class="btn" disabled>Open it again</button></div>`;
    el.querySelector('button').onclick = () => location.reload();
    document.body.appendChild(el);
    CLOSED.el = el;
  } else if (!on && CLOSED.el){
    // (a Skyforge answers again: it may be a new one, so the page is loaded afresh when asked)
    CLOSED.el.querySelector('.closed-n').textContent = 'Skyforge is running again.';
    CLOSED.el.querySelector('button').disabled = false;
  }
}
(() => {
  const st = document.createElement('style');
  st.textContent = `.closed-back{position:fixed;inset:0;z-index:200;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center}
.closed-card{background:var(--panel);border:1px solid var(--line2);border-radius:8px;padding:16px 18px;width:420px;max-width:90vw;box-shadow:var(--shadow)}
.closed-t{font-family:var(--title, inherit);font-size:16px;margin-bottom:8px}
.closed-card p{margin:0 0 10px;line-height:1.45}
.closed-n{color:var(--muted);font-size:12px}`;
  document.head.appendChild(st);
  // (no requests of its own: the page's status poll runs every 2.5 s, and every failed request counts in NET.down,
  // set back to 0 by any answer)
  const ask = () => {
    if (NET.down >= 5) closedShow(true);
    else if (NET.down === 0 && CLOSED.el) closedShow(false);
  };
  setInterval(ask, 1500);
})();

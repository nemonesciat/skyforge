// ---------- when Skyforge itself has closed (4 Dec 2026, a Linux tester: "quit button from the task bar also seems to be
// not working") ----------
// On Windows the tray's Quit closes Skyforge's own Edge window; in a browser tab (Linux, Wine, "Open in my web browser")
// nothing can close the tab, so the page stayed as it was and looked as if Quit had done nothing. Every 3 s the page
// asks the server the lightest thing it answers without the editing lock; two failures in a row (the server gone, not
// busy) = a card over everything saying so. If a Skyforge answers again, Open it again reloads.
const CLOSED = {fails: 0, el: null};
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
  const ask = async () => {
    try {
      const r = await fetch('/api/changes?since=2000000000', {cache: 'no-store'});
      CLOSED.fails = 0;
      if (r.ok && CLOSED.el) closedShow(false);
    } catch (e){
      if (++CLOSED.fails >= 2) closedShow(true);
    }
  };
  setInterval(ask, 3000);
})();

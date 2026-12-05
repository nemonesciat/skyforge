// ---------- the page's settings, kept by Skyforge too (loaded first, before theme.js reads them) ----------
// The browser keeps them per address, so a Skyforge on another port (8781 taken: an old one still running during an
// update) came up without the user's mouse style, "up and down the other way", layout, theme… (a tester after test38,
// 5 Dec 2026: "the vertical movement feels inverted"). Skyforge's settings file has a copy: given back here, at once,
// for any setting this address doesn't have; sent back as they change. Preferences › Reset all settings clears both.
(() => {
  const mine = k => k && (k.startsWith('skyforge') || k.startsWith('sf-')) && !k.startsWith('skyforge-recovery');
  const now = () => { const o = {}; for (let i = 0; i < localStorage.length; i++){ const k = localStorage.key(i); if (mine(k)) o[k] = localStorage.getItem(k); } return o; };
  try {
    const x = new XMLHttpRequest();
    x.open('GET', '/api/pagestate', false);        // (at once: the scripts after this read them as they load)
    x.send();
    if (x.status === 200){
      const kept = JSON.parse(x.responseText) || {};
      for (const [k, v] of Object.entries(kept)) if (mine(k) && localStorage.getItem(k) === null && typeof v === 'string') localStorage.setItem(k, v);
    }
  } catch (e){ /* (no copy: the page goes on with what it has) */ }
  let sent = now();
  const send = () => {
    const cur = now(), items = {};
    for (const k of new Set([...Object.keys(cur), ...Object.keys(sent)])) if (cur[k] !== sent[k]) items[k] = cur[k] === undefined ? null : cur[k];
    if (!Object.keys(items).length) return;
    fetch('/api/pagestate', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({items})})
      .then(r => { if (r.ok) sent = cur; }).catch(() => {});
  };
  setTimeout(() => { sent = {}; send(); }, 4000);   // (the first time: everything, so Skyforge has a copy at all)
  setInterval(send, 5000);
  addEventListener('pagehide', send);
})();

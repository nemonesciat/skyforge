// ---------- View › Render Window: the 3D view off and on (CK parity: the Creation Kit's Render Window can be closed) ----
// A tester, 6 Dec 2026: "how do I close the render window". Off: nothing is drawn (W.renderOff: world.js's frame loop
// skips rendering, so the graphics card rests: on a weak or Linux driver too) and the docks share the freed width; the
// place stays open as it was, so turning it on again shows it at once where it was. Remembered between starts.
function renderWindow(on){
  W.renderOff = !on;
  document.body.classList.toggle('render-off', !on);
  localStorage.setItem('skyforge-render-off', on ? '0' : '1');
  const note = document.getElementById('render-off-note');
  if (note) note.style.display = !on && DOCK.layout.left.hidden && DOCK.layout.right.hidden ? '' : 'none';
  setTimeout(() => dispatchEvent(new Event('resize')), 0);     // (the view and the docks fit the new widths)
  toast(on ? 'Render Window on' : 'Render Window off: nothing is drawn until View › Render Window turns it on again');
}
{
  const st = document.createElement('style');
  st.textContent = `body.render-off #render{display:none}
body.render-off #main > .dock{flex:1 1 0;width:auto !important;max-width:none}
body.render-off #main > .dock.hidden-dock{flex:none}
#render-off-note{flex:1;display:flex;align-items:center;justify-content:center;color:var(--muted)}`;
  document.head.appendChild(st);
  const note = document.createElement('div');
  note.id = 'render-off-note';
  note.style.display = 'none';
  note.innerHTML = 'The Render Window is off. <a href="#" class="fl" style="margin-left:6px">Turn it on</a>';
  note.querySelector('a').onclick = e => { e.preventDefault(); renderWindow(true); };
  const main = document.getElementById('main');
  if (main) main.insertBefore(note, document.getElementById('split-right'));
  const view = (MENUS.find(m => m[0] === 'View') || [])[1];
  if (view) view.unshift({label: 'Render Window', checked: () => !W.renderOff, run: () => renderWindow(!!W.renderOff)});
  if (localStorage.getItem('skyforge-render-off') === '1') addEventListener('load', () => renderWindow(false));
}

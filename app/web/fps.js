// ---------- FPS in the status bar, beside the draw calls (a tester, 8 Dec 2026: "same like displaying drawcall it will
// also display fps counter"): frames the Render Window drew in the last second. View › FPS, remembered. While the view
// rests (the flat map, the Render Window off) it says so instead of a number. ----------
const FPS = {on: localStorage.getItem('skyforge-fps') !== '0', n: 0, t: performance.now()};

function fpsShow(){
  const el = $('st-fps'); if (!el) return;
  const now = performance.now(), sec = (now - FPS.t) / 1000, f = sec > 0 ? FPS.n / sec : 0;
  FPS.n = 0; FPS.t = now;
  el.style.display = FPS.on ? '' : 'none';
  if (!FPS.on) return;
  el.textContent = W.paused || W.renderOff ? 'fps –' : Math.round(f) + ' fps';
  el.title = 'Frames the Render Window drew in the last second (View › FPS switches it off). The game draws its own way: this measures Skyforge’s view on this PC.';
  el.style.color = f && f < 25 ? 'var(--warn)' : '';
}
function fpsToggle(){
  FPS.on = !FPS.on;
  localStorage.setItem('skyforge-fps', FPS.on ? '1' : '0');
  fpsShow();
}

{
  const st = $('status'), calls = $('st-calls');
  if (st && !$('st-fps')){
    const el = document.createElement('span');
    el.id = 'st-fps';
    st.insertBefore(el, calls ? calls.nextSibling : null);
  }
  // (each render counted: the renderer's own render, wrapped once)
  if (W.ren && W.ren.render && !W.ren.render.fpsWrapped){
    const r = W.ren.render.bind(W.ren);
    W.ren.render = function(scene, cam){ FPS.n++; return r(scene, cam); };
    W.ren.render.fpsWrapped = true;
  }
  const view = MENUS.find(m => m[0] === 'View');
  if (view){
    const at = view[1].findIndex(x => x && x.label === 'Draw calls');
    view[1].splice(at >= 0 ? at + 1 : view[1].length, 0, {label: 'FPS', checked: () => FPS.on, run: fpsToggle});
  }
  setInterval(fpsShow, 1000);
}

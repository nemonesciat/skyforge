// ---------- a line recorded from the microphone (the Creation Kit's Record / Preview / Save in the response window; CK
// parity, 4 Dec 2026). Recorded as plain samples, made a 16-bit mono WAV here (what Use a recording takes), at most
// 90 s; played back before it's used; then the same path as a chosen file (POST /api/voice {wav}), so Save puts it
// where the game looks and makes its lip file the same way. The browser asks for the microphone the first time. ----------
const VREC = {max: 90};
function vrecWav(chunks, rate){
  const n = chunks.reduce((a, c) => a + c.length, 0);
  const buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
  const str = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  str(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); str(8, 'WAVE'); str(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, n * 2, true);
  let o = 44;
  for (const c of chunks) for (let i = 0; i < c.length; i++){ const s = Math.max(-1, Math.min(1, c[i])); v.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7FFF, true); o += 2; }
  return new Uint8Array(buf);
}
function vrecB64(bytes){
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
async function recordLine(o, use){
  const box = document.createElement('div');
  box.innerHTML = `<p class="note">${esc(o.text || 'The line')}</p>` +
    `<div class="vrec"><button class="btn vrec-rec">● Record</button><button class="btn vrec-play" disabled>▶ Play back</button>` +
    `<span class="vrec-t">Not recorded yet</span></div>`;
  const rec = box.querySelector('.vrec-rec'), play = box.querySelector('.vrec-play'), said = box.querySelector('.vrec-t');
  let stream = null, ctx = null, node = null, chunks = [], rate = 44100, t0 = 0, timer = 0, wav = null, audio = null;
  const stop = () => {
    clearInterval(timer);
    if (node){ node.disconnect(); node = null; }
    if (stream){ stream.getTracks().forEach(t => t.stop()); stream = null; }
    if (ctx){ ctx.close(); ctx = null; }
    rec.textContent = '● Record again';
    if (chunks.length){
      wav = vrecWav(chunks, rate);
      play.disabled = false;
      said.textContent = ((wav.length - 44) / 2 / rate).toFixed(1) + ' s recorded';
    }
  };
  rec.onclick = async () => {
    if (node) return stop();
    try { stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: false, noiseSuppression: false}}); }
    catch (e){ said.textContent = 'No microphone (or it wasn\'t allowed): ' + (e.message || e.name); return; }
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    rate = ctx.sampleRate; chunks = []; wav = null; play.disabled = true;
    const src = ctx.createMediaStreamSource(stream);
    node = ctx.createScriptProcessor(4096, 1, 1);
    node.onaudioprocess = ev => { chunks.push(new Float32Array(ev.inputBuffer.getChannelData(0))); };
    src.connect(node); node.connect(ctx.destination);
    t0 = performance.now(); rec.textContent = '■ Stop';
    timer = setInterval(() => {
      const s = (performance.now() - t0) / 1000;
      said.textContent = 'Recording… ' + s.toFixed(1) + ' s';
      if (s >= VREC.max) stop();
    }, 100);
  };
  play.onclick = () => {
    if (!wav) return;
    if (audio) audio.pause();
    audio = new Audio(URL.createObjectURL(new Blob([wav], {type: 'audio/wav'})));
    audio.play().catch(() => {});
  };
  const go = await dialog({title: 'Record the line', width: 440, body: box, buttons: [['Cancel', null], ['Use it', () => wav ? 'use' : null, true]]});
  stop();
  if (audio) audio.pause();
  if (go === 'use' && wav) return use({wav: vrecB64(wav)}, 'Using the recording');
}
(() => {
  const st = document.createElement('style');
  st.textContent = `.vrec{display:flex;gap:8px;align-items:center}.vrec .btn{white-space:nowrap;flex:none}.vrec-t{color:var(--muted);font-size:12px;min-width:0}`;
  document.head.appendChild(st);
})();

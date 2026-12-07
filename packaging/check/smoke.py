"""Stress a Skyforge build before it ships: argv shots_dir app_root (folder with app\\server.py; python\\python.exe used
when there) home_dir rounds. Fails loudly (exit 1) on anything wrong."""
import sys, time, subprocess, os, json, urllib.request
sys.path.insert(0, sys.argv[1])
import cdp
root, home, rounds = sys.argv[2], sys.argv[3], int(sys.argv[4])
py = os.path.join(root, 'python', 'python.exe')
py = py if os.path.isfile(py) else sys.executable
os.makedirs(home, exist_ok=True)
W = 'const wait = ms => new Promise(r => setTimeout(r, ms)); const until = async (f, n = 240) => { for (let i = 0; i < n && !f(); i++) await wait(500); return f(); };'
problems = []


def start(port, tag):
    log = open(os.path.join(home, 'out-%s.txt' % tag), 'w')
    p = subprocess.Popen([py, os.path.join(root, 'app', 'server.py'), '--no-browser', '--port', str(port)],
                         env=dict(os.environ, SKYFORGE_HOME=home), cwd=root, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(150):
        try:
            urllib.request.urlopen('http://127.0.0.1:%d/' % port, timeout=2)
            return p
        except OSError:
            time.sleep(0.1)
    problems.append('%s: server never answered' % tag)
    return p


def quit(port, p, tag, discard=False):
    h = {'X-Skyforge-Quit': '1', 'Content-Type': 'application/json'}
    if discard:
        h['X-Skyforge-Discard'] = '1'
    t = time.time()
    try:
        urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:%d/api/quit' % port, data=b'{}', headers=h), timeout=10)
        p.wait(timeout=20)
    except Exception as e:
        problems.append('%s: quit failed %r' % (tag, e))
        p.kill()
    return time.time() - t


def free_port(base):
    # (another Skyforge or a development server may hold the usual one)
    import socket
    for port in range(base, base + 400, 10):
        with socket.socket() as so:
            try:
                so.bind(('127.0.0.1', port))
                return port
            except OSError:
                pass
    return base


def page_errors(tag):
    txt = open(os.path.join(home, 'out-%s.txt' % tag), encoding='utf-8', errors='replace').read()
    return [ln for ln in txt.splitlines() if ln.startswith('[page]')] + \
        [ln for ln in txt.splitlines() if 'Traceback' in ln]


for n in range(rounds):
    tag = 'r%d' % n
    port = free_port(8800 + n)
    p = start(port, tag)
    b = cdp.Browser('http://127.0.0.1:%d/' % port, w=1600, h=900, port=9340 + n)
    try:
        got = b.js(W + '''await until(() => typeof S !== 'undefined' && S.state && S.state.forms && !S.state.loading);
          await wait(1500);
          return {icons: !document.body.innerHTML.includes('${move}'), menus: document.querySelectorAll('#menus > *').length,
                  forms: S.state && S.state.forms, dialogs: [...document.querySelectorAll('.dlg h3, .dlg .dlg-t')].map(x => x.textContent)};''', timeout=300)
        if not got['icons'] or got['menus'] < 4 or not got['forms']:
            problems.append('%s: page not whole %s' % (tag, got))
        if n == 0 or n == rounds - 1 or got['dialogs']:
            deep = b.js(W + '''const out = [];
              const d = document.querySelector('.dlg');
              if (d){ out.push('dialog: ' + d.textContent.slice(0, 60));
                const keep = [...d.querySelectorAll('.dlg-f button')].find(x => /^(Bring back)$/.test(x.textContent.trim()));
                const other = [...d.querySelectorAll('.dlg-f button')].find(x => /^(Not now|Later|Close)$/.test(x.textContent.trim()));
                (keep || other) && (keep || other).click(); await wait(1500); }
              // (every menu opened and closed)
              for (const m of document.querySelectorAll('#menus > *')){ m.click(); await wait(150); m.click(); await wait(80); }
              document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
              // (an interior, an exterior)
              const inn = (await get('/api/find?q=RiverwoodSleepingGiantInn&types=CELL&limit=1'))[0];
              await openCellView(inn.key); await until(() => W.byKey && W.byKey.size > 50, 120); out.push('inn ' + W.byKey.size);
              const ext = (await get('/api/find?q=WhiterunExterior01&types=CELL&limit=1'))[0] || (await get('/api/find?q=Riverwood&types=CELL&limit=3')).find(c => c.key);
              if (ext){ await openCellView(ext.key); await wait(6000); out.push('outside ' + (typeof OUT !== 'undefined' && OUT.world ? 'yes' : 'no')); }
              // (a record and a character sheet)
              const npc = (await get('/api/find?q=Hulda&types=NPC_&limit=1'))[0];
              if (npc){ openPanel('record'); await showRecord(npc.key); await wait(800);
                if (typeof characterSheet === 'function'){ characterSheet(npc.key); await wait(1500); } out.push('record ' + !!document.querySelector('#rec-body').textContent.length); }
              // (an edit: a thing placed in the inn, for recovery)
              await openCellView(inn.key); await until(() => W.byKey && W.byKey.size > 50, 120);
              const chair = (await get('/api/find?q=CommonChair01&types=FURN&limit=1'))[0];
              if (chair){ await send('/api/place', {cell: inn.key, label: 'Place', items: [{base: chair.key, p: [0, 0, 0, 0, 0, 0], s: 1}]}); out.push('placed'); }
              out.push('toasts ' + [...document.querySelectorAll('.toast.err')].map(t => t.textContent).join(' | '));
              return out;''', timeout=400)
            print(tag, deep)
            if any(x.startswith('toasts ') and len(x) > 7 for x in deep):
                problems.append('%s: error toasts %s' % (tag, deep[-1]))
            if n == 0:
                # (what users see first: places opened and every thing in them drawn, none empty, no mesh request refused.
                # 1 Dec 2026: Whiterun's guard house and 15 other buildings were missing from the view and no check looked)
                view = b.js(W + '''const fails = [];
                  const api0 = api; api = (path, pr) => api0(path, pr).catch(e => { if (path.startsWith('/api/mesh')) fails.push(decodeURIComponent(path).split('path=')[1] + ' ' + String(e.message || e).slice(-40)); throw e; });
                  const empty = () => { const o = []; for (const g of W.byKey.values()){ const t = g.userData.thing; if (t.tree || t.box || t.marker || t.type === 'LIGH') continue; let c = 0; g.traverse(m => { if (m.isMesh && !m.userData.standin) c++; }); if (!c) o.push(t.base || t.key); } return o; };
                  const out = {};
                  const cell = async q => ((await get('/api/find?q=' + q + '&types=CELL&limit=5')).find(c => c.edid === q) || {}).key;
                  for (const q of ['WhiterunDragonsreach', 'WhiterunBreezehome', 'WindhelmPalaceoftheKings']){
                    const k = await cell(q); if (!k){ out[q] = 'not found'; continue; }
                    await openCellView(k); await until(() => W.drawing && W.drawing.of > 20 && W.drawing.n >= W.drawing.of, 240); await wait(1500);
                    out[q] = {things: W.byKey.size, empty: [...new Set(empty())]};
                  }
                  for (const [q, k, at] of [['Whiterun outside', 'Skyrim.esm:01A27F', [20330, -7300, -3300]], ['Riverwood', null, null], ['Solitude outside', null, null]]){
                    let key = k;
                    if (!key){ const hit = (await get('/api/find?q=' + q.split(' ')[0] + '&types=CELL&limit=10')).find(c => !/[a-z]+[A-Z]/.test(c.edid || '') || c.edid === q.split(' ')[0]); key = hit && hit.key; }
                    if (!key){ out[q] = 'not found'; continue; }
                    await openCellView(key, at ? {view: {p: at, yaw: Math.PI / 2, pitch: -0.1}} : undefined); await wait(30000);
                    out[q] = {things: W.byKey.size, empty: [...new Set(empty())]};
                  }
                  out.fails = fails.slice(0, 10);
                  return out;''', timeout=600)
                print(tag, 'view', view)
                for k, v in view.items():
                    if k == 'fails':
                        if v:
                            problems.append('%s: mesh requests refused %s' % (tag, v))
                    elif isinstance(v, dict):
                        if v['empty']:
                            problems.append('%s: %s drew things empty: %s' % (tag, k, v['empty'][:8]))
                        if v['things'] < 30:
                            problems.append('%s: %s drew only %d things' % (tag, k, v['things']))
        else:
            print(tag, got)
    except Exception as e:
        problems.append('%s: page script failed %r' % (tag, e))
    finally:
        b.close()
    if n == 1:
        # (a second Skyforge on the same folder is refused (one Skyforge a home): it ends by itself, exit 3, and leaves
        # the first one's running file alone)
        log = open(os.path.join(home, 'out-%sb.txt' % tag), 'w')
        p2 = subprocess.Popen([py, os.path.join(root, 'app', 'server.py'), '--no-browser', '--port', str(free_port(port + 50))],
                              env=dict(os.environ, SKYFORGE_HOME=home), cwd=root, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = p2.wait(timeout=30)
            if code != 3:
                problems.append('%sb: a second Skyforge on the same folder ended with %s, not 3 (refused)' % (tag, code))
        except subprocess.TimeoutExpired:
            p2.kill()
            problems.append('%sb: a second Skyforge on the same folder kept running' % tag)
        rf = json.load(open(os.path.join(home, 'skyforge_running.json')))
        if rf.get('pid') != p.pid:
            problems.append('second instance took the running file: %s' % rf)
    secs = quit(port, p, tag)
    if secs > 6:
        problems.append('%s: quit took %.1f s' % (tag, secs))
    if os.path.isfile(os.path.join(home, 'skyforge_running.json')):
        problems.append('%s: running file left behind' % tag)
    errs = page_errors(tag)
    if errs:
        problems.append('%s: errors in the log %s' % (tag, errs[:3]))
    print(tag, 'quit in %.1f s' % secs)
print('PROBLEMS:' if problems else 'ALL GOOD', *problems, sep='\n  ')
sys.exit(1 if problems else 0)

"""A picture of a place in a Skyforge test copy's Render Window, from a hidden Edge (no window, nothing on the screen),
for the agent bench's reports (the owner, 9 Dec 2026: screenshots of the results, without taking over the screen).

    py -3 shot3d.py <out.png> --open <place key> [--select <ref> ...] [--skyforge http://127.0.0.1:8782]
                    [--top | --iso] [--cut <height>] [--js <expression>] [--wait 25]

Edge runs headless with a profile folder of its own (made beside the picture, removed after), the page opens the
place (openCellView), selects and frames the given things (focusSel), optionally looks from above (Top view), waits
for meshes and textures, and the Render Window's box is captured through the DevTools protocol. Stdlib only: the
WebSocket is spoken here (RFC 6455, client side, text frames)."""
import base64
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request

EDGE = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe', r'C:\Program Files\Microsoft\Edge\Application\msedge.exe']


class WS:
    def __init__(self, url):
        host, path = url[len('ws://'):].split('/', 1)
        h, p = host.split(':')
        self.s = socket.create_connection((h, int(p)), timeout=120)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(('GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                        'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n' % (path, host, key)).encode())
        buf = b''
        while b'\r\n\r\n' not in buf:
            buf += self.s.recv(4096)
        self.rest = buf.split(b'\r\n\r\n', 1)[1]
        self.n = 0

    def _read(self, n):
        while len(self.rest) < n:
            chunk = self.s.recv(1 << 20)
            if not chunk:
                raise OSError('closed')
            self.rest += chunk
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        mask = os.urandom(4)
        head = bytes([0x81])
        n = len(data)
        head += bytes([0x80 | n]) if n < 126 else (bytes([0x80 | 126]) + struct.pack('>H', n) if n < 65536
                                                    else bytes([0x80 | 127]) + struct.pack('>Q', n))
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b''
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7f
            if n == 126:
                n = struct.unpack('>H', self._read(2))[0]
            elif n == 127:
                n = struct.unpack('>Q', self._read(8))[0]
            msg += self._read(n)
            if b1 & 0x80:
                return json.loads(msg)

    def call(self, method, **params):
        self.n += 1
        self.send({'id': self.n, 'method': method, 'params': params})
        while True:
            m = self.recv()
            if m.get('id') == self.n:
                if 'error' in m:
                    raise RuntimeError('%s: %s' % (method, m['error']))
                return m.get('result') or {}

    def js(self, expr, wait=True):
        r = self.call('Runtime.evaluate', expression=expr, awaitPromise=wait, returnByValue=True)
        return (r.get('result') or {}).get('value')


def shoot(out, base, place, select=(), top=None, wait=25, size=(1920, 1080), extra=None, cut=None, zoom=0.4, whole=False, at=None,
          cam=None):
    edge = next((p for p in EDGE if os.path.isfile(p)), None)
    if not edge:
        raise SystemExit('Edge not found')
    prof = tempfile.mkdtemp(prefix='sfshot-', dir=os.path.dirname(os.path.abspath(out)))
    port = 9300 + os.getpid() % 500
    p = subprocess.Popen([edge, '--headless=new', '--remote-debugging-port=%d' % port, '--user-data-dir=' + prof,
                          '--window-size=%d,%d' % size, '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader',
                          '--no-first-run', '--mute-audio', base + '/'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port, timeout=2))
                page = next(t for t in tabs if t.get('type') == 'page')
                break
            except Exception:
                time.sleep(0.5)
        ws = WS(page['webSocketDebuggerUrl'])
        ws.call('Page.enable')
        for _ in range(120):                    # (the page and the game's lists ready)
            if ws.js("typeof openCellView === 'function' && !!S.state && !S.state.loading"):
                break
            time.sleep(1)
        # (no Save from here, the start card and dialogs out of the way, then the place)
        ws.js("window.save = window.saveAs = async () => 0; window.agentsPoll = async () => 0; "
              "document.querySelectorAll('.dlg-back').forEach(d => d.remove()); "
              "typeof hideWelcome === 'function' && hideWelcome(); 1")
        if at:                                  # (outside: fly to a world point, as the world map does)
            ws.js('goOutside(%s, %s).then(() => 1)' % (json.dumps(at[0]), json.dumps({'p': [float(at[1]), float(at[2]), None]})))
        else:
            ws.js('openCellView(%s).then(() => 1)' % json.dumps(place))
        time.sleep(4)
        if cam:                                 # (the same camera as an earlier shot: before and after alike)
            ws.js('W.cam.position.set(%s, %s, %s); W.yaw = %s; W.pitch = %s; look(); '
                  'typeof outsideResync === "function" && outsideResync(); 1' % tuple(cam[:5]))
            time.sleep(4)
        # (loaded, not a fixed wait: outside, cells stream in; an early shot showed only distant ground, 9 Dec 2026.
        # Ready = no cells queued or loading and the count of drawn meshes the same for 4 looks 2 s apart)
        last, same, t0 = None, 0, time.time()
        while time.time() - t0 < max(wait, 20) + 100:
            now = ws.js("(() => { let n = 0; W.scene.traverse(o => { if (o.isMesh) n++; }); "
                        "const q = typeof OUT !== 'undefined' ? OUT.queue.length + OUT.busy : 0; return [q, n]; })()")
            same = same + 1 if now == last and now and now[0] == 0 else 0
            last = now
            if same >= 4 and time.time() - t0 >= min(wait, 15):
                break
            time.sleep(2)
        if select:
            ws.js('select(%s); typeof focusSel === "function" ? focusSel() : 0; 1' % json.dumps(list(select)))
            time.sleep(3)
        if cut:
            # (a cutaway: what starts more than `cut` units above the floor (ceilings, beams, roofs) hidden, so a
            # room shows from above: the owner, 9 Dec 2026, "dont render the ceiling beam!")
            # (a clipping plane at `cut` over the floor, as one big piece can be walls and roof at once; the floor =
            # the lowest tenth of the things' heights; which axis is up read from a thing's own place)
            print('cut:', ws.js("(() => { const ts = [...W.byKey.values()].filter(o => o.userData.thing && o.userData.thing.p); "
                  "const z = ts.map(o => o.userData.thing.p[2]).sort((a, b) => a - b); const floor = z[Math.floor(z.length * 0.1)] || 0; "
                  "const o = ts[0]; const up = o && Math.abs(o.position.z - o.userData.thing.p[2]) < 1 ? new THREE.Vector3(0, 0, -1) "
                  ": new THREE.Vector3(0, -1, 0); W.ren.clippingPlanes = [new THREE.Plane(up, floor + %d)]; "
                  "typeof brightToggle === 'function' && !SKYV.bright && brightToggle(); return [floor, up.z ? 'z' : 'y']; })()" % cut))
        if top:
            # (framed closer than the whole bounding sphere: the room fills the picture; lit evenly all round)
            ws.js(("viewTop(); " if top == 'top' else "viewIso(); ") +
                  "{ const t = viewTarget(); W.cam.position.lerp(t.c, %s); look(); } "
                  "if (!W._shotLight){ W._shotLight = new T.AmbientLight(0xffffff, 1.4); W.scene.add(W._shotLight); } 1" % zoom)
        if extra:
            ws.js(extra)
        if cam:                                 # (again: opening a place moves the camera after a while)
            ws.js('W.cam.position.set(%s, %s, %s); W.yaw = %s; W.pitch = %s; look(); 1' % tuple(cam[:5]))
            for _ in range(30):
                time.sleep(2)
                if ws.js("typeof OUT === 'undefined' || OUT.queue.length + OUT.busy == 0"):
                    break
            ws.js('W.cam.position.set(%s, %s, %s); W.yaw = %s; W.pitch = %s; look(); 1' % tuple(cam[:5]))
        time.sleep(3)
        # (the camera, to take the same picture again: --cam x,y,z,yaw,pitch)
        print('cam:', ws.js("[...W.cam.position.toArray(), W.yaw, W.pitch].map(v => +v.toFixed(5)).join(',')"))
        ws.js("document.querySelectorAll('.dlg-back, #welcome, .toast').forEach(d => d.style.display = 'none'); 1")
        # (the Render Window, or with whole the Skyforge window: menus, panels and all)
        if whole:
            shot = ws.call('Page.captureScreenshot', format='png')
        else:
            box = ws.js("(() => { const r = W.ren.domElement.getBoundingClientRect(); "
                        "return {x: r.left, y: r.top, width: r.width, height: r.height, scale: 1}; })()")
            shot = ws.call('Page.captureScreenshot', format='png', clip=box)
        with open(out, 'wb') as f:
            f.write(base64.b64decode(shot['data']))
        return out
    finally:
        p.terminate()
        try:
            p.wait(10)
        except Exception:
            p.kill()
        shutil.rmtree(prof, True)


if __name__ == '__main__':
    a = sys.argv[1:]
    base = a[a.index('--skyforge') + 1] if '--skyforge' in a else 'http://127.0.0.1:8782'
    sel = []
    if '--select' in a:
        i = a.index('--select') + 1
        while i < len(a) and not a[i].startswith('--'):
            sel.append(a[i])
            i += 1
    view = 'top' if '--top' in a else 'iso' if '--iso' in a else None
    print(shoot(a[0], base, a[a.index('--open') + 1], sel, view,
                int(a[a.index('--wait') + 1]) if '--wait' in a else 25, extra=a[a.index('--js') + 1] if '--js' in a else None,
                cut=int(a[a.index('--cut') + 1]) if '--cut' in a else None,
                zoom=float(a[a.index('--zoom') + 1]) if '--zoom' in a else 0.4, whole='--whole' in a,
                at=a[a.index('--at') + 1:a.index('--at') + 4] if '--at' in a else None,
                cam=a[a.index('--cam') + 1].split(',') if '--cam' in a else None))

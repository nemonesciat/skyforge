"""A hidden Edge driven over the DevTools protocol (standard library only): open a page at a set size, run script in
it, save full-size screenshots. Nothing appears on screen."""
import base64
import json
import os
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'


class WS:
    def __init__(self, url):
        host, rest = url[len('ws://'):].split('/', 1)
        h, p = host.split(':')
        self.s = socket.create_connection((h, int(p)))
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(('GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                        'Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n' % (rest, host, key)).encode())
        buf = b''
        while b'\r\n\r\n' not in buf:
            buf += self.s.recv(4096)
        self.rest = buf.split(b'\r\n\r\n', 1)[1]
        self.n = 0

    def _recv(self, n):
        while len(self.rest) < n:
            chunk = self.s.recv(1 << 20)
            if not chunk:
                raise ConnectionError('closed')
            self.rest += chunk
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        head = bytes([0x81])
        n = len(data)
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack('>H', n)
        else:
            head += bytes([0x80 | 127]) + struct.pack('>Q', n)
        mask = os.urandom(4)
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b''
        while True:
            b1, b2 = self._recv(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack('>H', self._recv(2))[0]
            elif n == 127:
                n = struct.unpack('>Q', self._recv(8))[0]
            msg += self._recv(n)
            if b1 & 0x80:
                return json.loads(msg)

    def call(self, method, **params):
        self.n += 1
        my = self.n
        self.send({'id': my, 'method': method, 'params': params})
        while True:
            m = self.recv()
            if m.get('id') == my:
                if 'error' in m:
                    raise RuntimeError(m['error'])
                return m.get('result', {})


class Browser:
    def __init__(self, url, w=1920, h=1080, port=9333):
        self.profile = tempfile.mkdtemp(prefix='skyforge-shots-')
        self.proc = subprocess.Popen([EDGE, '--headless=new', '--remote-debugging-port=%d' % port, '--user-data-dir=' + self.profile,
                                      '--window-size=%d,%d' % (w, h), '--hide-scrollbars', '--force-device-scale-factor=1',
                                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist',
                                      '--no-first-run', '--no-default-browser-check', 'about:blank'],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port))
                page = next(t for t in tabs if t.get('type') == 'page')
                break
            except Exception:
                time.sleep(0.2)
        self.ws = WS(page['webSocketDebuggerUrl'])
        self.ws.call('Page.enable')
        self.ws.call('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=1, mobile=False)
        self.ws.call('Page.navigate', url=url)

    def js(self, code, timeout=120):
        r = self.ws.call('Runtime.evaluate', expression='(async () => { %s })()' % code, awaitPromise=True,
                         returnByValue=True, timeout=timeout * 1000)
        if r.get('exceptionDetails'):
            raise RuntimeError(r['exceptionDetails'].get('exception', {}).get('description') or r['exceptionDetails'])
        return r.get('result', {}).get('value')

    def shot(self, path):
        r = self.ws.call('Page.captureScreenshot', format='png', captureBeyondViewport=False)
        with open(path, 'wb') as f:
            f.write(base64.b64decode(r['data']))
        return path

    def close(self):
        try:
            self.ws.call('Browser.close')
        except Exception:
            pass
        try:
            self.proc.wait(10)
        except Exception:
            self.proc.kill()
        import shutil, time
        for _ in range(5):                  # (the browser's profile folder: gone with it)
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            time.sleep(1)

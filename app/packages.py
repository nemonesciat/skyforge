"""Packages Skyforge fetches when a feature first needs them, instead of every download carrying them (the owner, 6 Dec
2026: 1.0.10 bundled numpy and the download went from 12 to 25 MB; "fetch on use").

numpy: World > New world from a picture makes and paints a big world in seconds with it, tens of minutes without. The
official wheel from PyPI for this Python (Skyforge's own Windows Python: cp313 win_amd64), checked against the SHA-256
PyPI gives, unpacked into <home>/packages/<python tag>/ without its tests, stubs and headers, and put on sys.path at
start. Nothing is fetched without the user's yes (the page asks); Linux and a source copy: pip install numpy.

GET /api/packages  {numpy: true|false, can_fetch, size (MB), job {state, done, total, error}}
POST /api/packages/fetch {name: 'numpy'}  starts fetching (a thread); GET says how far.
"""
import hashlib
import io
import json
import os
import shutil
import sys
import threading
import urllib.request
import zipfile

import home

NUMPY = '2.1.3'
TAG = 'cp%d%d' % sys.version_info[:2]
FOLDER = os.path.join(home.HOME, 'packages', TAG)
TRIM_DIRS = {'tests', 'include', 'f2py', '_pyinstaller', '__pycache__'}
TRIM_EXT = ('.pyi', '.h', '.c', '.pxd', '.lib')

_JOB = {}
_LOCK = threading.Lock()


def on_path():
    """Put the fetched packages' folder on sys.path (at start and after a fetch)."""
    if os.path.isdir(FOLDER) and FOLDER not in sys.path:
        sys.path.append(FOLDER)


on_path()


def have_numpy():
    on_path()
    try:
        import numpy  # noqa: F401
        return True
    except Exception:
        return False


def _platform():
    """The wheel's platform tag for this Python, or None where Skyforge doesn't fetch (pip is the way there)."""
    if sys.platform == 'win32' and sys.maxsize > 2 ** 32:
        return 'win_amd64'
    return None


def _wheel_url(name, ver):
    """(url, sha256, size) of the wheel for this Python from PyPI's JSON."""
    plat = _platform()
    with urllib.request.urlopen('https://pypi.org/pypi/%s/%s/json' % (name, ver), timeout=30) as r:
        info = json.load(r)
    want = '%s-%s-%s-%s-%s.whl' % (name, ver, TAG, TAG, plat)
    for u in info.get('urls') or []:
        if u.get('filename') == want:
            return u['url'], u['digests']['sha256'], int(u.get('size') or 0)
    raise ValueError('PyPI has no numpy %s for this Python (%s %s).' % (ver, TAG, plat))


def status(q=None):
    with _LOCK:
        job = dict(_JOB) if _JOB else {'state': 'none'}
    return {'numpy': have_numpy(), 'can_fetch': _platform() is not None, 'size': 13, 'version': NUMPY,
            'folder': FOLDER, 'job': job}


def fetch(body=None):
    name = (body or {}).get('name') or 'numpy'
    if name != 'numpy':
        raise ValueError('Skyforge fetches only numpy.')
    if have_numpy():
        return status()
    if _platform() is None:
        raise ValueError('Skyforge fetches numpy only on 64-bit Windows; elsewhere: pip install numpy.')
    with _LOCK:
        if _JOB.get('state') == 'running':
            return status()
        _JOB.clear()
        _JOB.update(state='running', done=0, total=0)
    threading.Thread(target=_run, args=('numpy', NUMPY), daemon=True).start()
    return status()


def _run(name, ver):
    try:
        install(name, ver, progress=lambda d, t: _JOB.update(done=d, total=t))
        _JOB['state'] = 'done'
    except Exception as e:
        _JOB.update(state='error', error=_said(e))


def _said(e):
    if isinstance(e, ValueError):
        return str(e)
    if isinstance(e, OSError):
        return 'Couldn\'t fetch numpy from pypi.org (%s). Is this PC online?' % (getattr(e, 'reason', None) or e)
    return 'Fetching numpy stopped: %s' % e


def install(name, ver, progress=None, url=None, sha=None):
    """Download, check and unpack a wheel into FOLDER (a temp folder first, then moved in whole)."""
    if url is None:
        url, sha, _size = _wheel_url(name, ver)
    buf = io.BytesIO()
    with urllib.request.urlopen(url, timeout=60) as r:
        total = int(r.headers.get('Content-Length') or 0)
        while True:
            b = r.read(1 << 16)
            if not b:
                break
            buf.write(b)
            if progress:
                progress(buf.tell(), total)
    data = buf.getvalue()
    if sha and hashlib.sha256(data).hexdigest() != sha.lower():
        raise ValueError('The numpy download didn\'t match what PyPI says it should be: nothing was kept. Try again.')
    os.makedirs(os.path.dirname(FOLDER), exist_ok=True)
    tmp = FOLDER + '.part'
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.namelist():
            parts = m.split('/')
            if any(p in TRIM_DIRS for p in parts[:-1]) or m.lower().endswith(TRIM_EXT):
                continue
            z.extract(m, tmp)
    if os.path.isdir(FOLDER):
        for f in os.listdir(tmp):                 # (another package there already: add beside it)
            dst = os.path.join(FOLDER, f)
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            elif os.path.exists(dst):
                os.remove(dst)
            home.replace(os.path.join(tmp, f), dst)
        shutil.rmtree(tmp, ignore_errors=True)
    else:
        home.replace(tmp, FOLDER)
    on_path()
    import importlib
    importlib.invalidate_caches()
    if name == 'numpy':
        import numpy
        numpy.zeros(4).sum()


GET = {'/api/packages': status}
POST = {'/api/packages/fetch': fetch}

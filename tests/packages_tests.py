"""numpy fetched on use (app/packages.py), installed from the build's kept wheel through a file:// address into a
throwaway home, by a Python that can't see any numpy of its own. Imported by tests/run.py."""
import glob
import hashlib
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'app')


def _run(code, home):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('PYTHON', 'CONDA'))}
    env['SKYFORGE_HOME'] = home
    # -I -S: no user or system site-packages, so the numpy this PC has is out of sight, as in Skyforge's own Python
    return subprocess.run([sys.executable, '-I', '-S', '-c', 'import sys; sys.path.insert(0, %r)\n' % APP + code],
                          env=env, capture_output=True, text=True, timeout=300)


def test_numpy_fetched_on_use():
    """1.0.10 bundled numpy and the download doubled (12 -> 25 MB, a tester asked why); the owner chose "fetch on use".
    Without numpy: status says so and that it can be fetched; a download whose SHA-256 differs from PyPI's is refused
    with nothing kept; the real wheel installs into <home>/packages/<tag> without its tests and headers, numpy works at
    once, and a new Skyforge start finds it on its own."""
    if sys.platform != 'win32':
        print('    (skipped: Skyforge fetches numpy on Windows only)')
        return
    whl = glob.glob(os.path.join(ROOT, 'packaging', 'wheels', 'numpy-*-cp%d%d-*.whl' % sys.version_info[:2]))
    if not whl:
        print('    (skipped: no numpy wheel in packaging/wheels for this Python; the build fetches one)')
        return
    whl = whl[0]
    url = 'file:///' + whl.replace(os.sep, '/')
    sha = hashlib.sha256(open(whl, 'rb').read()).hexdigest()
    with tempfile.TemporaryDirectory() as home:
        r = _run('import packages; s = packages.status(); print(s["numpy"], s["can_fetch"], s["job"]["state"])', home)
        assert r.stdout.split() == ['False', 'True', 'none'], r.stdout + r.stderr
        r = _run('import packages\ntry:\n    packages.install("numpy", "2.1.3", url=%r, sha="00" * 32)\n'
                 'except ValueError as e:\n    print("refused", e)\n' % url, home)
        assert r.stdout.startswith('refused'), r.stdout + r.stderr
        assert not os.path.exists(os.path.join(home, 'packages')) or not os.listdir(os.path.join(home, 'packages')), \
            os.listdir(os.path.join(home, 'packages'))
        r = _run('import packages; packages.install("numpy", "2.1.3", url=%r, sha=%r)\n'
                 'import numpy; print("ok", numpy.__version__, numpy.linalg.norm(numpy.ones(4)))' % (url, sha), home)
        assert r.stdout.startswith('ok 2.1.3 2.0'), r.stdout + r.stderr
        tag = 'cp%d%d' % sys.version_info[:2]
        folder = os.path.join(home, 'packages', tag)
        assert os.path.isdir(os.path.join(folder, 'numpy'))
        assert not glob.glob(os.path.join(folder, 'numpy', '**', 'tests'), recursive=True)
        assert not glob.glob(os.path.join(folder, 'numpy', '**', '*.pyi'), recursive=True)
        assert not os.path.exists(folder + '.part')
        # a later start: packages put on sys.path when imported (server.py imports it before anything uses numpy)
        r = _run('import packages, relief; import numpy; print("found", packages.status()["numpy"])', home)
        assert r.stdout.strip() == 'found True', r.stdout + r.stderr

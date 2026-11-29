"""Build the Linux package: "Skyforge <version> linux.tar.gz", an AppImage-style folder that runs where it's unpacked.

Run with any Python 3.8+, on Windows or Linux (nothing is compiled, nothing downloaded):
    py -3 packaging\\build_linux.py        (Windows)
    python3 packaging/build_linux.py      (Linux)
Output goes to packaging/out-linux (packaging/out is build.py's, which empties it).

The package (folder "Skyforge <version>"):
  skyforge.sh     starts Skyforge with the system's Python 3.8+ (no Python inside: every distribution has one)
  AppRun          the same, under the name AppImage tools look for
  skyforge.desktop, skyforge.svg   for the applications menu (skyforge.sh --install-desktop writes the real one)
  app/            Skyforge itself
  LINUX.md, README.txt, LICENSE.txt, LICENSE.cc-by-nc-4.0.txt

The tar keeps the scripts executable (mode 755) even when built on Windows. The C# launcher and Setup.exe stay
Windows-only (build.py)."""
import io
import os
import shutil
import tarfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(ROOT, 'app')
OUT = os.path.join(HERE, 'out-linux')
APP_SKIP = {'__pycache__', 'cache'}

DESKTOP = """[Desktop Entry]
Type=Application
Name=Skyforge
Comment=Skyrim Special Edition editor
Exec=skyforge.sh
Icon=skyforge
Terminal=false
Categories=Game;Development;
"""


def version():
    ns = {}
    exec(open(os.path.join(APP, 'version.py'), encoding='utf-8').read(), ns)
    return ns['VERSION']


def files():
    """(path in the package, bytes or a file on disk, executable)."""
    sh = open(os.path.join(HERE, 'linux', 'skyforge.sh'), 'rb').read().replace(b'\r\n', b'\n')
    out = [('skyforge.sh', sh, True), ('AppRun', sh, True), ('skyforge.desktop', DESKTOP.encode(), False),
           ('skyforge.svg', os.path.join(APP, 'web', 'mark.svg'), False),
           ('LINUX.md', os.path.join(ROOT, 'LINUX.md'), False),
           ('README.txt', os.path.join(HERE, 'README.md'), False),
           ('LICENSE.txt', os.path.join(ROOT, 'LICENSE'), False),
           ('LICENSE.cc-by-nc-4.0.txt', os.path.join(ROOT, 'LICENSE.cc-by-nc-4.0.txt'), False)]
    for dp, dirs, fs in os.walk(APP):
        dirs[:] = sorted(d for d in dirs if d not in APP_SKIP)
        for f in sorted(fs):
            if f.endswith(('.pyc', '.pyo')):
                continue
            full = os.path.join(dp, f)
            out.append(('app/' + os.path.relpath(full, APP).replace(os.sep, '/'), full, False))
    return out


def build(out_dir=OUT):
    ver = version()
    top = 'Skyforge %s' % ver
    os.makedirs(out_dir, exist_ok=True)
    tgz = os.path.join(out_dir, 'Skyforge %s linux.tar.gz' % ver)
    now = int(time.time())
    with tarfile.open(tgz, 'w:gz', compresslevel=9) as tar:
        d = tarfile.TarInfo(top)
        d.type, d.mode, d.mtime = tarfile.DIRTYPE, 0o755, now
        tar.addfile(d)
        for name, src, exe in files():
            data = src if isinstance(src, bytes) else open(src, 'rb').read()
            info = tarfile.TarInfo(top + '/' + name)
            info.size, info.mode, info.mtime = len(data), 0o755 if exe else 0o644, now
            tar.addfile(info, io.BytesIO(data))
    return tgz


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    tgz = build()
    print('%s (%.1f MB)' % (tgz, os.path.getsize(tgz) / 1e6))


if __name__ == '__main__':
    main()

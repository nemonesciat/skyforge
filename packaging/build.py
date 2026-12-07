"""Build "Skyforge <version> Setup.exe" and a portable zip: Skyforge with its own copy of Python.

Run with the Python Skyforge is developed with:  py -3 packaging\\build.py
Output goes to packaging\\out. Nothing is downloaded: Python comes from this computer's own installation, the
icon is web/mark.svg drawn by Edge (part of Windows), and the two small programs (launcher and setup) are
compiled with the C# compiler that ships with Windows. After Morrowind Workshop's packaging/build.py.

The package:
  python\\        Python with only what Skyforge needs (the standard library and the DLLs it uses)
  app\\           Skyforge itself
  Skyforge.exe   starts it in its own window (tray icon: open, show log, quit) and uninstalls it
  README.txt, LICENSE.txt, LICENSE.cc-by-nc-4.0.txt
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
APP = os.path.join(ROOT, 'app')
OUT = os.path.join(HERE, 'out')
STAGE = os.path.join(OUT, 'stage')
CSC = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), r'Microsoft.NET\Framework64\v4.0.30319\csc.exe')

PY = sys.base_prefix
PYVER = 'python%d%d' % sys.version_info[:2]
# parts of the standard library Skyforge never uses
LIB_SKIP = {'site-packages', 'test', 'tests', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'lib2to3',
            '__pycache__', 'venv', 'pydoc_data', 'distutils', 'turtle.py'}
DLL_SKIP = re.compile(r'^(_test|xxlimited|_tkinter|_ctypes_test)', re.I)
APP_SKIP = {'__pycache__', 'cache'}


def log(*a):
    print(*a, flush=True)


def version():
    ns = {}
    exec(open(os.path.join(APP, 'version.py'), encoding='utf-8').read(), ns)
    return ns['VERSION']


# ------------------------------------------------------------------ Python
def copy_tree(src, dst, skip=()):
    for name in os.listdir(src):
        if name in skip or name.endswith(('.pyc', '.pyo')):
            continue
        s, d = os.path.join(src, name), os.path.join(dst, name)
        if os.path.isdir(s):
            os.makedirs(d, exist_ok=True)
            copy_tree(s, d, skip)
        else:
            shutil.copy2(s, d)


def pe_imports(path):
    """DLL names a Windows program or DLL loads (its import table)."""
    with open(path, 'rb') as f:
        data = f.read()
    try:
        pe = struct.unpack_from('<I', data, 0x3C)[0]
        if data[pe:pe + 4] != b'PE\0\0':
            return []
        nsec = struct.unpack_from('<H', data, pe + 6)[0]
        optsize = struct.unpack_from('<H', data, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from('<H', data, opt)[0]
        dd = opt + (112 if magic == 0x20B else 96)
        imp_rva = struct.unpack_from('<I', data, dd + 8)[0]
        secs = []
        for i in range(nsec):
            s = opt + optsize + i * 40
            vsize, va, rsize, rptr = struct.unpack_from('<IIII', data, s + 8)
            secs.append((va, max(vsize, rsize), rptr))

        def off(rva):
            for va, size, rptr in secs:
                if va <= rva < va + size:
                    return rva - va + rptr
            return None
        out, p = [], off(imp_rva)
        while p is not None:
            name_rva = struct.unpack_from('<I', data, p + 12)[0]
            if not name_rva:
                break
            q = off(name_rva)
            out.append(data[q:data.index(b'\0', q)].decode('ascii', 'replace'))
            p += 20
        return out
    except (struct.error, ValueError):
        return []


def strip_pycache(top):
    for dp, dirs, _files in os.walk(top):
        for d in list(dirs):
            if d == '__pycache__':
                shutil.rmtree(os.path.join(dp, d))
                dirs.remove(d)


def collect_dlls(py_dir):
    """Copy the non-Windows DLLs that python.exe, its DLL and the .pyd modules load."""
    search = [PY, os.path.join(PY, 'DLLs'), os.path.join(PY, 'Library', 'bin')]
    sys32 = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'System32')
    have = {n.lower() for n in os.listdir(py_dir)} | {n.lower() for n in os.listdir(os.path.join(py_dir, 'DLLs'))}
    # (a bundled package's own libraries, which it loads from its own folder: numpy.libs)
    have |= {f.lower() for dp, _d, fs in os.walk(py_dir) if dp.lower().endswith('.libs') for f in fs}
    todo = [os.path.join(dp, f) for dp, _d, fs in os.walk(py_dir) for f in fs if f.lower().endswith(('.dll', '.pyd', '.exe'))]
    added = []
    while todo:
        for dep in pe_imports(todo.pop()):
            low = dep.lower()
            if low in have or low.startswith(('api-ms-', 'ext-ms-')) or os.path.exists(os.path.join(sys32, dep)):
                continue
            src = next((os.path.join(d, dep) for d in search if os.path.exists(os.path.join(d, dep))), None)
            have.add(low)
            if not src:
                log('  ! not found:', dep)
                continue
            dst = os.path.join(py_dir, dep)
            shutil.copy2(src, dst)
            added.append(dep)
            todo.append(dst)
    return added


# Packages bundled with Skyforge's Python: none now. numpy was (1.0.10, the owner: "bundle numpy") and doubled the
# download (12 -> 25 MB); the owner then chose "fetch on use": app/packages.py fetches it the first time a world is made
# from a picture. Its wheel is still kept in packaging/wheels (not in git; fetched by pip when missing) so the build's
# check installs it the way packages.py does, with the bundled Python.
WHEELS = os.path.join(HERE, 'wheels')
BUNDLED = []
CHECKED = 'numpy==2.1.3'


def wheel_file(want):
    tag = 'cp%d%d' % sys.version_info[:2]
    name, ver = want.split('==')
    whl = os.path.join(WHEELS, '%s-%s-%s-%s-win_amd64.whl' % (name, ver, tag, tag))
    if not os.path.isfile(whl):
        log('  fetching %s from PyPI' % want)
        os.makedirs(WHEELS, exist_ok=True)
        subprocess.run([sys.executable, '-m', 'pip', 'download', want, '--only-binary=:all:', '--platform',
                        'win_amd64', '--python-version', '%d.%d' % sys.version_info[:2], '--implementation', 'cp',
                        '--no-deps', '-d', WHEELS], check=True, stdout=subprocess.DEVNULL)
    return whl


def install_wheels(site):
    for want in BUNDLED:
        whl = wheel_file(want)
        with zipfile.ZipFile(whl) as z:
            z.extractall(site)
        log('  bundled %s (%.1f MB wheel)' % (want, os.path.getsize(whl) / 1e6))
    trim_site(site)


# What a bundled package carries only for its own developers: test suites, type stubs, C headers, the Fortran wrapper
# maker, PyInstaller hooks. numpy made 1.0.10's download twice 1.0.9's (12 -> 25 MB, 37 -> 78 MB installed); these were
# 8 MB of its 41 (OpenBLAS, 20 MB, is what numpy computes with and stays).
TRIM_DIRS = {'tests', 'include', 'f2py', '_pyinstaller', '__pycache__'}
TRIM_FILES = re.compile(r'.*\.(pyi|h|c|pxd|lib|whl)$|py\.typed$', re.I)


def trim_site(site):
    gone = 0
    for root, dirs, files in os.walk(site):
        for d in [d for d in dirs if d in TRIM_DIRS]:
            for r2, _d2, f2 in os.walk(os.path.join(root, d)):
                gone += sum(os.path.getsize(os.path.join(r2, f)) for f in f2)
            shutil.rmtree(os.path.join(root, d))
            dirs.remove(d)
        for f in files:
            if TRIM_FILES.match(f):
                gone += os.path.getsize(os.path.join(root, f))
                os.remove(os.path.join(root, f))
    log('  left out of bundled packages: %.1f MB of tests, stubs and headers' % (gone / 1e6))


def build_python(py_dir):
    log('Python %s from %s' % (sys.version.split()[0], PY))
    os.makedirs(py_dir)
    for f in os.listdir(PY):
        if re.match(r'^(python(w)?\.exe|python3\d*\.dll|vcruntime140.*\.dll|msvcp140.*\.dll|LICENSE.*)$', f, re.I):
            shutil.copy2(os.path.join(PY, f), os.path.join(py_dir, f))
    os.makedirs(os.path.join(py_dir, 'DLLs'))
    for f in os.listdir(os.path.join(PY, 'DLLs')):
        if f.lower().endswith(('.pyd', '.dll')) and not DLL_SKIP.match(f):
            shutil.copy2(os.path.join(PY, 'DLLs', f), os.path.join(py_dir, 'DLLs', f))
    lib = os.path.join(py_dir, 'Lib')
    os.makedirs(lib)
    copy_tree(os.path.join(PY, 'Lib'), lib, LIB_SKIP)
    os.makedirs(os.path.join(lib, 'site-packages'))
    install_wheels(os.path.join(lib, 'site-packages'))
    added = collect_dlls(py_dir)
    log('  DLLs the modules need:', ', '.join(added) or 'none')
    # a "._pth" file makes this Python ignore any other Python on the computer
    with open(os.path.join(py_dir, PYVER + '._pth'), 'w', encoding='ascii') as f:
        f.write('Lib\nDLLs\nLib\\site-packages\n..\\app\n')


def check_python(py_dir):
    """Import every Skyforge module with the bundled Python, with nothing else on PATH."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(('PYTHON', 'CONDA'))}
    env['PATH'] = os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'System32')
    mods = sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(STAGE, 'app')) if f.endswith('.py'))
    code = ('import sys, ssl, ctypes, sqlite3, zipfile, lzma, bz2, json, http.server, webbrowser, mmap, wave\n'
            'for m in %r: __import__(m)\n'
            'import packages\n'
            'assert not packages.have_numpy(), "numpy is in the download: it is fetched on use"\n'
            'packages.install("numpy", %r, url=%r)\n'
            'import numpy; numpy.zeros(4).sum(); numpy.random.default_rng(1).random(4); numpy.interp(1, [0, 2], [0, 4])\n'
            'numpy.linalg.norm(numpy.ones(3)); numpy.fft.rfft(numpy.ones(8)); numpy.mgrid[0:2, 0:2]\n'
            'print("ok", sys.version.split()[0], sys.prefix, "numpy fetched on use", numpy.__version__)\n') % (
                mods, CHECKED.split('==')[1], 'file:///' + wheel_file(CHECKED).replace(os.sep, '/'))
    env['SKYFORGE_HOME'] = tempfile.mkdtemp(prefix='sf-pkgcheck-')
    r = subprocess.run([os.path.join(py_dir, 'python.exe'), '-c', code], env=env, capture_output=True, text=True,
                       cwd=os.path.join(STAGE, 'app'))
    if r.returncode != 0 or not r.stdout.startswith('ok'):
        raise SystemExit('The bundled Python does not work:\n' + r.stdout + r.stderr)
    log('  check:', r.stdout.strip())


# ------------------------------------------------------------------ icon
def find_edge():
    for base in (os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LOCALAPPDATA')):
        p = os.path.join(base or '', 'Microsoft', 'Edge', 'Application', 'msedge.exe')
        if base and os.path.isfile(p):
            return p
    return None


def render_mark(size, tmp):
    """web/mark.svg as a size x size PNG with a see-through background, drawn by Edge with nothing shown."""
    edge = find_edge()
    if not edge:
        return None
    shutil.copy2(os.path.join(APP, 'web', 'mark.svg'), os.path.join(tmp, 'mark.svg'))
    page = os.path.join(tmp, 'icon.html')
    with open(page, 'w', encoding='utf-8') as f:
        f.write('<html><body style="margin:0;background:transparent;overflow:hidden"><img src="mark.svg" '
                'style="position:fixed;left:0;top:0;width:%dpx;height:%dpx"></body></html>' % (size, size))
    out = os.path.join(tmp, 'icon%d.png' % size)
    # (the window at least 256 across: Edge won't make a smaller one; the picture is cut to size below)
    w = max(size, 256)
    subprocess.run([edge, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--default-background-color=00000000',
                    '--window-size=%d,%d' % (w, w), '--screenshot=' + out, 'file:///' + page.replace('\\', '/')],
                   capture_output=True, timeout=60)
    if not os.path.exists(out):
        return None
    return crop_png(open(out, 'rb').read(), size)


def crop_png(data, size):
    """The top-left size x size of an 8-bit RGBA PNG (Edge's screenshot), as a PNG."""
    w, h, depth, ctype = struct.unpack('>IIBB', data[16:26])
    if (w, h) == (size, size):
        return data
    if depth != 8 or ctype != 6:
        raise SystemExit('Unexpected screenshot format for the icon')
    p, idat = 8, b''
    while p < len(data):
        n, t = struct.unpack('>I4s', data[p:p + 8])
        if t == b'IDAT':
            idat += data[p + 8:p + 8 + n]
        p += 12 + n
    raw, bpp, stride = zlib.decompress(idat), 4, w * 4
    rows, prev, i = [], bytearray(stride), 0
    for _y in range(size):
        f = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line[:size * 4]))
        prev = line
    return png(size, b''.join(rows))


def png(size, pixels):
    raw = b''.join(b'\0' + bytes(pixels[y * size * 4:(y + 1) * size * 4]) for y in range(size))

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def write_icon(path):
    sizes = [16, 24, 32, 48, 64, 256]
    tmp = tempfile.mkdtemp(prefix='skyforge-icon-')
    try:
        imgs = [render_mark(s, tmp) for s in sizes]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if any(i is None for i in imgs):
        raise SystemExit('Could not draw the icon (Edge was not found or did not answer)')
    head = struct.pack('<HHH', 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b''
    for s, img in zip(sizes, imgs):
        entries += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    with open(path, 'wb') as f:
        f.write(head + entries + b''.join(imgs))


# ------------------------------------------------------------------ programs
def asm_info(title, description, ver):
    """Version details for the .exe (what Windows shows under Properties, Details)."""
    nums = (re.findall(r'\d+', ver) + ['0'] * 4)[:4]
    v = '.'.join(nums)
    return ''.join('[assembly: System.Reflection.%s("%s")]\n' % kv for kv in (
        ('AssemblyTitle', title), ('AssemblyDescription', description), ('AssemblyProduct', 'Skyforge'),
        ('AssemblyCopyright', '(c) 2026 Nemo, CC BY-NC 4.0'), ('AssemblyVersion', v), ('AssemblyFileVersion', v),
        ('AssemblyInformationalVersion', ver)))


def compile_cs(sources, exe, icon, resources=()):
    args = [CSC, '/nologo', '/optimize+', '/target:winexe', '/platform:anycpu', '/out:' + exe, '/win32icon:' + icon,
            '/win32manifest:' + os.path.join(HERE, 'app.manifest'),
            '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll', '/r:System.IO.Compression.dll',
            '/r:System.IO.Compression.FileSystem.dll', '/r:System.Management.dll']
    args += ['/resource:%s,%s' % (path, name) for path, name in resources]
    args += sources
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit('Compiling %s failed:\n%s' % (os.path.basename(exe), r.stdout + r.stderr))


def main():
    if not os.path.exists(CSC):
        raise SystemExit('The C# compiler that comes with Windows was not found at ' + CSC)
    ver = version()
    log('Skyforge', ver)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(STAGE)
    icon = os.path.join(OUT, 'skyforge.ico')
    write_icon(icon)

    log('App')
    os.makedirs(os.path.join(STAGE, 'app'))
    copy_tree(APP, os.path.join(STAGE, 'app'), APP_SKIP)

    build_python(os.path.join(STAGE, 'python'))
    check_python(os.path.join(STAGE, 'python'))
    strip_pycache(STAGE)                       # (left by the check; Python remakes them as needed)
    longest = max((os.path.relpath(os.path.join(dp, f), STAGE) for dp, _d, fs in os.walk(STAGE) for f in fs), key=len)
    log('  longest path inside: %d characters' % len(longest))

    # the readme and the licences
    shutil.copy2(os.path.join(HERE, 'README.md'), os.path.join(STAGE, 'README.txt'))
    shutil.copy2(os.path.join(ROOT, 'LICENSE'), os.path.join(STAGE, 'LICENSE.txt'))
    shutil.copy2(os.path.join(ROOT, 'LICENSE.cc-by-nc-4.0.txt'), os.path.join(STAGE, 'LICENSE.cc-by-nc-4.0.txt'))
    shutil.copy2(os.path.join(HERE, 'README.md'), os.path.join(OUT, 'README.md'))       # (for the download page)

    log('Launcher')
    gen = os.path.join(OUT, 'Version.cs')
    with open(gen, 'w', encoding='utf-8') as f:
        f.write(asm_info('Skyforge', 'Starts Skyforge', ver))
        f.write('static class BuildInfo { public const string Version = "%s"; }\n' % ver)
    compile_cs([os.path.join(HERE, 'launcher.cs'), os.path.join(HERE, 'appwindow.cs'), os.path.join(HERE, 'common.cs'), gen],
               os.path.join(STAGE, 'Skyforge.exe'), icon)

    log('Payload')
    payload = os.path.join(OUT, 'payload.zip')
    total = 0
    with zipfile.ZipFile(payload, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dp, _dirs, files in os.walk(STAGE):
            for fn in files:
                full = os.path.join(dp, fn)
                z.write(full, os.path.relpath(full, STAGE).replace(os.sep, '/'))
                total += os.path.getsize(full)

    log('Setup')
    with open(gen, 'w', encoding='utf-8') as f:
        f.write(asm_info('Skyforge Setup', 'Installs Skyforge', ver))
        f.write('static class BuildInfo { public const string Version = "%s"; public const long SizeKB = %d; '
                'public const int LongestPath = %d; }\n' % (ver, total // 1024, len(longest)))
    setup = os.path.join(OUT, 'Skyforge %s Setup.exe' % ver)
    compile_cs([os.path.join(HERE, 'setup.cs'), os.path.join(HERE, 'common.cs'), gen], setup, icon,
               resources=[(payload, 'payload.zip')])
    # the same files as a plain zip, for people who'd rather not run an installer
    portable = os.path.join(OUT, 'Skyforge %s portable.zip' % ver)
    with zipfile.ZipFile(portable, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dp, _dirs, files in os.walk(STAGE):
            for fn in files:
                full = os.path.join(dp, fn)
                z.write(full, 'Skyforge/' + os.path.relpath(full, STAGE).replace(os.sep, '/'))
    log('Done: %s (%.1f MB; %.0f MB installed)' % (setup, os.path.getsize(setup) / 1e6, total / 1e6))
    log('      %s (%.1f MB)' % (portable, os.path.getsize(portable) / 1e6))


if __name__ == '__main__':
    main()

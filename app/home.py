"""Where Skyforge keeps its own things (settings, backups, logs, caches): its folder, or SKYFORGE_HOME; and how its
files are replaced safely on any PC."""
import errno
import os
import time


def _writable(folder):
    """Can files be made in this folder? (A portable copy unzipped into Program Files, a read-only or locked
    folder: no.)"""
    try:
        os.makedirs(folder, exist_ok=True)
        probe = os.path.join(folder, '.skyforge-write-test-%d' % os.getpid())
        with open(probe, 'w') as f:
            f.write('x')
        os.remove(probe)
        return True
    except (OSError, ValueError):
        return False


def _home():
    """SKYFORGE_HOME, else Skyforge's own folder, else (when that can't be written: a portable copy in Program
    Files) %LOCALAPPDATA%\\Skyforge. Returns (folder, moved: why it isn't Skyforge's own folder, or '')."""
    if os.environ.get('SKYFORGE_HOME'):
        return os.environ['SKYFORGE_HOME'], ''
    own = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _writable(own):
        return own, ''
    base = os.environ.get('LOCALAPPDATA') or os.path.join(os.path.expanduser('~'), '.local', 'share')
    alt = os.path.join(base, 'Skyforge')
    try:
        os.makedirs(alt, exist_ok=True)     # (made here: settings, the running file and recovery are written into it
    except OSError:                         # with no folder made first, and those writes fail quietly)
        pass
    return alt, own


HOME, MOVED_FROM = _home()
SETTINGS = os.path.join(HOME, 'skyforge_settings.json')
BACKUPS = os.path.join(HOME, 'backups')

# Windows' "in use" answers: an antivirus, OneDrive or Dropbox, the game or a reader holding the file for a moment
_BUSY = {5, 32, 33}         # (ERROR_ACCESS_DENIED, ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION)


def _busy(e):
    return isinstance(e, PermissionError) or getattr(e, 'winerror', None) in _BUSY


def replace(src, dst, seconds=10.0):
    """os.replace(src, dst), as every file Skyforge swaps into place should be: tried again for up to `seconds`
    while something holds either file (on a tester's PC an antivirus or a synced folder scans each new file for a
    second or two, and a single try failed), and across drives (a temp folder on C:, Data on D:) copied beside dst
    first so dst is still replaced in one step. Raises the last error when it never works."""
    end = time.time() + seconds
    while True:
        try:
            os.replace(src, dst)
            return
        except OSError as e:
            if e.errno == errno.EXDEV or getattr(e, 'winerror', None) == 17:     # (another drive)
                import shutil
                near = '%s.%d.move' % (dst, os.getpid())
                shutil.copy2(src, near)
                replace(near, dst, max(1.0, end - time.time()))
                try:
                    os.remove(src)
                except OSError:
                    pass
                return
            if not _busy(e) or time.time() >= end:
                raise
        time.sleep(0.15)


import itertools
_TMP_N = itertools.count()


def write_text(path, text, encoding='utf-8', newline=None):
    """A file written whole or not at all: into a temp file beside it, then swapped in (`replace`: tried again while
    something holds the file). As MWWS's project.write_json."""
    # (a temp name of its own for each write: two threads writing the same file at once had shared one, and the second
    # found it already swapped in: FileNotFoundError, seen in the smoke check of test42, 5 Dec 2026)
    import threading
    tmp = '%s.%d.%d.%d.tmp' % (path, os.getpid(), threading.get_ident(), next(_TMP_N))
    # (its folder made first: a Skyforge home that didn't exist yet failed every settings write at start, 10 Dec 2026)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(tmp, 'w', encoding=encoding, newline=newline) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    try:
        replace(tmp, path, 3.0)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def write_json(path, data, indent=1):
    import json
    write_text(path, json.dumps(data, indent=indent))


# ---------- how many of a plugin's own backups are kept (the owner, 6 Dec 2026: a big mod's backups had taken 8 GB) ----
BACKUPS_KEEP = 10           # (Save's earlier copies of a plugin kept by default; Preferences › Backups kept)


def backups_keep():
    """How many earlier copies of each plugin Save keeps (Preferences; at least 1)."""
    import json
    try:
        with open(SETTINGS, encoding='utf-8') as f:
            return max(1, int(json.load(f).get('backups_keep') or BACKUPS_KEEP))
    except (OSError, ValueError, TypeError):
        return BACKUPS_KEEP


def prune_backups(name, keep=None):
    """A plugin's automatic earlier copies in backups/ ('<stem> <yyyy-mm-dd hhmmss><ext>', as Save and Earlier
    versions make them) beyond the newest `keep` are deleted; copies under any other name (before cleaning, a named
    copy) are left alone. Returns how many went."""
    import re
    stem, ext = os.path.splitext(name)
    pat = re.compile(r'^%s \d{4}-\d\d-\d\d \d{6}%s$' % (re.escape(stem), re.escape(ext)), re.I)
    try:
        names = sorted((n for n in os.listdir(BACKUPS) if pat.match(n)), key=lambda n: n[len(stem) + 1:], reverse=True)
    except OSError:
        return 0
    gone = 0
    for n in names[keep or backups_keep():]:
        try:
            os.remove(os.path.join(BACKUPS, n))
            gone += 1
        except OSError:
            pass
    return gone

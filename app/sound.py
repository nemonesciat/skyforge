"""The user's own sounds and music: a .wav (or an .xwm as it is) brought into the plugin.

The Creation Kit only half does this: its sound descriptor takes a file already in Data, and the file is the modder's
to put there. Here the file is kept in Skyforge's cache (cache/sound-src) from the moment it's chosen, converted to
.xwm with the Creation Kit's own xwmaencode (Tools\\Audio\\xwmaencode.exe beside the game: a console program, run
without a window on a copy in a temporary folder; ~0.1 s a second of sound), and copied where the record says at
Save: Data\\Sound\\FX\\<plugin>\\<name> for a sound, Data\\Music\\<plugin>\\<name> for a music track. A file Skyforge
didn't make (its list: cache/sound-made.json) is never written over. Without the tool the plain .wav is used: the
game plays both.

The record names the file by its real extension (the game's own music records say .wav and find the .xwm beside it;
the CK records an .xwm picked in its file box as .xwm)."""
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile

import home

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
MAX_SECONDS = 20 * 60


class SoundError(ValueError):
    pass


def encoder(game_dir):
    """The Creation Kit's xwmaencode.exe beside the game, or None."""
    p = os.path.join(game_dir, 'Tools', 'Audio', 'xwmaencode.exe')
    return p if os.path.isfile(p) else None


def _chunks(b):
    p = 12
    while p + 8 <= len(b):
        tag, size = b[p:p + 4], struct.unpack_from('<I', b, p + 4)[0]
        yield tag, p + 8, size
        p += 8 + size + (size & 1)


def inspect(b):
    """What a chosen file is: {ext: 'wav' | 'xwm', rate, channels, seconds}. A .wav must be PCM (8 to 32 bits; what
    xwmaencode and the game read); an .xwm is taken as it is. Raises SoundError with why."""
    if len(b) < 44 or b[:4] != b'RIFF' or b[8:12] not in (b'WAVE', b'XWMA'):
        raise SoundError('That isn\'t a .wav or .xwm file.')
    fmt = data = None
    for tag, at, size in _chunks(b):
        if tag == b'fmt ' and size >= 16:
            fmt = struct.unpack_from('<HHIIHH', b, at)
        elif tag == b'data':
            data = min(size, len(b) - at)
    if not fmt or not data:
        raise SoundError('That file has no sound in it.')
    codec, ch, rate, bps, _align, bits = fmt
    if b[8:12] == b'XWMA':
        return {'ext': 'xwm', 'rate': rate, 'channels': ch, 'seconds': round(data * 8.0 / max(1, bps * 8), 2) if bps else 0}
    if codec not in (1, 0xFFFE) or bits not in (8, 16, 24, 32):
        raise SoundError('Use an uncompressed (PCM) .wav: that one is compressed.')
    secs = data / float(max(1, rate * ch * bits // 8))
    if secs > MAX_SECONDS:
        raise SoundError('That file is %.0f minutes long: %d at most.' % (secs / 60, MAX_SECONDS // 60))
    return {'ext': 'wav', 'rate': rate, 'channels': ch, 'seconds': round(secs, 2)}


def _run(exe, args, timeout=600):
    work = tempfile.mkdtemp(prefix='skyforge-xwm-')
    try:
        return work, subprocess.run([exe] + args(work), cwd=work, capture_output=True, timeout=timeout,
                                    creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        shutil.rmtree(work, ignore_errors=True)
        raise SoundError('xwmaencode took too long.')
    except OSError as e:
        shutil.rmtree(work, ignore_errors=True)
        raise SoundError('xwmaencode couldn\'t be run (%s).' % e)


def convert(game_dir, src, dst, music=False):
    """src (.wav) encoded to xWMA, or src (.xwm) decoded to .wav, written to dst. Runs on a copy in a temporary
    folder. Raises SoundError when the tool isn't there or makes nothing."""
    exe = encoder(game_dir)
    if not exe:
        raise SoundError('The Creation Kit\'s xwmaencode isn\'t installed (Tools\\Audio in the game\'s folder).')
    to_xwm = not src.lower().endswith('.xwm')
    bitrate = ['-b', '192000' if music else '96000'] if to_xwm else []
    a, b = ('in.wav', 'out.xwm') if to_xwm else ('in.xwm', 'out.wav')

    def args(work):
        shutil.copyfile(src, os.path.join(work, a))
        return bitrate + [a, b]
    work, r = _run(exe, args)
    try:
        out = os.path.join(work, b)
        if (not os.path.isfile(out) or os.path.getsize(out) < 44) and bitrate:
            shutil.rmtree(work, ignore_errors=True)         # (a bitrate this rate can't take: its own fallback)
            bitrate = []
            work, r = _run(exe, args)
            out = os.path.join(work, b)
        if not os.path.isfile(out) or os.path.getsize(out) < 44:
            said = (r.stdout + r.stderr).decode('cp1252', 'replace').strip().splitlines()
            raise SoundError('xwmaencode made nothing' + (': ' + said[-1] if said else '') + '.')
        os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
        shutil.copyfile(out, dst)
        return dst
    finally:
        shutil.rmtree(work, ignore_errors=True)


def safe_name(filename):
    """A file name the game and an archive take: its stem, letters, digits, _ and - only."""
    stem = os.path.splitext(os.path.basename(str(filename or '')))[0]
    stem = re.sub(r'[^A-Za-z0-9_-]+', '_', stem).strip('_')[:60]
    return stem or 'Sound'


def folder(kind, plugin):
    """Where a plugin's own sounds or music go, under Data: ('Sound', 'FX', <plugin>) or ('Music', <plugin>)."""
    stem = safe_name(plugin)
    return ('Music', stem) if kind == 'music' else ('Sound', 'FX', stem)


def source_dir():
    d = os.path.join(home.HOME, 'cache', 'sound-src')
    os.makedirs(d, exist_ok=True)
    return d


def _made_path():
    return os.path.join(home.HOME, 'cache', 'sound-made.json')


def made():
    try:
        return set(json.load(open(_made_path(), encoding='utf-8')))
    except (OSError, ValueError):
        return set()


def free_name(data_dir, kind, plugin, name, ext, taken=()):
    """name, or name_2, name_3…: one no other file in the folder (not Skyforge's) and no other import holds."""
    sub = folder(kind, plugin)
    mine = made()
    base, n = name, 1
    while True:
        rel = '\\'.join(sub + ('%s.%s' % (name, ext),))
        p = os.path.join(data_dir, *rel.split('\\'))
        if rel.lower() not in {t.lower() for t in taken} and (not os.path.exists(p) or p.lower() in mine):
            return rel
        n += 1
        name = '%s_%d' % (base, n)


def write_files(data_dir, entries, warnings):
    """Each import's file copied from the cache to data_dir\\<its file> (as its record names it). Never over a file
    Skyforge didn't make; the list is kept in cache/sound-made.json. Returns how many were written."""
    mine = made()
    n = 0
    for e in entries:
        src, rel = e.get('src'), e.get('file')
        if not src or not rel:
            continue
        dst = os.path.join(data_dir, *rel.split('\\'))
        if not os.path.isfile(src):
            warnings.append('%s wasn\'t written: its copy in Skyforge\'s cache is gone.' % rel)
            continue
        if os.path.exists(dst) and dst.lower() not in mine:
            warnings.append('%s is already there and isn\'t Skyforge\'s: left as it was.' % rel)
            continue
        if os.path.exists(dst) and open(dst, 'rb').read() == open(src, 'rb').read():
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        mine.add(dst.lower())
        n += 1
    if n:
        os.makedirs(os.path.dirname(_made_path()), exist_ok=True)
        home.write_json(_made_path(), sorted(mine), 0)
    return n

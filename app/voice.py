"""Voices for dialogue lines, and their lip files.

A line's voice is a recording the user chooses (a .wav) or, as a stand-in until one is recorded, Windows' own speech
(System.Speech, through PowerShell, written to a file: nothing is played and no window opens). Kept in Skyforge's
cache (cache/voice-src) until Save, which copies it where the game looks for it and makes its .lip beside it.

Lip files come from Bethesda's own LipGenerator (the Creation Kit's Tools\\LipGen\\LipGenerator, a console program,
with FonixData.cdf beside it): `LipGenerator <wav> "<text>"` writes <wav name>.lip next to the wav. It's copied once
into cache/lipgen and run there on a copy of the wav in a temporary folder (it also leaves a 16 kHz copy in the folder
it runs in), so nothing is written into the game's folders. Measured 28 Nov 2026: 1.1 s for a 4.6 s line."""
import os
import shutil
import struct
import subprocess
import tempfile

import bsa
import home
import tes4
import hostos

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
RATE = 44100


class VoiceError(ValueError):
    pass


def lip_tool(game_dir):
    """The LipGenerator folder of the Creation Kit's tools beside the game, or None (also off Windows when there's
    no Proton or Wine to run it)."""
    if not hostos.windows():
        d = hostos.ci_path(game_dir, 'Tools/LipGen/LipGenerator')
        ok = d and hostos.ci_path(d, 'LipGenerator.exe') and hostos.ci_path(d, 'FonixData.cdf')
        return d if ok and hostos.can_run_windows(os.path.join(game_dir, 'Data')) else None
    d = os.path.join(game_dir, 'Tools', 'LipGen', 'LipGenerator')
    if os.path.isfile(os.path.join(d, 'LipGenerator.exe')) and os.path.isfile(os.path.join(d, 'FonixData.cdf')):
        return d
    return None


def _tool_copy(game_dir):
    src = lip_tool(game_dir)
    if not src:
        return None
    dst = os.path.join(home.HOME, 'cache', 'lipgen')
    for f in ('LipGenerator.exe', 'FonixData.cdf'):
        a, b = hostos.ci_path(src, f) or os.path.join(src, f), os.path.join(dst, f)
        if not os.path.isfile(b) or os.path.getsize(b) != os.path.getsize(a):
            os.makedirs(dst, exist_ok=True)
            shutil.copy2(a, b)
    return dst


def make_lip(game_dir, wav, text, timeout=120):
    """The .lip bytes for this wav and what it says. Raises VoiceError (with why) when it can't be made."""
    tool = _tool_copy(game_dir)
    if not tool:
        raise VoiceError('The Creation Kit\'s LipGenerator isn\'t installed (Tools\\LipGen in the game\'s folder).')
    work = tempfile.mkdtemp(prefix='skyforge-lip-')
    try:
        src = os.path.join(work, 'line.wav')
        shutil.copy2(wav, src)
        text = ' '.join(str(text or '').replace('"', "'").split()) or '...'
        if hostos.windows():
            r = subprocess.run([os.path.join(tool, 'LipGenerator.exe'), src, text], cwd=work, capture_output=True,
                               timeout=timeout, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        else:                               # (through the game's Proton or Wine; the wav as a Z:\ path)
            try:
                r = hostos.run_windows(os.path.join(tool, 'LipGenerator.exe'), [hostos.win_path(src), text],
                                       data_dir=os.path.join(game_dir, 'Data'), cwd=work, capture_output=True,
                                       timeout=timeout, stdin=subprocess.DEVNULL)
            except hostos.NoRunner as e:
                raise VoiceError(str(e))
        out = os.path.join(work, 'line.lip')
        if not os.path.isfile(out) or os.path.getsize(out) < 8:
            said = (r.stdout or b'').decode('cp1252', 'replace').strip().splitlines()
            raise VoiceError('LipGenerator made no lip file' + (': ' + said[-1] if said else '') + '.')
        return open(out, 'rb').read()
    except subprocess.TimeoutExpired:
        raise VoiceError('LipGenerator took too long.')
    finally:
        shutil.rmtree(work, ignore_errors=True)


def check_wav(b):
    """A recording the game and LipGenerator take: a RIFF WAVE of 16-bit PCM. Returns (rate, channels, seconds)."""
    if len(b) < 44 or b[:4] != b'RIFF' or b[8:12] != b'WAVE':
        raise VoiceError('That isn\'t a .wav file.')
    p, fmt, data = 12, None, None
    while p + 8 <= len(b):
        tag, size = b[p:p + 4], struct.unpack_from('<I', b, p + 4)[0]
        if tag == b'fmt ':
            fmt = struct.unpack_from('<HHIIHH', b, p + 8)
        elif tag == b'data':
            data = size
        p += 8 + size + (size & 1)
    if not fmt or data is None:
        raise VoiceError('That .wav has no sound in it.')
    codec, ch, rate, _bps, _align, bits = fmt
    if codec != 1 or bits != 16:
        raise VoiceError('Use a 16-bit PCM .wav (that one is %s, %d-bit).' % ('PCM' if codec == 1 else 'compressed', bits))
    secs = data / float(rate * ch * 2)
    if secs > 90:
        raise VoiceError('That line is %.0f seconds long: lip files can be made for 90 seconds at most.' % secs)
    return rate, ch, secs


def speak(text, path, female=False):
    """Windows' own voice saying text, written to path as a 44.1 kHz 16-bit mono wav (nothing played, no window).
    Linux: eSpeak NG (or eSpeak) when installed, a 22.05 kHz 16-bit mono wav; else VoiceError."""
    if not hostos.windows():
        return _espeak(text, path, female)
    ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
          "try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::%s) } catch {}; "
          "$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(%d, "
          "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono); "
          "$s.SetOutputToWaveFile($env:SKYFORGE_WAV, $f); $s.Speak($env:SKYFORGE_TEXT); $s.Dispose()") % (
        'Female' if female else 'Male', RATE)
    env = dict(os.environ, SKYFORGE_WAV=path, SKYFORGE_TEXT=str(text or '')[:2000])
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', ps], env=env,
                           capture_output=True, timeout=120, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise VoiceError('Windows\' speech couldn\'t be used here (%s).' % e)
    if not os.path.isfile(path) or os.path.getsize(path) < 100:
        raise VoiceError('Windows\' speech made no sound file: %s' % (r.stderr or b'').decode('cp1252', 'replace')[-200:])
    return path


def espeak_command(text, path, female=False):
    """The eSpeak command writing text to path, or None when neither espeak-ng nor espeak is installed."""
    name = hostos.speech()
    if name not in ('espeak-ng', 'espeak'):
        return None
    return [shutil.which(name) or name, '-v', 'en-us+f3' if female else 'en-us', '-s', '150', '-w', path,
            '--', str(text or '')[:2000]]


def _espeak(text, path, female):
    cmd = espeak_command(text, path, female)
    if not cmd:
        raise VoiceError('No speech here: install espeak-ng for spoken stand-ins, or use a recording.')
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise VoiceError('eSpeak couldn\'t be used here (%s).' % e)
    if not os.path.isfile(path) or os.path.getsize(path) < 100:
        raise VoiceError('eSpeak made no sound file: %s' % (r.stderr or b'').decode('utf-8', 'replace')[-200:])
    return path


def source_dir():
    d = os.path.join(home.HOME, 'cache', 'voice-src')
    os.makedirs(d, exist_ok=True)
    return d


# ---------- .xwm and .fuz: the game's own voice files ----------
# Every one of the game's 75,408 voice files (Skyrim - Voices_en0.bsa) is a .fuz: 'FUZE', version 1, the lip file's
# size, the lip file, then the sound as xWMA (a RIFF 'XWMA': WMA 2, 44.1 kHz mono, 32 kbps); 18 have no lip (size 0).
# xWMA is made and read back by Microsoft's xWMAEncode, which the Creation Kit puts in Tools\Audio (PCM in -> xWMA
# out, and the other way round; ~0.05-0.1 s a line). WMA can't reasonably be decoded with Python's standard library,
# so playing one of the game's lines goes through the same tool, into cache/voice-play.

FUZ_MAGIC = b'FUZE'


def xwma_tool(game_dir):
    """The Creation Kit's xWMAEncode (Tools\\Audio\\xwmaencode.exe beside the game), or None (also off Windows with
    no Proton or Wine to run it)."""
    p = hostos.ci_path(game_dir, 'Tools/Audio/xwmaencode.exe')
    if not p or not os.path.isfile(p):
        return None
    if not hostos.windows() and not hostos.can_run_windows(os.path.join(game_dir, 'Data')):
        return None
    return p


def _xwma_copy(game_dir):
    src = xwma_tool(game_dir)
    if not src:
        raise VoiceError('The Creation Kit\'s xWMAEncode isn\'t installed (Tools\\Audio in the game\'s folder).')
    dst = os.path.join(home.HOME, 'cache', 'xwma', 'xwmaencode.exe')
    if not os.path.isfile(dst) or os.path.getsize(dst) != os.path.getsize(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    return dst


def _xwma_run(game_dir, data, in_ext, out_ext, args=(), timeout=120):
    """xWMAEncode on a copy of data in a temporary folder: the bytes it made."""
    tool = _xwma_copy(game_dir)
    work = tempfile.mkdtemp(prefix='skyforge-xwma-')
    try:
        src, out = os.path.join(work, 'in' + in_ext), os.path.join(work, 'out' + out_ext)
        with open(src, 'wb') as f:
            f.write(data)
        try:
            if hostos.windows():
                r = subprocess.run([tool] + list(args) + [src, out], cwd=work, capture_output=True, timeout=timeout,
                                   creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
            else:
                r = hostos.run_windows(tool, list(args) + [hostos.win_path(src), hostos.win_path(out)],
                                       data_dir=os.path.join(game_dir, 'Data'), cwd=work, capture_output=True,
                                       timeout=timeout, stdin=subprocess.DEVNULL)
        except hostos.NoRunner as e:
            raise VoiceError(str(e))
        except subprocess.TimeoutExpired:
            raise VoiceError('xWMAEncode took too long.')
        if not os.path.isfile(out) or os.path.getsize(out) < 44:
            said = (r.stdout or b'').decode('cp1252', 'replace').strip().splitlines()
            raise VoiceError('xWMAEncode made nothing' + (': ' + said[-1] if said else '') + '.')
        return open(out, 'rb').read()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def wav_info(b):
    """(rate, channels) of a wav's fmt chunk, or (0, 0)."""
    p = 12
    while p + 8 <= len(b):
        tag, size = b[p:p + 4], struct.unpack_from('<I', b, p + 4)[0]
        if tag == b'fmt ' and size >= 16:
            _c, ch, rate = struct.unpack_from('<HHI', b, p + 8)
            return rate, ch
        p += 8 + size + (size & 1)
    return 0, 0


def wav_to_xwm(game_dir, wav):
    """A wav (path or bytes) as xWMA bytes: 32 kbps for 44.1 kHz mono, as the game's own lines are (xWMAEncode's
    own choice for anything else)."""
    b = open(wav, 'rb').read() if isinstance(wav, str) else bytes(wav)
    rate, ch = wav_info(b)
    return _xwma_run(game_dir, b, '.wav', '.xwm', ['-b', '32000'] if (rate, ch) == (44100, 1) else [])


def xwm_to_wav(game_dir, xwm):
    """xWMA bytes back to a 16-bit PCM wav (bytes)."""
    return _xwma_run(game_dir, bytes(xwm), '.xwm', '.wav')


def fuz_pack(lip, xwm):
    """A .fuz from a lip file (bytes, may be empty) and an xWMA sound (bytes)."""
    lip, xwm = bytes(lip or b''), bytes(xwm)
    if xwm[:4] != b'RIFF' or xwm[8:12] != b'XWMA':
        raise VoiceError('That sound isn\'t xWMA.')
    return FUZ_MAGIC + struct.pack('<II', 1, len(lip)) + lip + xwm


def fuz_unpack(b):
    """(lip bytes, xWMA bytes) of a .fuz."""
    b = bytes(b)
    if len(b) < 12 or b[:4] != FUZ_MAGIC:
        raise VoiceError('That isn\'t a .fuz file.')
    _v, n = struct.unpack_from('<II', b, 4)
    if 12 + n > len(b):
        raise VoiceError('That .fuz is cut short.')
    return b[12:12 + n], b[12 + n:]


def make_fuz(game_dir, wav, lip=b''):
    """A .fuz (bytes) for a wav (path or bytes) and its lip file (bytes, or b'' for none)."""
    return fuz_pack(lip, wav_to_xwm(game_dir, wav))


def playable(game_dir, data, ext):
    """A voice file the page can play: a wav as it is; an .xwm or .fuz decoded (xWMAEncode) into cache/voice-play,
    kept by its content so it's decoded once. Returns wav bytes; VoiceError when it can't be."""
    import hashlib
    ext = ext.lower().lstrip('.')
    if ext == 'wav':
        return bytes(data)
    xwm = fuz_unpack(data)[1] if ext == 'fuz' else bytes(data)
    if xwm[:4] == b'RIFF' and xwm[8:12] == b'WAVE':
        return xwm
    d = os.path.join(home.HOME, 'cache', 'voice-play')
    p = os.path.join(d, hashlib.sha1(xwm).hexdigest()[:20] + '.wav')
    if os.path.isfile(p):
        return open(p, 'rb').read()
    wav = xwm_to_wav(game_dir, xwm)
    os.makedirs(d, exist_ok=True)
    with open(p, 'wb') as f:
        f.write(wav)
    return wav


# ---------- where the game's own lines' voices are ----------

def line_name(quest_edid, topic_edid, formid, n):
    """A voice file's name without its extension, as the CK names it: <quest>_<topic>_<form ID, mod byte
    00>_<response number>; when quest and topic editor IDs come to more than 25 letters, the quest is cut to 10
    and the topic to what's left of the 25 (measured: 34,164 of the game's 34,204 Skyrim.esm names; the other 40
    are topics that have no editor ID now)."""
    q, t = quest_edid or '', topic_edid or ''
    if len(q) + len(t) > 25:
        q = q[:10]
        t = t[:25 - len(q)]
    return '%s_%s_%08X_%d' % (q, t, formid & 0xFFFFFF, n or 1)


def voice_index(gd):
    """{(plugin, form ID's low 24 bits): {response number: {voice type folder: path under Data without extension}}}
    of every voice file the game has (its archives, then loose files under Sound\\Voice), read once per GameData.
    Names as the files have them (lower case in the archives)."""
    got = getattr(gd, '_voice_index', None)
    if got is not None:
        return got
    out = {}

    def add(rel):
        rel = rel.replace('/', '\\')
        low = rel.lower()
        if not low.startswith('sound\\voice\\') or not low.endswith(('.fuz', '.xwm', '.wav')):
            return
        parts = rel.split('\\')
        if len(parts) != 5:
            return
        bits = parts[4][:-4].rsplit('_', 2)
        if len(bits) != 3:
            return
        try:
            fid, n = int(bits[1], 16), int(bits[2])
        except ValueError:
            return
        out.setdefault((parts[2].lower(), fid & 0xFFFFFF), {}).setdefault(n, {}).setdefault(parts[3], rel[:-4])
    for a in gd.archives():
        for rel in a.files:
            if rel.startswith('sound\\voice\\'):
                add(rel)
    root = hostos.ci_path(gd.data_dir, 'Sound/Voice')
    for d, _dirs, fs in os.walk(root) if root else ():
        for f in fs:
            add(os.path.relpath(os.path.join(d, f), gd.data_dir))
    gd._voice_index = out
    return out


def npc_voice_type(gd, npc, depth=4):
    """A person's voice type's editor ID (following a template that gives its traits), or None."""
    if npc not in gd.forms or gd.forms[npc][1].tag != 'NPC_' or depth == 0:
        return None
    j, _r = gd.forms[npc]
    f = gd.fields(npc)
    acbs = f.get('ACBS', b'')
    if len(acbs) >= 20 and struct.unpack_from('<H', acbs, 18)[0] & 0x1 and len(f.get('TPLT', b'')) == 4:
        got = npc_voice_type(gd, gd.to_global(j, struct.unpack('<I', f['TPLT'])[0]), depth - 1)
        if got:
            return got
    if len(f.get('VTCK', b'')) == 4:
        return gd.edid(gd.to_global(j, struct.unpack('<I', f['VTCK'])[0])) or None
    return None


def _speaker_types(gd, i, fields):
    """Voice type editor IDs of a game response's speakers (GetIsID <someone>, or its speaker), templates followed."""
    out = []
    for t, b in fields:
        v = None
        if t == 'CTDA' and len(b) >= 16 and struct.unpack_from('<H', b, 8)[0] == 72 and b[0] >> 5 == 0:
            v = struct.unpack_from('<I', b, 12)[0]
        elif t == 'ANAM' and len(b) == 4:
            v = struct.unpack('<I', b)[0]
        if v:
            vt = npc_voice_type(gd, gd.to_global(i, v))
            if vt and vt not in out:
                out.append(vt)
    return out


def game_line_files(gd, fid):
    """Where the game looks for a response's voice files: {response number: {voice type folder: path under Data
    without extension}}. The game's own files say it for the lines it voices (every voice type it ships); for one it
    doesn't, the speakers' voice types (GetIsID, its speaker) with the CK's file name."""
    origin = os.path.basename(gd.plugins[fid >> 24].path)
    i, _rec = gd.forms[fid]
    fields = list(tes4.iter_subrecords(gd.plugins[i].data(gd.forms[fid][1])))
    got = voice_index(gd).get((origin.lower(), fid & 0xFFFFFF))
    if got:
        # (the lines the record has as it wins now: one a plugin added to the game's response is named as its
        # siblings; a tester, 5 Dec 2026: after Save the added line lost its play button, the game's files knowing
        # only the game's own lines)
        return with_record({n: dict(v) for n, v in got.items()}, fields)
    types = _speaker_types(gd, i, fields)
    dial = gd.info_topic.get(fid)
    if not types or dial is None:
        return {}
    df = gd.fields(dial)
    qn = struct.unpack('<I', df['QNAM'])[0] if len(df.get('QNAM', b'')) == 4 else 0
    quest = gd.edid(gd.to_global(gd.forms[dial][0], qn)) if qn else ''
    nums = [b[12] for t, b in fields if t == 'TRDT' and len(b) >= 13] or [1]
    return {n or 1: {vt: '\\'.join(('Sound', 'Voice', origin, vt, line_name(quest, gd.edid(dial), fid, n)))
                     for vt in types} for n in nums}


def with_lines(files, rows):
    """game_line_files' answer for a response whose lines were changed here (rows: its edited TRDT rows, or None): a
    line added gets its own file name, as its siblings' with its number, for the voice types they're said in; a line
    taken out has none (a tester, 5 Dec 2026: an added line had no play button, so no voice could be given to it)."""
    if not files or not isinstance(rows, list):
        return files
    files = dict(files)
    like = files[min(files)]                    # (a sibling: same quest, topic and form ID; only the number differs)
    nums = []
    for k, row in enumerate(rows):
        n = int((row or {}).get('number') or k + 1)
        nums.append(n)
        if n not in files:
            files[n] = {vt: stem[:stem.rfind('_')] + '_%d' % n for vt, stem in like.items()}
    return {n: v for n, v in files.items() if n in nums}


def with_record(files, fields):
    """with_lines for a record's own TRDT fields (its lines as they are in the file that wins)."""
    rows = [{'number': b[12] or k + 1} for k, b in enumerate(b for t, b in fields if t == 'TRDT' and len(b) >= 13)]
    return with_lines(files, rows) if rows else files


def find_voice(gd, rel_stem, archives_only=False):
    """The game's file for a voice path without its extension: (bytes, extension) of the one there (.fuz, then
    .xwm, then .wav; loose before archives, as GameData.read_file), or None. archives_only: the game's own as it
    ships, whatever is loose over it."""
    for ext in ('fuz', 'xwm', 'wav'):
        rel = rel_stem + '.' + ext
        try:
            if not archives_only:
                return gd.read_file(rel), ext
            low = bsa.norm(rel)
            for a in reversed(gd.archives()):
                if low in a.files:
                    return a.read(low), ext
        except (FileNotFoundError, OSError, KeyError):
            continue
    return None

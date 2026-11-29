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

import home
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

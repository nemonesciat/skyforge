"""Skyrim's own settings: Skyrim.ini and SkyrimPrefs.ini (Documents/My Games/Skyrim Special Edition), read and
changed in place.

The page shows the well-known settings in plain words, grouped (Screen, Graphics, Distance, Controls, Interface and
game, Sound), and every other line the files hold under All settings with its real name. A change rewrites only the
lines it changes (comments, order and the rest kept), adds a key that isn't there to its section, and keeps the
file as it was in backups/ini first. Nothing is written while Skyrim runs or while Play here has the files changed
(they'd be put back over it when the game closes)."""
import os
import re
import shutil
import time

import home
import playtest

FILES = ('SkyrimPrefs.ini', 'Skyrim.ini')
HIDDEN_SECTIONS = {'bethesda.net'}          # (account IDs: nothing to set by hand)

# (file, section, key, label, kind, extra, tip). kind: bool | int | float | choice | text
KNOWN = [
    ('Screen', [
        ('SkyrimPrefs.ini', 'Display', 'iSize W', 'Width', 'int', {'min': 640, 'max': 7680}, 'Screen width in pixels'),
        ('SkyrimPrefs.ini', 'Display', 'iSize H', 'Height', 'int', {'min': 480, 'max': 4320}, 'Screen height in pixels'),
        ('SkyrimPrefs.ini', 'Display', 'bFull Screen', 'Full screen', 'bool', {}, 'Exclusive full screen'),
        ('SkyrimPrefs.ini', 'Display', 'bBorderless', 'Borderless window', 'bool', {}, 'A window without a frame (with full screen off: fills the screen, quick to alt-tab)'),
        ('SkyrimPrefs.ini', 'Display', 'iVSyncPresentInterval', 'Vertical sync', 'choice', {'choices': [[0, 'Off'], [1, 'On']]}, 'Caps the frame rate to the screen\'s; off can make the game run too fast'),
        ('SkyrimPrefs.ini', 'Display', 'fGamma', 'Brightness (gamma)', 'float', {'min': 0.5, 'max': 1.5, 'step': 0.05}, ''),
    ]),
    ('Graphics', [
        ('SkyrimPrefs.ini', 'Display', 'iShadowMapResolution', 'Shadow detail', 'choice', {'choices': [[1024, 'Low (1024)'], [2048, 'Medium (2048)'], [4096, 'High (4096)'], [8192, 'Ultra (8192)']]}, 'Sharper shadows cost video memory'),
        ('SkyrimPrefs.ini', 'Display', 'fShadowDistance', 'Shadow distance', 'float', {'min': 1000, 'max': 20000, 'step': 500}, 'How far away things still cast shadows'),
        ('SkyrimPrefs.ini', 'Display', 'bUseTAA', 'Anti-aliasing (TAA)', 'bool', {}, 'Smooths edges; slightly softer image'),
        ('SkyrimPrefs.ini', 'Display', 'bFXAAEnabled', 'Anti-aliasing (FXAA)', 'bool', {}, 'The cheaper, blurrier kind; use one or the other'),
        ('SkyrimPrefs.ini', 'Display', 'bSAOEnable', 'Ambient occlusion', 'bool', {}, 'Soft shadows in corners and creases'),
        ('SkyrimPrefs.ini', 'Display', 'bVolumetricLightingEnable', 'God rays', 'bool', {}, 'Volumetric light shafts'),
        ('SkyrimPrefs.ini', 'Display', 'iVolumetricLightingQuality', 'God ray quality', 'choice', {'choices': [[0, 'Low'], [1, 'Medium'], [2, 'High']]}, ''),
        ('SkyrimPrefs.ini', 'Display', 'bScreenSpaceReflectionEnabled', 'Reflections', 'bool', {}, 'Screen-space reflections on wet and shiny surfaces'),
        ('SkyrimPrefs.ini', 'Display', 'bEnableImprovedSnow', 'Improved snow', 'bool', {}, 'The Special Edition\'s snow shader'),
        ('SkyrimPrefs.ini', 'Display', 'bTreesReceiveShadows', 'Shadows on trees', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Display', 'bDrawLandShadows', 'Shadows on the ground from distant land', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Imagespace', 'bDoDepthOfField', 'Depth of field', 'bool', {}, 'Blurs what\'s far away'),
        ('SkyrimPrefs.ini', 'Imagespace', 'bLensFlare', 'Lens flare', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Water', 'bUseWaterReflections', 'Water reflections', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Water', 'bUseWaterRefractions', 'Water refraction', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Decals', 'bDecals', 'Decals', 'bool', {}, 'Blood splatter and marks on walls'),
        ('SkyrimPrefs.ini', 'Particles', 'iMaxDesired', 'Particles', 'int', {'min': 250, 'max': 7500}, 'How many particles (smoke, sparks, snow) at once'),
    ]),
    ('Distance', [
        ('SkyrimPrefs.ini', 'LOD', 'fLODFadeOutMultObjects', 'Objects', 'float', {'min': 1, 'max': 30, 'step': 0.5}, 'How far away objects are drawn in detail'),
        ('SkyrimPrefs.ini', 'LOD', 'fLODFadeOutMultActors', 'People and creatures', 'float', {'min': 1, 'max': 30, 'step': 0.5}, ''),
        ('SkyrimPrefs.ini', 'LOD', 'fLODFadeOutMultItems', 'Items', 'float', {'min': 1, 'max': 30, 'step': 0.5}, ''),
        ('SkyrimPrefs.ini', 'Grass', 'fGrassStartFadeDistance', 'Grass', 'float', {'min': 0, 'max': 18000, 'step': 500}, 'Where grass starts to fade'),
        ('SkyrimPrefs.ini', 'TerrainManager', 'fTreeLoadDistance', 'Trees', 'float', {'min': 10000, 'max': 150000, 'step': 5000}, ''),
        ('SkyrimPrefs.ini', 'TerrainManager', 'fBlockLevel0Distance', 'Near land detail', 'float', {'min': 20000, 'max': 120000, 'step': 5000}, 'Where the most detailed distant land ends'),
        ('SkyrimPrefs.ini', 'TerrainManager', 'fBlockLevel1Distance', 'Middle land detail', 'float', {'min': 30000, 'max': 180000, 'step': 5000}, ''),
        ('SkyrimPrefs.ini', 'TerrainManager', 'fBlockMaximumDistance', 'Far land', 'float', {'min': 100000, 'max': 500000, 'step': 10000}, ''),
    ]),
    ('Controls', [
        ('SkyrimPrefs.ini', 'Controls', 'fMouseHeadingSensitivity', 'Mouse sensitivity', 'float', {'min': 0.001, 'max': 0.05, 'step': 0.0005}, ''),
        ('SkyrimPrefs.ini', 'Controls', 'fGamepadHeadingSensitivity', 'Gamepad look sensitivity', 'float', {'min': 0.1, 'max': 2, 'step': 0.05}, ''),
        ('SkyrimPrefs.ini', 'Controls', 'bInvertYValues', 'Invert looking up and down', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Controls', 'bAlwaysRunByDefault', 'Always run', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'MAIN', 'bGamepadEnable', 'Gamepad', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Controls', 'bGamePadRumble', 'Gamepad rumble', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Interface', 'fMouseCursorSpeed', 'Menu cursor speed', 'float', {'min': 0.2, 'max': 3, 'step': 0.1}, ''),
    ]),
    ('Interface and game', [
        ('SkyrimPrefs.ini', 'GamePlay', 'iDifficulty', 'Difficulty', 'choice', {'choices': [[0, 'Novice'], [1, 'Apprentice'], [2, 'Adept'], [3, 'Expert'], [4, 'Master'], [5, 'Legendary']]}, ''),
        ('SkyrimPrefs.ini', 'MAIN', 'bCrosshairEnabled', 'Crosshair', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Interface', 'bShowCompass', 'Compass', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'GamePlay', 'bShowQuestMarkers', 'Quest markers', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'GamePlay', 'bShowFloatingQuestMarkers', 'Floating quest markers', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'MAIN', 'fHUDOpacity', 'HUD opacity', 'float', {'min': 0, 'max': 1, 'step': 0.05}, ''),
        ('SkyrimPrefs.ini', 'Interface', 'bDialogueSubtitles', 'Dialogue subtitles', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'Interface', 'bGeneralSubtitles', 'General subtitles', 'bool', {}, 'What people round you say'),
        ('SkyrimPrefs.ini', 'SaveGame', 'fAutosaveEveryXMins', 'Autosave every (minutes)', 'float', {'min': 0, 'max': 120, 'step': 5}, '0: never'),
        ('SkyrimPrefs.ini', 'MAIN', 'bSaveOnRest', 'Save on rest', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'MAIN', 'bSaveOnWait', 'Save on wait', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'MAIN', 'bSaveOnTravel', 'Save on fast travel', 'bool', {}, ''),
        ('SkyrimPrefs.ini', 'MAIN', 'bSaveOnPause', 'Save on pause', 'bool', {}, ''),
        ('Skyrim.ini', 'Display', 'fDefaultWorldFOV', 'Field of view (third person)', 'float', {'min': 60, 'max': 120, 'step': 1}, 'Added to Skyrim.ini if it isn\'t there'),
        ('Skyrim.ini', 'Display', 'fDefault1stPersonFOV', 'Field of view (first person hands)', 'float', {'min': 60, 'max': 120, 'step': 1}, 'Added to Skyrim.ini if it isn\'t there'),
        ('Skyrim.ini', 'General', 'sLanguage', 'Language', 'choice', {'choices': [[v, v.title()] for v in ('ENGLISH', 'FRENCH', 'GERMAN', 'ITALIAN', 'SPANISH', 'POLISH', 'RUSSIAN', 'JAPANESE', 'CHINESE')]}, 'Which Strings files the game reads'),
    ]),
    ('Sound', [
        ('SkyrimPrefs.ini', 'AudioMenu', 'fAudioMasterVolume', 'Master volume', 'float', {'min': 0, 'max': 1, 'step': 0.05}, ''),
        ('Skyrim.ini', 'Audio', 'fMusicDuckingSeconds', 'Music fades down over (s)', 'float', {'min': 0, 'max': 20, 'step': 0.5}, 'When something louder plays'),
    ]),
]
DEFAULTS = {('Skyrim.ini', 'display', 'fdefaultworldfov'): '70', ('Skyrim.ini', 'display', 'fdefault1stpersonfov'): '80'}


def folder():
    return os.path.dirname(playtest.ini_path())


def _parse(path):
    """[(section, [(key, value, line index)])], the lines."""
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            lines = f.read().splitlines()
    except OSError:
        return [], []
    sections, cur = [], None
    for n, ln in enumerate(lines):
        st = ln.strip()
        if st.startswith('[') and st.endswith(']'):
            cur = (st[1:-1], [])
            sections.append(cur)
        elif cur is not None and '=' in st and not st.startswith((';', '#')):
            k, v = st.split('=', 1)
            cur[1].append((k.strip(), v.strip(), n))
    return sections, lines


def busy_reason():
    if playtest.game_running():
        return 'Skyrim is running: close it first (it writes these files itself when it closes).'
    if os.path.exists(playtest.RESTORE):
        return 'Play here has Skyrim.ini changed until the game closes: change settings after that.'
    return None


def read():
    """{files: [{name, path, exists, sections: [{name, keys: [[key, value]]}]}], known: [...], busy}."""
    files = []
    for name in FILES:
        path = os.path.join(folder(), name)
        sections, _lines = _parse(path)
        files.append({'name': name, 'path': path, 'exists': os.path.exists(path),
                      'sections': [{'name': s, 'keys': [[k, v] for k, v, _n in keys]} for s, keys in sections
                                   if s.lower() not in HIDDEN_SECTIONS]})
    values = {}
    for f in files:
        for s in f['sections']:
            for k, v in s['keys']:
                values[(f['name'], s['name'].lower(), k.lower())] = v
    known = []
    for group, rows in KNOWN:
        items = []
        for fname, sec, key, label, kind, extra, tip in rows:
            v = values.get((fname, sec.lower(), key.lower()))
            default = DEFAULTS.get((fname, sec.lower(), key.lower()))
            if v is None and default is None:
                continue                            # (a setting this game's files don't have: left alone)
            items.append(dict(extra, file=fname, section=sec, key=key, label=label, kind=kind, tip=tip,
                              value=v if v is not None else default, missing=v is None))
        known.append({'group': group, 'items': items})
    return {'files': files, 'known': known, 'busy': busy_reason(), 'folder': folder(), 'last_saved': last_saved()}


# ---------- Put back: the files as they were before the last save (the owner, 29 Nov 2026: whatever's done by
# accident has a way back by hand) ----------
_BACKUP = re.compile(r'^(\d{4}-\d\d-\d\d \d{6}) (.+\.ini)$', re.I)


def last_saved():
    """The backups the last save made: {when: 'YYYY-MM-DD HHMMSS', files: [name…]}, or None."""
    keep = os.path.join(home.BACKUPS, 'ini')
    try:
        names = os.listdir(keep)
    except OSError:
        return None
    by = {}
    for n in names:
        m = _BACKUP.match(n)
        if m and m.group(2) in FILES:
            by.setdefault(m.group(1), []).append(m.group(2))
    if not by:
        return None
    when = max(by)
    return {'when': when, 'files': sorted(by[when])}


def put_back():
    """Each file the last save changed put back as it was before it (the file as it is now kept in backups/ini first,
    as '<time> <name> (before put back)'). {when, files}."""
    why = busy_reason()
    if why:
        raise ValueError(why)
    ls = last_saved()
    if not ls:
        raise ValueError('Skyforge hasn\'t saved Skyrim\'s settings yet: there\'s nothing to put back.')
    keep = os.path.join(home.BACKUPS, 'ini')
    stamp = time.strftime('%Y-%m-%d %H%M%S')
    for name in ls['files']:
        path = os.path.join(folder(), name)
        if os.path.exists(path):
            shutil.copy2(path, os.path.join(keep, '%s %s (before put back)' % (stamp, name)))
        src = os.path.join(keep, '%s %s' % (ls['when'], name))
        with open(src, 'rb') as fh:
            data = fh.read()
        tmp = path + '.skyforge-tmp'
        with open(tmp, 'wb') as fh:
            fh.write(data)
        os.replace(tmp, path)
    return ls


def _fmt(old, new):
    """A value written as the game writes it: floats with as many decimals as the line had."""
    new = str(new).strip()
    if old is not None and re.fullmatch(r'-?\d+\.\d+', old.strip()) and re.fullmatch(r'-?\d+(\.\d+)?', new):
        return '%.*f' % (len(old.strip().split('.')[1]), float(new))
    return new


def write(body):
    """body: {changes: [{file, section, key, value}]}. Backs each file up first; returns what changed."""
    why = busy_reason()
    if why:
        raise ValueError(why)
    by_file = {}
    for c in body.get('changes', []):
        if c['file'] not in FILES:
            raise ValueError('%s isn\'t one of Skyrim\'s settings files.' % c['file'])
        if '\n' in str(c['value']) or '\n' in c['key'] or '\n' in c['section']:
            raise ValueError('A setting can\'t hold a line break.')
        by_file.setdefault(c['file'], []).append(c)
    done = []
    for name, changes in by_file.items():
        path = os.path.join(folder(), name)
        sections, lines = _parse(path)
        if os.path.exists(path):
            keep = os.path.join(home.BACKUPS, 'ini')
            os.makedirs(keep, exist_ok=True)
            shutil.copy2(path, os.path.join(keep, '%s %s' % (time.strftime('%Y-%m-%d %H%M%S'), name)))
        index = {(s.lower(), k.lower()): (k, v, n) for s, keys in sections for k, v, n in keys}
        adds = {}
        for c in changes:
            hit = index.get((c['section'].lower(), c['key'].lower()))
            if hit:
                k, v, n = hit
                new = _fmt(v, c['value'])
                if new != v:
                    lines[n] = '%s=%s' % (k, new)
                    done.append('%s [%s] %s=%s' % (name, c['section'], k, new))
            else:
                adds.setdefault(c['section'], []).append('%s=%s' % (c['key'], str(c['value']).strip()))
                done.append('%s [%s] %s=%s (added)' % (name, c['section'], c['key'], c['value']))
        for sec, new_lines in adds.items():
            at = None
            for n, ln in enumerate(lines):
                if ln.strip().lower() == '[%s]' % sec.lower():
                    at = n + 1
                    while at < len(lines) and not lines[at].strip().startswith('['):
                        at += 1
                    while at > n + 1 and not lines[at - 1].strip():
                        at -= 1
                    break
            if at is None:
                lines += ['[%s]' % sec] + new_lines
            else:
                lines[at:at] = new_lines
        tmp = path + '.skyforge-tmp'
        with open(tmp, 'w', encoding='utf-8', newline='\r\n') as f:
            f.write('\n'.join(lines) + '\n')
        os.replace(tmp, path)
    return {'changed': done}

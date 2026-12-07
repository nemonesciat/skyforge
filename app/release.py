"""Get ready to share (after MWWS's release.py): what a plugin holds, and a zip laid out for mod managers (the files
at the archive's root, as in Data: the plugin, its SEQ, its voice files, the scripts it uses, compiled and their
sources), with a readme and Nexus text. Written into Skyforge's own releases folder, never into Data."""
import collections
import os
import time
import zipfile

import bsawrite
import gamedata
import home
import hostos
import tes4
import vmad

# record fields that name a mesh or a texture (a loose one in Data that a record of the plugin names is packed too)
ASSET_FIELDS = {'MODL', 'MOD2', 'MOD3', 'MOD4', 'MOD5', 'DMDL', 'ICON', 'ICO2', 'MICO', 'MIC2', 'TX00', 'TX01', 'TX02',
                'TX03', 'TX04', 'TX05', 'TX06', 'TX07', 'NAM1', 'ANAM'}

# a sound descriptor's files, a music track's file and finale (named with Data\ in front, as the game's are)
SOUND_FIELDS = {'ANAM': ('SNDR', 'MUST'), 'BNAM': ('MUST',)}

KIND = {'WEAP': 'weapons', 'ARMO': 'armour', 'BOOK': 'books', 'MISC': 'misc items', 'NPC_': 'people', 'QUST': 'quests',
        'DIAL': 'topics', 'INFO': 'lines of dialogue', 'CELL': 'cells', 'REFR': 'placed things', 'ACHR': 'placed people',
        'LAND': 'ground', 'WRLD': 'worldspaces', 'CONT': 'containers', 'LVLI': 'leveled lists', 'COBJ': 'recipes',
        'SPEL': 'spells', 'ALCH': 'potions', 'ENCH': 'enchantments', 'DLBR': 'dialogue branches', 'SCEN': 'scenes',
        'PACK': 'AI packages', 'KYWD': 'keywords', 'FLST': 'form lists', 'GLOB': 'globals', 'LIGH': 'lights',
        'SNDR': 'sound descriptors', 'SOUN': 'sound markers', 'MUST': 'music tracks', 'MUSC': 'music types'}


def summary(data_dir, name):
    """What the plugin holds: its header, masters, and its records by kind (new ones and changes to others')."""
    p = tes4.PluginFile(os.path.join(data_dir, name))
    try:
        own = len(p.header['masters'])
        new, changed = collections.Counter(), collections.Counter()
        scripts, assets = set(), set()
        for rec, _path in p.walk():
            (new if (rec.formid >> 24) >= own else changed)[rec.tag] += 1
            for t, b in tes4.iter_subrecords(p.data(rec)):
                if t in ASSET_FIELDS and 4 < len(b) < 300 and b.endswith(b'\0'):
                    v = b[:-1].decode('cp1252', 'replace').replace('/', '\\').lower()
                    if v.endswith(('.nif', '.dds')) and v.isprintable():
                        assets.add(('meshes\\' if v.endswith('.nif') else 'textures\\') + v
                                   if not v.startswith(('meshes\\', 'textures\\')) else v)
                if rec.tag in SOUND_FIELDS.get(t, ()) and 4 < len(b) < 300:
                    v = b.rstrip(b'\0').decode('cp1252', 'replace').replace('/', '\\').lower().lstrip('\\')
                    v = v[5:] if v.startswith('data\\') else v
                    if v.endswith(('.wav', '.xwm')) and v.isprintable():
                        assets.add(v)       # (a file a sound descriptor or music track names: Sound\FX\…, Music\…)
            b = p.fields(rec).get('VMAD')
            if b:
                d = vmad.decode(b, lambda v: v, lambda v: '', rec.tag)
                if d:
                    scripts.update(s['name'] for s in d['scripts'])
                    for a in (d.get('quest') or {}).get('aliases') or []:      # (Blocks and the quest flow use aliases)
                        scripts.update(s['name'] for s in a.get('scripts') or [])
                    for k in ('quest', 'info', 'scene'):
                        part = d.get(k) or {}
                        if part.get('file'):
                            scripts.add(part['file'])
        return {'name': name, 'author': p.header.get('author', ''), 'description': p.header.get('description', ''),
                'masters': p.header['masters'], 'light': p.light, 'version': p.header.get('version', 0),
                'new': dict(new), 'changed': dict(changed), 'scripts': sorted(scripts), 'assets': sorted(assets)}
    finally:
        p.close()


ONE = {'lines of dialogue': 'line of dialogue', 'people': 'person', 'placed people': 'placed person', 'armour': 'armour',
       'ground': 'ground', 'misc items': 'misc item', 'AI packages': 'AI package'}


def _words(counts):
    def name(t, n):
        w = KIND.get(t, t)
        return w if n != 1 else ONE.get(w, w[:-1] if w.endswith('s') else w)
    return ', '.join('%d %s' % (n, name(t, n)) for t, n in sorted(counts.items(), key=lambda x: -x[1]))


def files(data_dir, name, scripts, assets=(), script_dirs=()):
    """The files that go with the plugin, as (path on disk, path in the archive): only ones that exist loose in Data
    (a script of the game's own, in its archives, isn't packed); meshes and textures its records name, when loose.
    data_dir is the plugin's folder (its mod folder, through MO2); script_dirs: more folders its scripts may be in
    after that one (MO2's overwrite, where scripts compiled before the plugin had a name went)."""
    stem = os.path.splitext(name)[0]
    out = [(os.path.join(data_dir, name), name)]
    for a in assets:
        # (a sound named .wav may be there as .xwm, as the game's music is, and the other way round; records name
        # them in lower case: Linux tells case apart)
        alt = (a[:-4] + '.xwm') if a.endswith('.wav') else (a[:-4] + '.wav') if a.endswith('.xwm') else None
        for x in (a, alt) if alt else (a,):
            p = hostos.ci_path(data_dir, x)
            if p and os.path.isfile(p):
                out.append((p, x.replace('\\', '/')))
                break
    seq = os.path.join(data_dir, 'SEQ', gamedata.seq_name(name))      # (cut at the first dot, as the game reads it)
    if os.path.isfile(seq):
        out.append((seq, 'SEQ/' + gamedata.seq_name(name)))
    voice = os.path.join(data_dir, 'Sound', 'Voice', name)
    for root, _dirs, fs in os.walk(voice):
        for f in fs:
            p = os.path.join(root, f)
            out.append((p, os.path.relpath(p, data_dir).replace('\\', '/')))
    for rel in game_voices(name):       # (voices given to the game's own lines, at the game's paths)
        p = os.path.join(data_dir, rel)
        if os.path.isfile(p):
            out.append((p, rel))
    import lodserve
    out += lodserve.plugin_files(data_dir, name)         # (distant land Skyforge made for its worldspaces)
    import waterflow
    out += waterflow.plugin_files(data_dir, name)        # (water flow maps painted for it)
    for s in scripts:
        for folder, arc in (('Scripts', 'Scripts/%s.pex'), (os.path.join('Source', 'Scripts'), 'Source/Scripts/%s.psc')):
            ext = '.pex' if arc.endswith('.pex') else '.psc'
            for root in (data_dir,) + tuple(script_dirs):
                p = hostos.ci_path(root, os.path.join(folder, s + ext))
                if p and os.path.isfile(p):
                    out.append((p, arc % s))
                    break
    return out


def readme(info, version='1.0'):
    lines = [info['name'][:-4] if info['name'].lower().endswith(('.esp', '.esm', '.esl')) else info['name'],
             'Version %s%s' % (version, (' by ' + info['author']) if info['author'] else ''), '']
    if info['description']:
        lines += [info['description'], '']
    if info['new']:
        lines.append('Adds: ' + _words(info['new']) + '.')
    if info['changed']:
        lines.append('Changes: ' + _words(info['changed']) + ' of the game or other mods.')
    lines += ['', 'Requires: ' + ', '.join(info['masters']), '',
              'Install: with a mod manager, or copy the files into Skyrim Special Edition\\Data.',
              '' if not info['light'] else 'It is a light plugin (ESL): it takes no full load order slot.', '',
              'Made with Skyforge.']
    return '\n'.join(l for l in lines if l is not None) + '\n'


def nexus(info, version='1.0'):
    """The same as BBCode for the Nexus description box."""
    out = ['[size=5][b]%s[/b][/size]' % os.path.splitext(info['name'])[0], '']
    if info['description']:
        out += [info['description'], '']
    if info['new']:
        out.append('[b]Adds[/b]: ' + _words(info['new']) + '.')
    if info['changed']:
        out.append('[b]Changes[/b]: ' + _words(info['changed']) + '.')
    out += ['', '[b]Requirements[/b]', '[list]'] + ['[*]' + m for m in info['masters']] + ['[/list]', '',
            '[b]Installation[/b]: with a mod manager, or copy the files into Data.', '', 'Made with Skyforge.']
    return '\n'.join(out) + '\n'


def game_voices(name):
    """Voice files Skyforge saved for this plugin at the game's own lines' paths (cache/voice-game.json, written by
    Writer._write_game_voices): paths under the plugin's folder, with / between folders."""
    import json
    try:
        return list(json.load(open(os.path.join(home.HOME, 'cache', 'voice-game.json'), encoding='utf-8')).get(name.lower(), []))
    except (OSError, ValueError, AttributeError):
        return []


def as_fuz(got, game_dir, work):
    """The voice files among got [(path, path in the archive)] as the game ships them: each .wav (with the .lip
    beside it, if any) one .fuz, made in work. Returns (the new list, how many were made, a note when they couldn't
    be: then they stay .wav + .lip)."""
    import voice
    if not voice.xwma_tool(game_dir):
        return got, 0, "The Creation Kit's xWMAEncode isn't installed (Tools\\Audio): voices stay .wav + .lip."
    arcs = {a.lower(): s for s, a in got}
    out, n, gone = [], 0, set()
    for src, arc in got:
        low = arc.lower()
        if low.startswith('sound/voice/') and low.endswith('.wav'):
            lip_src = arcs.get(low[:-4] + '.lip')
            lip = open(lip_src, 'rb').read() if lip_src else b''
            try:
                data = voice.make_fuz(game_dir, src, lip)
            except voice.VoiceError as e:
                return got, 0, 'Voices stay .wav + .lip: %s' % e
            dst = os.path.join(work, '%d.fuz' % n)
            with open(dst, 'wb') as f:
                f.write(data)
            out.append((dst, arc[:-4] + '.fuz'))
            gone.add(low[:-4] + '.lip')
            n += 1
        else:
            out.append((src, arc))
    return [(s, a) for s, a in out if a.lower() not in gone], n, None


# loose beside the archive: the plugin, its SEQ (read from Data only) and script sources (for other modders)
LOOSE = ('.esp', '.esm', '.esl', '.seq', '.psc')


def pack(data_dir, name, version='1.0', out_dir=None, archive=True, voices='wav', game_dir=None, script_dirs=()):
    """The zip, its readme and Nexus text, in releases/<plugin>/; returns where and what went in. archive: compiled
    scripts, voice files, meshes and textures go into '<plugin>.bsa' (the game loads an archive named after a plugin
    by itself), the plugin, SEQ and sources beside it, as mods ship. voices 'fuz': each voice .wav and its .lip go
    in as one .fuz, as the game's own (the CK's xWMAEncode; the files in Data stay .wav + .lip)."""
    import shutil
    import tempfile
    work = tempfile.mkdtemp(prefix='skyforge-pack-')
    try:
        return _pack(data_dir, name, version, out_dir, archive, voices, game_dir, work, script_dirs)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _pack(data_dir, name, version, out_dir, archive, voices, game_dir, work, script_dirs=()):
    info = summary(data_dir, name)
    stem = os.path.splitext(name)[0]
    folder = out_dir or os.path.join(home.HOME, 'releases', stem)
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M')
    zpath = os.path.join(folder, '%s-%s-%s.zip' % (stem, version, stamp))
    got = files(data_dir, name, info['scripts'], info.get('assets', ()), script_dirs)
    fuzzed, voice_note = 0, None
    if voices == 'fuz' and any(a.lower().startswith('sound/voice/') and a.lower().endswith('.wav') for _s, a in got):
        got, fuzzed, voice_note = as_fuz(got, game_dir or os.path.dirname(gamedata.find_data_dir()), work)
    text = readme(info, version)
    packed, bsa_info = [], None
    inner = [(s, a) for s, a in got if not a.lower().endswith(LOOSE)]
    if archive and inner:
        bsa_path = os.path.join(folder, stem + '.bsa')
        bsa_info = bsawrite.write(bsa_path, {a: s for s, a in inner})
        packed = [a for _s, a in inner]
        got = [(s, a) for s, a in got if a.lower().endswith(LOOSE)] + [(bsa_path, stem + '.bsa')]
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for src, arc in got:
            z.write(src, arc)
        z.writestr('%s - readme.txt' % stem, text)
    if bsa_info:
        os.remove(bsa_path)                 # (it's in the zip; the folder keeps the zip and its texts)
    open(os.path.join(folder, 'readme.txt'), 'w', encoding='utf-8').write(text)
    open(os.path.join(folder, 'nexus.txt'), 'w', encoding='utf-8').write(nexus(info, version))
    every = [a for _s, a in got] + packed
    return {'zip': zpath, 'folder': folder, 'files': [a for _s, a in got], 'archived': packed, 'archive': bsa_info,
            'missing_scripts': [s for s in info['scripts'] if not any(a.endswith('/%s.pex' % s) for a in every)
                                and s.lower() not in _game_scripts()],
            'missing_sounds': missing_sounds(info, every), 'fuz': fuzzed, 'voice_note': voice_note}


def _game_scripts():
    """The game's own script names (lower case, from Scripts.zip): they ship with every copy of the game, so a plugin
    using one (Blocks puts the game's ready-made scripts on things) has nothing missing."""
    try:
        import scripts
        return set(scripts._zip_names(scripts.where()))
    except Exception:
        return set()


def missing_sounds(info, packed):
    """Files in the plugin's own sound and music folders (Sound\\FX\\<plugin>, Music\\<plugin>) that its records name
    but that weren't found beside it to pack: the game would play nothing there."""
    import sound
    have = {a.lower().replace('/', '\\')[:-4] for a in packed}
    own = tuple('\\'.join(sound.folder(k, info['name'])).lower() + '\\' for k in ('sound', 'music'))
    return [a for a in info.get('assets', ()) if a.startswith(own) and a[:-4] not in have]

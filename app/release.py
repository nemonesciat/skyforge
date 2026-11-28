"""Get ready to share (after MWWS's release.py): what a plugin holds, and a zip laid out for mod managers (the files
at the archive's root, as in Data: the plugin, its SEQ, its voice files, the scripts it uses, compiled and their
sources), with a readme and Nexus text. Written into Skyforge's own releases folder, never into Data."""
import collections
import os
import time
import zipfile

import gamedata
import home
import tes4
import vmad

KIND = {'WEAP': 'weapons', 'ARMO': 'armour', 'BOOK': 'books', 'MISC': 'misc items', 'NPC_': 'people', 'QUST': 'quests',
        'DIAL': 'topics', 'INFO': 'lines of dialogue', 'CELL': 'cells', 'REFR': 'placed things', 'ACHR': 'placed people',
        'LAND': 'ground', 'WRLD': 'worldspaces', 'CONT': 'containers', 'LVLI': 'leveled lists', 'COBJ': 'recipes',
        'SPEL': 'spells', 'ALCH': 'potions', 'ENCH': 'enchantments', 'DLBR': 'dialogue branches', 'SCEN': 'scenes',
        'PACK': 'AI packages', 'KYWD': 'keywords', 'FLST': 'form lists', 'GLOB': 'globals', 'LIGH': 'lights'}


def summary(data_dir, name):
    """What the plugin holds: its header, masters, and its records by kind (new ones and changes to others')."""
    p = tes4.PluginFile(os.path.join(data_dir, name))
    try:
        own = len(p.header['masters'])
        new, changed = collections.Counter(), collections.Counter()
        scripts = set()
        for rec, _path in p.walk():
            (new if (rec.formid >> 24) >= own else changed)[rec.tag] += 1
            b = p.fields(rec).get('VMAD')
            if b:
                d = vmad.decode(b, lambda v: v, lambda v: '', rec.tag)
                if d:
                    scripts.update(s['name'] for s in d['scripts'])
                    for k in ('quest', 'info', 'scene'):
                        part = d.get(k) or {}
                        if part.get('file'):
                            scripts.add(part['file'])
        return {'name': name, 'author': p.header.get('author', ''), 'description': p.header.get('description', ''),
                'masters': p.header['masters'], 'light': p.light, 'version': p.header.get('version', 0),
                'new': dict(new), 'changed': dict(changed), 'scripts': sorted(scripts)}
    finally:
        p.close()


ONE = {'lines of dialogue': 'line of dialogue', 'people': 'person', 'placed people': 'placed person', 'armour': 'armour',
       'ground': 'ground', 'misc items': 'misc item', 'AI packages': 'AI package'}


def _words(counts):
    def name(t, n):
        w = KIND.get(t, t)
        return w if n != 1 else ONE.get(w, w[:-1] if w.endswith('s') else w)
    return ', '.join('%d %s' % (n, name(t, n)) for t, n in sorted(counts.items(), key=lambda x: -x[1]))


def files(data_dir, name, scripts):
    """The files that go with the plugin, as (path on disk, path in the archive): only ones that exist loose in Data
    (a script of the game's own, in its archives, isn't packed)."""
    stem = os.path.splitext(name)[0]
    out = [(os.path.join(data_dir, name), name)]
    seq = os.path.join(data_dir, 'SEQ', stem + '.seq')
    if os.path.isfile(seq):
        out.append((seq, 'SEQ/' + stem + '.seq'))
    voice = os.path.join(data_dir, 'Sound', 'Voice', name)
    for root, _dirs, fs in os.walk(voice):
        for f in fs:
            p = os.path.join(root, f)
            out.append((p, os.path.relpath(p, data_dir).replace('\\', '/')))
    for s in scripts:
        for folder, arc in (('Scripts', 'Scripts/%s.pex'), (os.path.join('Source', 'Scripts'), 'Source/Scripts/%s.psc')):
            ext = '.pex' if arc.endswith('.pex') else '.psc'
            p = os.path.join(data_dir, folder, s + ext)
            if os.path.isfile(p):
                out.append((p, arc % s))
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


def pack(data_dir, name, version='1.0', out_dir=None):
    """The zip, its readme and Nexus text, in releases/<plugin>/; returns where and what went in."""
    info = summary(data_dir, name)
    stem = os.path.splitext(name)[0]
    folder = out_dir or os.path.join(home.HOME, 'releases', stem)
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M')
    zpath = os.path.join(folder, '%s-%s-%s.zip' % (stem, version, stamp))
    got = files(data_dir, name, info['scripts'])
    text = readme(info, version)
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for src, arc in got:
            z.write(src, arc)
        z.writestr('%s - readme.txt' % stem, text)
    open(os.path.join(folder, 'readme.txt'), 'w', encoding='utf-8').write(text)
    open(os.path.join(folder, 'nexus.txt'), 'w', encoding='utf-8').write(nexus(info, version))
    return {'zip': zpath, 'folder': folder, 'files': [a for _s, a in got], 'missing_scripts':
            [s for s in info['scripts'] if not any(a.endswith('/%s.pex' % s) for _s, a in got)]}

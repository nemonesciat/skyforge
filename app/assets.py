"""The user's own models and textures (a tester, 2 Dec 2026: "how to import custom model, like the CK"; the owner: custom
models, assets).

The Creation Kit's Model "Edit…" takes a .nif already under Data\\Meshes; putting it there is the modder's job. Here a
.nif chosen anywhere on the PC (with the .dds textures it names, chosen with it) is kept in Skyforge's cache
(cache/imported/<its path under Data>) from the moment it's chosen, drawn in the Render Window from there, and copied
into the plugin's own folder at Save (Data, or its MO2 mod): meshes\\<plugin>\\<name>.nif, and each texture at the path
the mesh names for it, so the mesh finds it in the game as it did here. A file Skyforge didn't put there (its list:
cache/imported.json) is never written over; Skyforge's own earlier copy goes to backups/imported first.

What was imported this session is ED.meta['$assets'] {path under Data: True}, so Undo takes an import back with the
change that used it; the cache keeps the bytes.

Also here: every mesh the load order can see (loose under Data\\Meshes and in the archives), for Choose…, and a mesh's
bounds for a record's OBND, as the CK works them out when a model is picked."""
import base64
import json
import math
import os
import re
import shutil
import time

import home
import nif

STAGE = os.path.join(home.HOME, 'cache', 'imported')
MADE = os.path.join(home.HOME, 'cache', 'imported.json')


def norm(path):
    return (path or '').replace('/', '\\').lstrip('\\').lower()


def staged(path):
    """An imported file's bytes by its path under Data ('meshes\\…' or 'textures\\…'), or None."""
    p = os.path.join(STAGE, *norm(path).split('\\'))
    if os.path.isfile(p):
        with open(p, 'rb') as f:
            return f.read()
    return None


def _stage(rel, data):
    p = os.path.join(STAGE, *norm(rel).split('\\'))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.part'
    with open(tmp, 'wb') as f:
        f.write(data)
    home.replace(tmp, p)
    return p


def textures_named(data):
    """Every texture path a mesh names (texture sets, effect shaders), as the game looks them up."""
    n = nif.Nif(data)
    out = []
    for i, t in enumerate(n.types):
        b = None
        if t in ('BSShaderTextureSet', 'BSEffectShaderProperty'):
            try:
                b = n.block(i)
            except nif.NifError:
                b = None
        if not b:
            continue
        for p in (b.get('textures') or []) + ([b['file']] if b.get('file') else []):
            if p and p.strip():
                tp = nif.tex_path(p.strip())
                if not tp.lower().startswith('textures\\'):
                    tp = 'textures\\' + tp
                if tp.lower() not in (x.lower() for x in out):
                    out.append(tp)
    return out


def bounds(data):
    """A mesh's OBND as the game keeps it: six int16 (x1, y1, z1, x2, y2, z2), the drawn model's box rounded out."""
    shapes = nif.mesh_from_nif(data)
    xs, ys, zs = [], [], []
    for sh in shapes:
        p = sh['p']
        xs += p[0::3]; ys += p[1::3]; zs += p[2::3]
    if not xs:
        return [0, 0, 0, 0, 0, 0]
    c = lambda v: max(-32768, min(32767, v))
    return [c(math.floor(min(xs))), c(math.floor(min(ys))), c(math.floor(min(zs))),
            c(math.ceil(max(xs))), c(math.ceil(max(ys))), c(math.ceil(max(zs)))]


_SAFE = re.compile(r'[^A-Za-z0-9_\- ]+')


def safe_stem(name):
    stem = os.path.splitext(os.path.basename(name or 'model'))[0]
    stem = _SAFE.sub('', stem).strip().replace(' ', '') or 'model'
    return stem[:60]


def import_model(plugin, name, data, textures, exists):
    """Keep a .nif and the textures chosen with it. textures: [(file name, bytes)]; exists(path) -> True when the
    load order already has that file (a game texture the mesh uses). Returns {model: the MODL path (under meshes\\),
    paths: every path kept, missing: textures the mesh names that are neither chosen nor in the game}."""
    if not data.startswith(b'Gamebryo File Format'):
        raise ValueError('%s isn\'t a NIF mesh.' % name)
    try:
        named = textures_named(data)
        bounds(data)                        # (it must read, or it can't be drawn or bounded either)
    except (nif.NifError, ValueError, IndexError, KeyError) as e:
        raise ValueError('%s can\'t be read as a Skyrim mesh: %s' % (name, e))
    import meshrules
    bad = meshrules.faults(data)
    if bad:
        raise ValueError('%s wasn\'t taken: %s.' % (name, bad[0]))
    folder = safe_stem(os.path.splitext(plugin)[0])
    stem = safe_stem(name)
    rel = 'meshes\\%s\\%s.nif' % (folder, stem)
    k = 1
    while staged(rel) is not None and staged(rel) != data:
        k += 1
        rel = 'meshes\\%s\\%s%d.nif' % (folder, stem, k)
    _stage(rel, data)
    kept, missing = [rel], []
    by_name = {}
    for fname, b in textures or []:
        by_name.setdefault(os.path.basename(fname).lower(), b)
    for tp in named:
        b = by_name.get(os.path.basename(tp).lower())
        if b is not None:
            _stage(tp, b)
            kept.append(norm(tp))
        elif staged(tp) is None and not exists(tp):
            missing.append(tp)
    return {'model': rel[len('meshes\\'):], 'paths': kept, 'missing': missing}


def write_files(assets, folder, warnings):
    """At Save: every imported file kept in the edits copied from the cache into folder (the plugin's own), never over
    a file Skyforge didn't put there; its own earlier copy goes to backups/imported first. Returns written paths."""
    made, done = _made(), []
    for rel in sorted(assets or {}):
        src = os.path.join(STAGE, *norm(rel).split('\\'))
        if not os.path.isfile(src):
            warnings.append('%s is gone from Skyforge\'s cache: import it again.' % rel)
            continue
        dst = os.path.join(folder, *norm(rel).split('\\'))
        if os.path.exists(dst):
            if os.path.normcase(dst) not in made:
                with open(dst, 'rb') as f, open(src, 'rb') as g:
                    if f.read() == g.read():
                        continue            # (the very same file there already: nothing to do)
                warnings.append('%s is there already and Skyforge didn\'t put it there: not written over.' % rel)
                continue
            keep = os.path.join(home.BACKUPS, 'imported', time.strftime('%Y%m%d-%H%M%S'), *norm(rel).split('\\'))
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copy2(dst, keep)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        made.add(os.path.normcase(dst))
        done.append(dst)
    if done:
        os.makedirs(os.path.dirname(MADE), exist_ok=True)
        home.write_json(MADE, sorted(made))
    return done


def faults(assets):
    """[(path, sentence)] for each imported mesh kept in the edits that the game would choke on (meshrules), so Save
    refuses before anything is written."""
    import meshrules
    out = []
    for rel in sorted(assets or {}):
        if not norm(rel).endswith('.nif'):
            continue
        src = os.path.join(STAGE, *norm(rel).split('\\'))
        try:
            with open(src, 'rb') as f:
                bad = meshrules.faults(f.read())
        except OSError:
            continue
        if bad:
            out.append((rel, bad[0]))
    return out


def _made():
    try:
        with open(MADE, encoding='utf-8') as f:
            return set(json.load(f))
    except (OSError, ValueError):
        return set()


def decode_files(files):
    """[{name, data: base64}] -> [(name, bytes)]."""
    return [(f.get('name') or '', base64.b64decode(f.get('data') or '')) for f in files or []]


# ---------- every mesh the load order can see, for Choose… ----------

_MESHES = {}


def all_meshes(gd):
    """Sorted mesh paths under meshes\\ (the archives', loose files in Data's Meshes, imported ones), once a load."""
    got = _MESHES.get(id(gd))
    if got is None:
        seen = set()
        for a in gd.archives():
            for p in a.files:
                if p.endswith('.nif') and p.startswith('meshes\\'):
                    seen.add(p)
        root = os.path.join(gd.data_dir, 'meshes')
        if os.path.isdir(root):
            for dp, _dn, fn in os.walk(root):
                for f in fn:
                    if f.lower().endswith('.nif'):
                        seen.add(norm(os.path.relpath(os.path.join(dp, f), gd.data_dir)))
        if os.path.isdir(os.path.join(STAGE, 'meshes')):
            for dp, _dn, fn in os.walk(os.path.join(STAGE, 'meshes')):
                for f in fn:
                    if f.lower().endswith('.nif'):
                        seen.add(norm(os.path.relpath(os.path.join(dp, f), STAGE)))
        got = sorted(seen)
        _MESHES.clear()
        _MESHES[id(gd)] = got
    return got


def find_meshes(gd, q, limit=300):
    """Mesh paths (without 'meshes\\', as MODL has them) whose path has every word of q."""
    words = [w for w in norm(q).replace('\\', ' ').split() if w]
    out = []
    for p in all_meshes(gd):
        if all(w in p for w in words):
            out.append(p[len('meshes\\'):])
            if len(out) >= limit:
                break
    return out

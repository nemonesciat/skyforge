"""Update an old mod (File › Update an old mod…): a mod made for the original Skyrim (2011, "LE") made ready for
Special Edition, into Skyforge's own folder (updated/<mod>/Data, a report, a zip for a mod manager). The mod's own
files and the game's are only read.

What changes, measured on the game's files (29 Nov 2026):
- Plugins: the header's version 0.94 -> 1.70 and every record at form version 40-43 -> 44, as the SE Creation Kit's
  Save does. Comparing the game's own records at 43 and 44 (Skyrim.esm, Update.esm, the DLC) and overrides saved
  by the SE Creation Kit with the records they override, three fields grew: STAT DNAM 8 -> 12 bytes (a flags
  byte + 3 unused, 0 in every CK-saved one seen), WATR DNAM 228 -> 232 (a float, 1.0 in all the game's) and REFR XLIG 16 -> 20
  (0 in every one seen). Model texture lists (MODT…) already have SE's layout from form version 40 on (all 22,505 of
  the game's do; the 11,526 below 40 don't). A record below 40 is left as it is: the game reads those (most of
  Skyrim.esm's own are 15-39). Every other byte of every record is kept.
- Archives: version 104 (zlib) -> 105 (LZ4 when the optional lz4 package is there, else uncompressed, which the
  game reads the same), with the meshes inside converted too.
- Meshes: oldmesh.py (shapes, skin partitions, particle systems, the header).
- Textures, scripts (.pex/.psc), voices (.fuz/.wav/.xwm/.lip), sounds, interface, strings: the same in SE: copied.
- Animations and behaviours (.hkx) made for the old game are 32-bit Havok files SE can't read, and SKSE plugins
  (.dll) for the old game don't run under SKSE64: both are left out and listed.

Runs as its own low-priority process (python updatemod.py <job.json>, like survey.py), saying how far it has got in
a status file; run() is the same work in this process (tests)."""
import home
import json
import os
import re
import shutil
import struct
import sys
import time
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bsa          # noqa: E402
import bsawrite     # noqa: E402
import nif          # noqa: E402
import oldmesh      # noqa: E402

COMPRESSED = 0x00040000
SE_HEADER = 1.70            # (1.71 only widens a light plugin's numbers; 1.70 is read by every SE version)
GROW = {b'STAT': (b'DNAM', 8, b'\0' * 4), b'WATR': (b'DNAM', 228, struct.pack('<f', 1.0)),
        b'REFR': (b'XLIG', 16, b'\0' * 4)}
OFFICIAL = {'skyrim.esm', 'update.esm', 'dawnguard.esm', 'hearthfires.esm', 'dragonborn.esm'}
PLUGINS = ('.esp', '.esm', '.esl')
DATA_DIRS = {'meshes', 'textures', 'scripts', 'sound', 'interface', 'seq', 'skse', 'strings', 'music', 'video',
             'shadersfx', 'lodsettings', 'grass', 'facegen', 'source', 'materials', 'dialogueviews', 'calientetools'}
KINDS = {'.dds': 'textures', '.png': 'textures', '.tga': 'textures', '.pex': 'scripts', '.psc': 'scripts',
         '.fuz': 'voices', '.lip': 'voices', '.xwm': 'sounds', '.wav': 'sounds', '.swf': 'interface',
         '.strings': 'strings', '.dlstrings': 'strings', '.ilstrings': 'strings', '.tri': 'morphs', '.seq': 'other'}
SKIP = {'thumbs.db', 'desktop.ini', '.ds_store'}
MARK = 'update-report.json'
BUSY = '.skyforge-updating'           # (in an update's folder until it is done: a stopped one is still Skyforge's)


class UpdateError(ValueError):
    pass


# ---------- plugins ----------

def plugin_header(data):
    """(header version, form version of the header record) of a plugin's bytes."""
    if data[:4] != b'TES4':
        raise UpdateError('not a Skyrim plugin')
    size = struct.unpack_from('<I', data, 4)[0]
    fv = struct.unpack_from('<H', data, 20)[0]
    p, end = 24, 24 + size
    while p + 6 <= end:
        tag, n = struct.unpack_from('<4sH', data, p)
        if tag == b'HEDR':
            return round(struct.unpack_from('<f', data, p + 6)[0], 2), fv
        p += 6 + n
    return 0.0, fv


def _subrecords(data):
    """[(tag, bytes)] with XXXX folded into the field it sizes."""
    out, p, n, big = [], 0, len(data), None
    while p + 6 <= n:
        tag, size = struct.unpack_from('<4sH', data, p)
        p += 6
        if big is not None:
            size, big = big, None
        if tag == b'XXXX':
            big = struct.unpack_from('<I', data, p)[0]
            p += size
            continue
        out.append((tag, data[p:p + size]))
        p += size
    return out


def _join(subs):
    out = []
    for tag, d in subs:
        if len(d) > 0xFFFF:
            out.append(struct.pack('<4sHI4sH', b'XXXX', 4, len(d), tag, 0))
        else:
            out.append(struct.pack('<4sH', tag, len(d)))
        out.append(d)
    return b''.join(out)


def convert_plugin(data):
    """(SE bytes, info) for an old plugin's bytes. info: header [old, new], records, bumped (40-43 -> 44), older (left
    below 40), grown {field: n}, masters, head parts (their models, lower case 'meshes\\...')."""
    old_v, _fv = plugin_header(data)
    size = struct.unpack_from('<I', data, 4)[0]
    head = bytearray(data[:24 + size])
    info = {'header': [old_v, max(old_v, SE_HEADER)], 'records': 0, 'bumped': 0, 'older': 0, 'grown': {},
            'masters': [], 'heads': []}
    p = 24
    while p + 6 <= 24 + size:
        tag, n = struct.unpack_from('<4sH', head, p)
        if tag == b'HEDR' and old_v < SE_HEADER:
            struct.pack_into('<f', head, p + 6, SE_HEADER)
        elif tag == b'MAST':
            info['masters'].append(bytes(head[p + 6:p + 6 + n]).split(b'\0')[0].decode('cp1252', 'replace'))
        p += 6 + n
    if struct.unpack_from('<H', head, 20)[0] < 44:
        struct.pack_into('<H', head, 20, 44)
    mv = memoryview(data)
    body = _walk(mv, 24 + size, len(data), info)
    return bytes(head) + body, info


def _walk(mv, pos, end, info):
    chunks = []
    while pos + 24 <= end:
        if mv[pos:pos + 4] == b'GRUP':
            gsize = struct.unpack_from('<I', mv, pos + 4)[0]
            if gsize < 24 or pos + gsize > end:
                raise UpdateError('a group at byte %d runs past its end' % pos)
            inner = _walk(mv, pos + 24, pos + gsize, info)
            h = bytearray(mv[pos:pos + 24])
            struct.pack_into('<I', h, 4, 24 + len(inner))
            chunks += [bytes(h), inner]
            pos += gsize
            continue
        size = struct.unpack_from('<I', mv, pos + 4)[0]
        if pos + 24 + size > end:
            raise UpdateError('a record at byte %d runs past its end' % pos)
        chunks.append(_record(mv[pos:pos + 24 + size], info))
        pos += 24 + size
    if pos != end:
        raise UpdateError('%d stray bytes at %d' % (end - pos, pos))
    return b''.join(chunks)


def _record(rec, info):
    tag = bytes(rec[:4])
    flags = struct.unpack_from('<I', rec, 8)[0]
    fv = struct.unpack_from('<H', rec, 20)[0]
    info['records'] += 1
    data = None
    if tag == b'HDPT':
        data = _inflate(rec, flags)
        for t, d in _subrecords(data):
            if t == b'MODL':
                info['heads'].append(bsa.norm('meshes\\' + bytes(d).split(b'\0')[0].decode('cp1252', 'replace')))
    if fv >= 44 or fv < 40:
        if fv < 40:
            info['older'] += 1
        return bytes(rec)
    out = bytearray(rec[:24])
    struct.pack_into('<H', out, 20, 44)
    body = bytes(rec[24:])
    rule = GROW.get(tag)
    if rule and not flags & 0x20:
        data = data if data is not None else _inflate(rec, flags)
        subs = _subrecords(data)
        changed = False
        for k, (t, d) in enumerate(subs):
            if t == rule[0] and len(d) == rule[1]:
                subs[k] = (t, bytes(d) + rule[2])
                changed = True
        if changed:
            new = _join(subs)
            body = struct.pack('<I', len(new)) + zlib.compress(new) if flags & COMPRESSED else new
            key = '%s %s' % (tag.decode(), rule[0].decode())
            info['grown'][key] = info['grown'].get(key, 0) + 1
    struct.pack_into('<I', out, 4, len(body))
    info['bumped'] += 1
    return bytes(out) + body


def _inflate(rec, flags):
    raw = bytes(rec[24:])
    if not flags & COMPRESSED:
        return raw
    want = struct.unpack_from('<I', raw, 0)[0]
    got = zlib.decompressobj(-zlib.MAX_WBITS).decompress(raw[6:])
    if len(got) != want:
        raise UpdateError('a compressed record inflated to %d bytes, not %d' % (len(got), want))
    return got


def plugin_is_old(path_or_bytes):
    """True for a plugin made for the original Skyrim: header below 1.70, or records at form version 40-43 (the
    first 200 looked at)."""
    data = path_or_bytes
    if isinstance(data, str):
        with open(data, 'rb') as fh:
            data = fh.read(1 << 20)
    v, _fv = plugin_header(data)
    if v < SE_HEADER:
        return True
    size = struct.unpack_from('<I', data, 4)[0]
    p, seen = 24 + size, 0
    while p + 24 <= len(data) and seen < 200:
        if data[p:p + 4] == b'GRUP':
            p += 24
            continue
        fv = struct.unpack_from('<H', data, p + 20)[0]
        if 40 <= fv < 44:
            return True
        seen += 1
        p += 24 + struct.unpack_from('<I', data, p + 4)[0]
    return False


# ---------- other files ----------

def hkx_bits(head):
    """32 or 64 for a Havok packfile (the bytes in a pointer: the original Skyrim's are 32-bit, SE's 64), else None."""
    if len(head) >= 20 and head[:8] == b'\x57\xE0\xE0\x57\x10\xC0\xC0\x10':
        return 8 * head[16]
    return None


def dll_bits(head):
    """32 or 64 for a Windows DLL (the PE header's machine: SKSE plugins for the original Skyrim are 32-bit, SKSE64's
    64-bit), else None."""
    if len(head) < 64 or head[:2] != b'MZ':
        return None
    at = struct.unpack_from('<I', head, 0x3C)[0]
    if at + 6 > len(head) or head[at:at + 4] != b'PE\0\0':
        return None
    machine = struct.unpack_from('<H', head, at + 4)[0]
    return {0x14C: 32, 0x8664: 64}.get(machine)


def dds_problem(head):
    """Why SE might not show a texture right, or None. Block-compressed (DXT1-5, BC4/5, BC7) and 32-bit textures are
    what the game's own are; anything else is worth a look."""
    if head[:4] != b'DDS ' or len(head) < 128:
        return 'not a DDS file'
    h, w = struct.unpack_from('<II', head, 12)
    pf_flags, fourcc, bits = struct.unpack_from('<I4sI', head, 80)
    if pf_flags & 0x4:
        if fourcc not in (b'DXT1', b'DXT2', b'DXT3', b'DXT4', b'DXT5', b'ATI1', b'ATI2', b'BC4U', b'BC5U', b'DX10'):
            return 'format %s' % fourcc.decode('ascii', 'replace').strip('\0')
        if w % 4 or h % 4:
            return '%d x %d: a compressed texture needs sides in steps of 4' % (w, h)
        return None
    if bits != 32:
        return '%d-bit uncompressed: save it again as BC1, BC3 or BC7' % bits
    return None


def mesh(data, rel, heads=()):
    """(bytes, state, note): state 'converted' | 'already' (SE's) | 'odd' (not Skyrim's) | 'failed' (copied as it
    was); note: the Result for converted ones, else why."""
    v = oldmesh.version_of(data)
    if v is None:
        return data, 'odd', 'not a Gamebryo 20.2 mesh'
    if v[1] == oldmesh.SE:
        return data, 'already', ''
    if v[1] != oldmesh.LE:
        return data, 'odd', 'Bethesda version %d: not a Skyrim mesh' % v[1]
    low = bsa.norm(rel)
    head = low in heads or '\\facegendata\\facegeom\\' in '\\' + low
    try:
        out, res = oldmesh.convert(data, head_part=head)
        nif.mesh_from_nif(out)                  # (read back by the Render Window's reader before it counts)
    except Exception as e:                      # noqa: BLE001 (any fault in one mesh: it is listed and copied)
        return data, 'failed', str(e) or e.__class__.__name__
    return out, 'converted', res


# ---------- the mod: where its Data is, what's in it ----------

def mod_name(path):
    base = os.path.basename(os.path.normpath(path))
    if base.lower().endswith('.zip'):
        base = base[:-4]
    base = re.sub(r'-\d{2,}(-[\dA-Za-z]+)*-\d{9,}$', '', base)      # (Nexus's -<mod id>-<version>-<time>)
    base = re.sub(r'[<>:"/\\|?*]', '', base).strip(' .')
    return base or 'Old mod'


class Source:
    """A mod as files relative to its Data folder: a folder, or a .zip (read in place)."""

    def __init__(self, path):
        path = os.path.normpath(path.strip().strip('"'))
        self.path = path
        self.zip = None
        if os.path.isfile(path) and path.lower().endswith('.zip'):
            try:
                self.zip = zipfile.ZipFile(path)
            except zipfile.BadZipFile as e:
                raise UpdateError('That zip can\'t be read: %s' % e)
            names = [n for n in self.zip.namelist() if not n.endswith('/')]
            for n in names:
                if n.startswith(('/', '\\')) or '..' in n.replace('\\', '/').split('/') or ':' in n:
                    raise UpdateError('The zip has a file outside itself (%s): not opened.' % n)
            all_files = [n.replace('\\', '/') for n in names]
            self._orig = {n.replace('\\', '/'): n for n in names}
        elif os.path.isdir(path):
            all_files = []
            for dp, _dn, fn in os.walk(path):
                for f in fn:
                    all_files.append(os.path.relpath(os.path.join(dp, f), path).replace('\\', '/'))
        elif path.lower().endswith(('.7z', '.rar')):
            raise UpdateError('Skyforge reads folders and .zip files: unpack the %s into a folder first.' %
                              os.path.splitext(path)[1])
        else:
            raise UpdateError('There\'s no folder or .zip at %s.' % path)
        self.fomod = any(f.lower().startswith('fomod/') or '/fomod/' in '/' + f.lower() for f in all_files)
        self.root = self._root(all_files)
        lead = self.root + '/' if self.root else ''
        self.files = sorted(f[len(lead):] for f in all_files if f.startswith(lead) and not f[len(lead):].lower().startswith('fomod/')
                            and f.rsplit('/', 1)[-1].lower() not in SKIP)
        self.outside = sum(1 for f in all_files if not f.startswith(lead) and not f.lower().startswith('fomod/')
                           and '/fomod/' not in '/' + f.lower())

    @staticmethod
    def _root(files):
        """The folder in it that is laid out as Data: the shallowest holding a plugin, an archive or a Data folder."""
        best = None
        for f in files:
            parts = f.split('/')
            for k in range(len(parts)):
                low = parts[k].lower()
                hit = (k == len(parts) - 1 and low.endswith(PLUGINS + ('.bsa',))) or (k < len(parts) - 1 and low in DATA_DIRS)
                if hit:
                    root = '/'.join(parts[:k])
                    if best is None or root.count('/') < best.count('/') or (root.count('/') == best.count('/') and len(root) < len(best)):
                        best = root
                    break
        return best or ''

    def full(self, rel):
        return (self.root + '/' + rel) if self.root else rel

    def read(self, rel, n=None):
        if self.zip:
            with self.zip.open(self._orig[self.full(rel)]) as fh:
                return fh.read(n) if n else fh.read()
        with open(os.path.join(self.path, self.full(rel)), 'rb') as fh:
            return fh.read(n) if n else fh.read()

    def local(self, rel):
        """A path on disk for it (archives are read through bsa.py, which maps a file), copied out of a zip."""
        if not self.zip:
            return os.path.join(self.path, self.full(rel))
        return None

    def close(self):
        if self.zip:
            self.zip.close()


def look(path):
    """What a mod holds, for the dialog before anything is done: plugins (header, old or not), archives (version),
    meshes (how many made for the old game, from their headers), animations, SKSE plugins, the rest."""
    src = Source(path)
    try:
        out = {'path': src.path, 'name': mod_name(src.path), 'zip': bool(src.zip), 'root': src.root,
               'fomod': src.fomod, 'outside': src.outside, 'files': len(src.files), 'plugins': [], 'archives': [], 'meshes': 0,
               'old_meshes': 0, 'old_hkx': 0, 'dlls': 0, 'old': False}
        for rel in src.files:
            low = rel.lower()
            ext = os.path.splitext(low)[1]
            if ext in PLUGINS and '/' not in rel:
                head = src.read(rel, 1 << 20)
                try:
                    v, _fv = plugin_header(head)
                    old = plugin_is_old(head)
                except (UpdateError, struct.error):
                    v, old = 0.0, False
                out['plugins'].append({'file': rel, 'version': v, 'old': old})
                out['old'] |= old
            elif ext == '.bsa':
                head = src.read(rel, 8)
                ver = struct.unpack_from('<I', head, 4)[0] if head[:4] == b'BSA\0' else 0
                out['archives'].append({'file': rel, 'version': ver})
                out['old'] |= ver == 104
            elif ext == '.nif':
                out['meshes'] += 1
                if out['meshes'] <= 4000:
                    v = oldmesh.version_of(src.read(rel, 96))
                    if v and v[1] == oldmesh.LE:
                        out['old_meshes'] += 1
                        out['old'] = True
            elif ext == '.hkx':
                if hkx_bits(src.read(rel, 24)) == 32:
                    out['old_hkx'] += 1
            elif ext == '.dll':
                if dll_bits(src.read(rel, 4096)) == 32:
                    out['dlls'] += 1
        return out
    finally:
        src.close()


# ---------- the work ----------

def out_folder(root, name):
    """updated/<name>, emptied first when it holds an earlier update of Skyforge's (its report is there), else a new
    name beside it."""
    os.makedirs(root, exist_ok=True)
    k = 1
    while True:
        d = os.path.join(root, name if k == 1 else '%s (%d)' % (name, k))
        if not os.path.exists(d):
            return d
        if os.path.isfile(os.path.join(d, MARK)) or os.path.isfile(os.path.join(d, BUSY)):
            shutil.rmtree(d)
            return d
        k += 1


def _inside(a, b):
    a, b = os.path.normcase(os.path.realpath(a)), os.path.normcase(os.path.realpath(b))
    return a == b or a.startswith(b.rstrip('\\/') + os.sep)


def run(path, out_root, make_zip=True, progress=None, game_data=None):
    """Convert the mod at path into out_root/<name>: Data/ laid out as the game's, Update report.txt, update-report.json
    and (make_zip) '<name> SE.zip'. Returns the report. progress(done, total, what) as it goes."""
    t0 = time.time()
    src = Source(path)
    try:
        if game_data and (_inside(src.path, game_data) or _inside(game_data, src.path)):
            raise UpdateError('That\'s Skyrim\'s own Data folder: pick the mod\'s own folder or zip.')
        if _inside(src.path, out_root):
            raise UpdateError('That\'s in Skyforge\'s updated folder already.')
        if not src.files:
            raise UpdateError('There are no files in it.')
        name = mod_name(src.path)
        out = out_folder(out_root, name)
        if _inside(out, src.path):
            raise UpdateError('Skyforge\'s folder is inside the mod: pick another copy of the mod.')
        data_out = os.path.join(out, 'Data')
        work = os.path.join(out, '.work')
        os.makedirs(data_out)
        open(os.path.join(out, BUSY), 'w').close()
        rep = {'name': name, 'source': src.path, 'out': out, 'data': data_out, 'zip': None, 'when': time.time(),
               'plugins': [], 'archives': [], 'meshes': {'converted': 0, 'skinned': 0, 'particles': 0, 'already': 0,
                                                        'failed': [], 'odd': [], 'kept': [], 'placeholders': 0},
               'copied': {}, 'textures': [], 'left_out': {'animations': [], 'dlls': []}, 'fomod': src.fomod,
               'outside': src.outside, 'root': src.root,
               'needs': [], 'notes': []}
        plugins = [f for f in src.files if f.lower().endswith(PLUGINS) and '/' not in f]
        archives = [f for f in src.files if f.lower().endswith('.bsa') and '/' not in f]
        total = len(src.files)
        done = [0]

        def step(what, n=1):
            done[0] += n
            if progress:
                progress(done[0], total, what)

        # plugins first: their head parts' models are meshes that convert as head parts
        heads = set()
        own = {f.lower() for f in plugins}
        for rel in plugins:
            step('Plugin ' + rel, 0)
            data = src.read(rel)
            entry = {'file': rel}
            try:
                old = plugin_is_old(data)
                new, info = convert_plugin(data) if old else (data, None)
                if info:
                    entry.update(state='converted', header=info['header'], records=info['records'],
                                 bumped=info['bumped'], older=info['older'], grown=info['grown'])
                    heads.update(info['heads'])
                    masters = info['masters']
                else:
                    entry['state'] = 'already'
                    masters = _masters(data)
                entry['masters'] = masters
                for m in masters:
                    if m.lower() not in OFFICIAL and m.lower() not in own and m not in rep['needs']:
                        rep['needs'].append(m)
                _check_plugin(new)
            except (UpdateError, struct.error, zlib.error) as e:
                entry.update(state='failed', error=str(e))
                new = data
            _put_file(data_out, rel, new)
            rep['plugins'].append(entry)
            step('Plugin ' + rel)
        for rel in archives:
            total += _archive_size(src, rel) - 1        # (its files counted instead of it)
        for rel in archives:
            rep['archives'].append(_archive(src, rel, data_out, work, heads, rep, step))
        for rel in src.files:
            low = rel.lower()
            if (low.endswith(PLUGINS) or low.endswith('.bsa')) and '/' not in rel:
                continue
            data = src.read(rel)
            got = _one(rel, data, heads, rep)
            if got is not None:
                _put_file(data_out, rel, got)
            step(rel)
        if os.path.isdir(work):
            shutil.rmtree(work, ignore_errors=True)
        _notes(rep)
        if make_zip:
            rep['zip'] = os.path.join(out, '%s SE.zip' % name)
        with open(os.path.join(out, 'Update report.txt'), 'w', encoding='utf-8') as fh:
            fh.write(report_text(rep))
        if make_zip:
            if progress:
                progress(done[0], total, 'Making the zip for a mod manager')
            rep['zip'] = _zip(out, data_out, name)
        rep['seconds'] = round(time.time() - t0, 1)
        with open(os.path.join(out, MARK), 'w', encoding='utf-8') as fh:
            json.dump(rep, fh, indent=1)
        os.remove(os.path.join(out, BUSY))
        return rep
    finally:
        src.close()


def _masters(data):
    size = struct.unpack_from('<I', data, 4)[0]
    out, p = [], 24
    while p + 6 <= 24 + size:
        tag, n = struct.unpack_from('<4sH', data, p)
        if tag == b'MAST':
            out.append(bytes(data[p + 6:p + 6 + n]).split(b'\0')[0].decode('cp1252', 'replace'))
        p += 6 + n
    return out


def _check_plugin(data):
    """The converted plugin read back: every group and record ends where it says, compressed ones inflate."""
    info = {'records': 0, 'bumped': 0, 'older': 0, 'grown': {}, 'heads': []}
    size = struct.unpack_from('<I', data, 4)[0]
    mv = memoryview(data)
    pos = 24 + size
    stack = [len(data)]
    while pos < len(data):
        while pos >= stack[-1]:
            stack.pop()
        if mv[pos:pos + 4] == b'GRUP':
            gsize = struct.unpack_from('<I', mv, pos + 4)[0]
            if gsize < 24 or pos + gsize > stack[-1]:
                raise UpdateError('read back: a group runs past its end')
            stack.append(pos + gsize)
            pos += 24
            continue
        rsize, flags = struct.unpack_from('<II', mv, pos + 4)
        if pos + 24 + rsize > stack[-1]:
            raise UpdateError('read back: a record runs past its end')
        if flags & COMPRESSED and not flags & 0x20:
            _inflate(mv[pos:pos + 24 + rsize], flags)
        info['records'] += 1
        pos += 24 + rsize
    return info


def _put_file(root, rel, data):
    path = os.path.join(root, *rel.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(data)


def _archive_size(src, rel):
    try:
        a = _open_archive(src, rel, None)
    except (UpdateError, ValueError):
        return 0
    n = len(a.files)
    a.close()
    return n


def _open_archive(src, rel, work):
    p = src.local(rel)
    if p is None:                               # (in a zip: copied out first, archives are read in place)
        if work is None:
            head = src.read(rel, 36)
            n = struct.unpack_from('<I', head, 20)[0] if head[:4] == b'BSA\0' else 0

            class _N:
                files = range(n)

                def close(self):
                    pass
            return _N()
        os.makedirs(work, exist_ok=True)
        p = os.path.join(work, os.path.basename(rel))
        with src.zip.open(src._orig[src.full(rel)]) as fh, open(p, 'wb') as out:
            shutil.copyfileobj(fh, out, 1 << 20)
    return bsa.Archive(p)


def _archive(src, rel, data_out, work, heads, rep, step):
    """An archive: 105 copied; 104 read file by file (meshes converted, old animations and SKSE plugins left out)
    and written again as 105."""
    entry = {'file': rel}
    try:
        a = _open_archive(src, rel, work)
    except (UpdateError, ValueError, OSError) as e:
        entry.update(state='failed', error=str(e))
        _put_file(data_out, rel, src.read(rel))
        return entry
    try:
        entry['version'] = [a.version, 105]
        names = list(a.files)
        if a.version == 105:
            a.close()
            _put_file(data_out, rel, src.read(rel))
            entry.update(state='already', files=len(names))
            step(rel, len(names))
            return entry
        stage = os.path.join(work, 'archive', os.path.splitext(os.path.basename(rel))[0])
        files = {}
        for k, name in enumerate(names):
            data = a.read(name)
            got = _one(name.replace('\\', '/'), bytes(data), heads, rep, where=rel)
            if got is not None:
                p = os.path.join(stage, '%06d' % k)
                os.makedirs(stage, exist_ok=True)
                with open(p, 'wb') as fh:
                    fh.write(got)
                files[name] = p
            step('%s: %s' % (rel, name))
        a.close()
        target = os.path.join(data_out, *rel.split('/'))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        got = bsawrite.write(target, files)
        bsa.Archive(target).close()             # (read back)
        entry.update(state='converted', files=got['files'], compressed=got['compressed'])
    except (ValueError, OSError, zlib.error) as e:
        entry.update(state='failed', error=str(e))
        try:
            a.close()
        except Exception:                       # noqa: BLE001
            pass
        _put_file(data_out, rel, src.read(rel))
    finally:
        if os.path.isdir(os.path.join(work, 'archive')):
            shutil.rmtree(os.path.join(work, 'archive'), ignore_errors=True)
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    plugs = [os.path.splitext(p['file'])[0].lower() for p in rep['plugins']]
    if plugs and not any(stem == s or stem.startswith(s + ' - ') for s in plugs):
        entry['note'] = 'named after none of the mod\'s plugins: the game loads an archive only with its plugin'
    return entry


def _one(rel, data, heads, rep, where=None):
    """One file's bytes for the result, or None to leave it out; counted in the report."""
    low = rel.lower()
    ext = os.path.splitext(low)[1]
    shown = (where + ': ' if where else '') + rel
    if ext == '.nif':
        out, state, note = mesh(data, rel, heads)
        m = rep['meshes']
        if state == 'converted':
            m['converted'] += 1
            m['skinned'] += 1 if note.skinned else 0
            m['particles'] += 1 if note.particles else 0
            m['placeholders'] += note.placeholders
            for what, why in note.kept:
                m['kept'].append([shown, '%s: %s' % (what, why)])
        elif state == 'already':
            m['already'] += 1
        elif state == 'odd':
            m['odd'].append([shown, note])
        else:
            m['failed'].append([shown, note])
        return out
    if ext == '.hkx' and hkx_bits(data[:24]) == 32:
        rep['left_out']['animations'].append(shown)
        return None
    if ext == '.dll' and dll_bits(data[:4096]) == 32:
        rep['left_out']['dlls'].append(shown)
        return None
    kind = KINDS.get(ext, 'other')
    if ext == '.hkx':
        kind = 'animations'
    elif ext == '.dll':
        kind = 'SKSE plugins'
    rep['copied'][kind] = rep['copied'].get(kind, 0) + 1
    if ext == '.dds':
        why = dds_problem(data[:128])
        if why:
            rep['textures'].append([shown, why])
    return data


def _zip(out, data_out, name):
    path = os.path.join(out, '%s SE.zip' % name)
    tmp = path + '.part'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
        for dp, _dn, fn in os.walk(data_out):
            for f in fn:
                full = os.path.join(dp, f)
                arc = os.path.relpath(full, data_out).replace('\\', '/')
                kind = zipfile.ZIP_STORED if f.lower().endswith(('.bsa', '.fuz', '.xwm', '.zip')) else zipfile.ZIP_DEFLATED
                z.write(full, arc, compress_type=kind)
    home.replace(tmp, path)
    return path


def _notes(rep):
    n = rep['notes']
    n.append('Every converted file was read back by Skyforge; nothing has been tried in the game. Load it in Skyrim SE '
             'and look before you rely on it.')
    if rep['left_out']['animations']:
        n.append('Animations and behaviour files made for the old game (32-bit Havok) were left out: SE can\'t read '
                 'them. They need converting with a Havok tool, or the author\'s SE version.')
    if rep['left_out']['dlls']:
        n.append('SKSE plugins (.dll) for the old game don\'t run under SKSE64 and were left out: the author\'s SE '
                 'version is needed.')
    if rep['copied'].get('scripts'):
        n.append('Scripts are the same in SE and were copied as they are; scripts that use SKSE need SKSE64.')
    if rep['needs']:
        n.append('Its plugins need these masters, which aren\'t part of the game: %s. Use their SE versions.'
                 % ', '.join(rep['needs']))
    if rep['fomod'] or rep['outside']:
        n.append('%s only the files in %s were updated (%d others beside it were not). If its options live in '
                 'separate folders, put the ones you want together in one folder and update that.' % (
                     'The mod has an installer (fomod):' if rep['fomod'] else 'The mod has more than one folder:',
                     '"%s"' % rep['root'] if rep['root'] else 'its top folder', rep['outside']))
    if rep['meshes']['placeholders']:
        n.append('%d old shape data blocks stay in their meshes as empty extra data (nothing points at them), so '
                 'blocks Skyforge doesn\'t read keep their numbers.' % rep['meshes']['placeholders'])
    n.append('Sharing a port of someone else\'s mod (Nexus included) needs the original author\'s permission.')
    # (the card's own: short lines; the rest is in the report)
    rep['card'] = ['Not tried in the game yet: load it in Skyrim SE and look.']
    if rep['fomod'] or rep['outside']:
        rep['card'].append('Only the files in %s were taken (%d beside them weren\'t).' % (
            '"%s"' % rep['root'] if rep['root'] else 'its top folder', rep['outside']))
    rep['card'].append('Sharing a port needs the original author\'s permission.')


def report_text(rep):
    L = ['Update an old mod: %s' % rep['name'], '', 'From: %s' % rep['source'], 'To:   %s' % rep['data'], '']
    L.append('Plugins')
    for p in rep['plugins']:
        if p['state'] == 'converted':
            grown = ', '.join('%s %d' % kv for kv in sorted(p['grown'].items()))
            hv = ('header %.2f -> %.2f' % tuple(p['header'])) if p['header'][0] != p['header'][1] else 'header %.2f kept' % p['header'][0]
            L.append('  %s: converted (%s; %d of %d records to form version 44%s%s)' % (
                p['file'], hv, p['bumped'], p['records'],
                '; fields grown: ' + grown if grown else '',
                '; %d older records left as they are' % p['older'] if p['older'] else ''))
        elif p['state'] == 'already':
            L.append('  %s: already for SE, copied' % p['file'])
        else:
            L.append('  %s: NOT converted, copied as it was: %s' % (p['file'], p.get('error')))
    if not rep['plugins']:
        L.append('  none')
    L.append('Archives')
    for a in rep['archives']:
        if a['state'] == 'converted':
            L.append('  %s: version 104 -> 105, %d files%s' % (a['file'], a['files'], '' if a.get('compressed') else ' (uncompressed)'))
        elif a['state'] == 'already':
            L.append('  %s: already for SE, copied' % a['file'])
        else:
            L.append('  %s: NOT converted, copied as it was: %s' % (a['file'], a.get('error')))
        if a.get('note'):
            L.append('    note: ' + a['note'])
    if not rep['archives']:
        L.append('  none')
    m = rep['meshes']
    L.append('Meshes')
    L.append('  %d converted (%d skinned, %d with particles), %d already for SE' % (m['converted'], m['skinned'],
                                                                                    m['particles'], m['already']))
    for key, title in (('failed', 'NOT converted, copied as they were'), ('odd', 'not Skyrim meshes, copied'),
                       ('kept', 'shapes left as they were inside converted meshes')):
        if m[key]:
            L.append('  %s:' % title)
            L += ['    %s: %s' % tuple(x) for x in m[key]]
    L.append('Copied as they are (the same in SE)')
    L.append('  ' + (', '.join('%s %d' % kv for kv in sorted(rep['copied'].items())) or 'nothing else'))
    if rep['textures']:
        L.append('Textures to look at')
        L += ['  %s: %s' % tuple(x) for x in rep['textures']]
    lo = rep['left_out']
    if lo['animations'] or lo['dlls']:
        L.append('Left out (need other tools or the author)')
        L += ['  animation (32-bit): ' + x for x in lo['animations']]
        L += ['  SKSE plugin: ' + x for x in lo['dlls']]
    L.append('')
    L += ['Note: ' + x for x in rep['notes']]
    if rep.get('zip'):
        L += ['', 'For a mod manager: ' + rep['zip']]
    return '\n'.join(L) + '\n'


# ---------- as its own process ----------

def _put(status_file, **k):
    """How far it has got, for the server to read (as survey.py's: retried while the reader holds the file)."""
    with open(status_file + '.part', 'w', encoding='utf-8') as fh:
        json.dump(dict(k, pid=os.getpid(), when=time.time()), fh)
    final = k.get('state') != 'running'
    for n in range(40 if final else 5):
        try:
            home.replace(status_file + '.part', status_file)
            return
        except PermissionError:
            time.sleep(0.05 * (n + 1))
    if final:
        raise PermissionError('Could not write ' + status_file)


def main(job_path):
    with open(job_path, encoding='utf-8') as fh:
        job = json.load(fh)
    status = job['status']
    last = [0.0]

    def progress(done, total, what):
        if time.time() - last[0] > 0.25:
            last[0] = time.time()
            _put(status, state='running', done=done, total=total, what=what, path=job['path'])
    _put(status, state='running', done=0, total=0, what='Reading the mod', path=job['path'])
    try:
        rep = run(job['path'], job['out'], job.get('zip', True), progress, job.get('game_data'))
    except Exception as e:                      # noqa: BLE001 (said in the dialog)
        import traceback
        traceback.print_exc()
        _put(status, state='error', error=str(e) or e.__class__.__name__)
        return 1
    _put(status, state='done', report=rep)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))

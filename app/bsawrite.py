"""Writing Skyrim Special Edition BSA archives (version 105), as the Creation Kit's Archive tool makes them, for a
plugin's own assets (Get ready to share). The layout is bsa.py's (the reader), written out:

  header (36 bytes): 'BSA\\0', 105, 36, archive flags, folder count, file count, total length of the folder names
  (each with its NUL), total length of the file names (each with its NUL), file-type flags;
  folder records (24 bytes each, sorted by hash): hash u64, file count u32, 0 u32, offset u64 of the folder's block
  plus the total length of the file names (the format's own quirk, as every game archive has it);
  folder blocks: name (length byte counting the NUL, text, NUL), then a 16-byte record per file sorted by hash
  (hash u64, size u32 (bit 30 flips the archive's compression for that file), offset u32 of its data);
  the file names, NUL-terminated, in the same order; then the data (compressed: the original size u32, then an LZ4
  frame).

Names are lower case with backslashes, as the game looks them up. Compression needs the optional `lz4` package; without
it the archive is written uncompressed, which the game reads just the same (it is only bigger)."""
import home
import os
import struct

HAS_DIR_NAMES, HAS_FILE_NAMES, COMPRESSED = 0x1, 0x2, 0x4
# file-type flags (the header's last field), by the top folder
TYPES = {'meshes': 0x1, 'textures': 0x2, 'interface': 0x4, 'sound': 0x8, 'shadersfx': 0x20, 'trees': 0x40,
         'fonts': 0x80}
MISC = 0x100
VOICE = 0x10
# kept uncompressed in a compressed archive (bit 30 of their size): Skyrim SE plays no sound from a compressed file
STORED = ('.wav', '.xwm', '.fuz', '.lip')


def norm(path):
    return path.replace('/', '\\').lower().strip('\\')


def tes_hash(name, is_folder=False):
    """Bethesda's BSA name hash (the same for folders, with no extension, and files)."""
    name = norm(name)
    root, ext = (name, '') if is_folder else os.path.splitext(name)
    if not is_folder and '\\' in root:
        root = root.rsplit('\\', 1)[1]
    b = root.encode('cp1252', 'replace')
    n = len(b)
    h1 = 0
    if n:
        h1 = b[-1] | ((b[-2] if n > 2 else 0) << 8) | (n << 16) | (b[0] << 24)
    h1 |= {'.kf': 0x80, '.nif': 0x8000, '.dds': 0x8080, '.wav': 0x80000000}.get(ext, 0)
    h2 = 0
    for c in b[1:-2]:
        h2 = (h2 * 0x1003F + c) & 0xFFFFFFFF
    h3 = 0
    for c in ext.encode('cp1252', 'replace'):
        h3 = (h3 * 0x1003F + c) & 0xFFFFFFFF
    return (((h2 + h3) & 0xFFFFFFFF) << 32) | h1


def _lz4():
    try:
        import lz4.frame
        return lambda d: lz4.frame.compress(d, compression_level=9, content_checksum=False)
    except ImportError:
        return None


def file_types(paths):
    t = 0
    for p in paths:
        top = norm(p).split('\\')[0]
        if top == 'sound' and '\\voice\\' in '\\' + norm(p):
            t |= VOICE
        t |= TYPES.get(top, MISC)
    return t


def write(path, files, compress=True):
    """files: {'meshes\\\\x\\\\y.nif': bytes or a path on disk}. Writes the archive to `path` (a temporary name first,
    then swapped in). Returns {'files', 'compressed', 'bytes'}. Raises ValueError for names the format can't hold."""
    comp = _lz4() if compress else None
    by_folder = {}
    for name, src in files.items():
        n = norm(name)
        if '\\' not in n:
            raise ValueError('%s: a file in an archive needs a folder' % name)
        folder, fname = n.rsplit('\\', 1)
        if len(folder) > 254 or len(fname) > 254:
            raise ValueError('%s: the name is too long for an archive' % name)
        try:
            n.encode('cp1252')
        except UnicodeEncodeError:
            raise ValueError('%s: an archive can only hold names in Western letters; rename the file' % name)
        by_folder.setdefault(folder, []).append((fname, src))
    folders = sorted(by_folder, key=lambda f: tes_hash(f, True))
    hashes = [tes_hash(f, True) for f in folders]
    if len(set(hashes)) != len(hashes):
        raise ValueError('two folders with the same hash')
    for f in folders:
        by_folder[f].sort(key=lambda x: tes_hash(x[0]))
    nfiles = sum(len(v) for v in by_folder.values())
    dir_names_len = sum(len(f.encode('cp1252')) + 1 for f in folders)
    file_names_len = sum(len(fn.encode('cp1252')) + 1 for v in by_folder.values() for fn, _s in v)
    flags = HAS_DIR_NAMES | HAS_FILE_NAMES | (COMPRESSED if comp else 0)
    # where everything goes
    head = 36
    folder_recs = head + 24 * len(folders)
    blocks_at, pos = [], folder_recs
    for f in folders:
        blocks_at.append(pos)
        pos += 1 + len(f.encode('cp1252')) + 1 + 16 * len(by_folder[f])
    names_at = pos
    data_at = names_at + file_names_len
    tmp = path + '.skyforge-new'
    total_in = total_out = 0
    with open(tmp, 'wb') as out:
        out.write(b'\0' * data_at)                  # (the tables, filled in once the data's sizes are known)
        recs = {}
        for f in folders:
            for fname, src in by_folder[f]:
                if isinstance(src, (bytes, bytearray)):
                    data = bytes(src)
                else:
                    with open(src, 'rb') as fh:
                        data = fh.read()
                total_in += len(data)
                stored = bool(comp) and fname.endswith(STORED)
                if comp and not stored:
                    blob = struct.pack('<I', len(data)) + (comp(data) if data else b'')
                else:
                    blob = data
                recs[(f, fname)] = (out.tell(), len(blob) | (0x40000000 if stored else 0))
                if out.tell() + len(blob) > 0xFFFFFFFF:
                    raise ValueError('The archive would be over 4 GB: split it (textures in their own archive)')
                out.write(blob)
                total_out += len(blob)
        end = out.tell()
        out.seek(0)
        out.write(struct.pack('<4sIIIIIIII', b'BSA\0', 105, head, flags, len(folders), nfiles, dir_names_len,
                              file_names_len, file_types(files)))
        for f, h, at in zip(folders, hashes, blocks_at):
            out.write(struct.pack('<QIIQ', h, len(by_folder[f]), 0, at + file_names_len))
        for f in folders:
            fb = f.encode('cp1252')
            out.write(struct.pack('<B', len(fb) + 1) + fb + b'\0')
            for fname, _s in by_folder[f]:
                off, size = recs[(f, fname)]
                out.write(struct.pack('<QII', tes_hash(fname), size, off))
        for f in folders:
            for fname, _s in by_folder[f]:
                out.write(fname.encode('cp1252') + b'\0')
        assert out.tell() == data_at
    home.replace(tmp, path)
    return {'files': nfiles, 'compressed': bool(comp), 'bytes': end, 'from': total_in}

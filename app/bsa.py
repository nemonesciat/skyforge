"""Reader for Skyrim BSA archives: version 105 (Special Edition, LZ4) and 104 (the original Skyrim, zlib; also
Fallout 3 / New Vegas, which FOLab's reader this comes from was written for). Read-only.

Header (36 bytes): 'BSA\\0', version, offset of the folder records (36), archive flags, folder count, file count,
total length of folder names, total length of file names, file-type flags. Then one 16-byte record per folder
(name hash, file count, offset: 16 bytes in 104; 24 in 105, the offset grown to 64 bits after 4 bytes of
padding); then, per folder, its name (length byte, text, NUL) and a 16-byte record per file
(name hash, size, offset into the archive); then every file name, NUL-terminated, in the same order."""
import mmap
import os
import struct
import threading
import zlib

import lz4frame

ENC = 'cp1252'

HAS_DIR_NAMES = 0x1
HAS_FILE_NAMES = 0x2
COMPRESSED_DEFAULT = 0x4
EMBEDDED_NAMES = 0x100      # each file's data starts with its full path (length byte + text)
SIZE_TOGGLE = 0x40000000    # in a file's size: flips the archive's compression default for that file


def norm(path):
    return path.replace('/', '\\').lower().lstrip('\\')


class Archive:
    """An archive; files maps 'meshes\\foo\\bar.nif' to (offset, size, compressed).

    Mapped and kept open; or, let_go=True, only its list of files kept, each read opening the file for that read
    alone, so another tool can rebuild the archive while Skyforge runs (Windows refuses to replace a file held open).
    A let-go archive found changed on disk at a read reads its list again first."""

    def __init__(self, path, let_go=False):
        self.path = path
        self.let_go = let_go
        self._lock = threading.Lock()
        with open(path, 'rb') as f:
            self._index(f)
        if not let_go:
            self._f = open(path, 'rb')
            self.mm = mmap.mmap(self._f.fileno(), 0, access=mmap.ACCESS_READ)

    def _index(self, f):
        """The header and list of files from an open archive (mapped for the reading only)."""
        st = os.fstat(f.fileno())
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            self._parse(mm)
        finally:
            mm.close()
        self.stamp = (st.st_size, st.st_mtime_ns)

    def _parse(self, mm):
        path, unpack = self.path, struct.unpack_from
        magic, version, off, self.flags, nfolders, nfiles, _dlen, _flen, self.types = unpack('<4sIIIIIIII', mm, 0)
        if magic != b'BSA\0' or version not in (104, 105):
            raise ValueError('%s: not a Skyrim BSA (%r, version %d)' % (path, magic, version))
        self.version = version
        if not (self.flags & HAS_DIR_NAMES and self.flags & HAS_FILE_NAMES):
            raise ValueError('%s: archive without names is not supported' % path)
        step = 24 if version == 105 else 16
        counts = [unpack('<QI', mm, off + step * i)[1] for i in range(nfolders)]
        pos = off + step * nfolders
        entries = []
        for n in counts:
            ln = mm[pos]
            folder = mm[pos + 1:pos + ln].decode(ENC, 'replace')     # ln includes the NUL
            pos += 1 + ln
            for _ in range(n):
                _h, size, foff = unpack('<QII', mm, pos)
                entries.append((folder, size, foff))
                pos += 16
        files = {}              # (made whole, then put in place: a read in another thread never sees half a list)
        compressed_default = bool(self.flags & COMPRESSED_DEFAULT)
        for folder, size, foff in entries:
            j = mm.find(b'\0', pos)
            name = mm[pos:j].decode(ENC, 'replace')
            pos = j + 1
            comp = compressed_default != bool(size & SIZE_TOGGLE)
            files[norm(folder + '\\' + name)] = (foff, size & 0x3FFFFFFF, comp)
        if len(files) != nfiles:
            raise ValueError('%s: read %d files, header says %d' % (path, len(files), nfiles))
        self.files = files

    def close(self):
        if not self.let_go:
            self.mm.close()
            self._f.close()

    def changed_on_disk(self):
        """The file's size or time differs from when its list was read (gone counts as changed)."""
        try:
            st = os.stat(self.path)
        except OSError:
            return True
        return (st.st_size, st.st_mtime_ns) != self.stamp

    def __contains__(self, path):
        return norm(path) in self.files

    def read(self, path):
        if not self.let_go:
            off, size, comp = self.files[norm(path)]
            return self._unpack(path, self.mm, off, size, comp)
        with open(self.path, 'rb') as f:
            st = os.fstat(f.fileno())
            if (st.st_size, st.st_mtime_ns) != self.stamp:
                with self._lock:        # (rebuilt since: its files may lie elsewhere now, or be gone: KeyError)
                    if (st.st_size, st.st_mtime_ns) != self.stamp:
                        self._index(f)
            off, size, comp = self.files[norm(path)]
            f.seek(off)
            data = f.read(size)
        return self._unpack(path, data, 0, size, comp)

    def _unpack(self, path, mm, off, size, comp):
        if self.flags & EMBEDDED_NAMES:
            skip = 1 + mm[off]
            off, size = off + skip, size - skip
        if comp:
            want = struct.unpack_from('<I', mm, off)[0]
            if want == 0:
                return b''
            if self.version == 105:
                out = lz4frame.decompress(mm[off + 4:off + size], want)
            else:
                # decompressobj, not decompress: a few of New Vegas's own streams lack the closing checksum
                out = zlib.decompressobj().decompress(mm[off + 4:off + size])
            if len(out) != want:
                raise ValueError('%s inflated to %d bytes, expected %d' % (path, len(out), want))
            return out
        return mm[off:off + size]


if __name__ == '__main__':
    import sys
    a = Archive(sys.argv[1])
    print('%d files, flags %#x, types %#x' % (len(a.files), a.flags, a.types))
    for p in list(a.files)[:12]:
        d = a.read(p)
        print('  %-70s %8d  %r' % (p, len(d), d[:24]))

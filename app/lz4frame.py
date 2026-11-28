"""LZ4 frame decompression, as Skyrim Special Edition's archives (BSA version 105) pack their files.

Uses the `lz4` package when it happens to be installed (much faster); otherwise this pure-Python decoder, which is
plenty for one mesh or texture at a time.

A frame: magic 04 22 4D 18, a flag byte (FLG), a block-size byte (BD), the content size if FLG says so (8 bytes),
a dictionary ID if FLG says so (4 bytes), a header checksum byte. Then blocks, each a 32-bit size (top bit set: stored
as it is) and its bytes (and a 4-byte checksum when FLG says blocks carry one), ending with a size of 0, then a
4-byte checksum of the whole content when FLG says so. Blocks may refer back into earlier blocks, so all are decoded
into one buffer.

A block is a run of sequences: a token byte (high 4 bits: how many literal bytes follow; low 4: match length less 4),
lengths of 15 continued by bytes added on until one isn't 255, the literals, then a 2-byte offset back into what's
been written and the match to copy from there (it may overlap what it writes: a repeating pattern). The last
sequence has literals only."""
import struct

try:
    import lz4.frame as _fast
except ImportError:         # (standard library only: the decoder below)
    _fast = None

MAGIC = 0x184D2204


def _block(src, i, end, out):
    while i < end:
        t = src[i]
        i += 1
        n = t >> 4
        if n == 15:
            while True:
                b = src[i]
                i += 1
                n += b
                if b != 255:
                    break
        if n:
            out += src[i:i + n]
            i += n
        if i >= end:
            break
        off = src[i] | (src[i + 1] << 8)
        i += 2
        m = t & 15
        if m == 15:
            while True:
                b = src[i]
                i += 1
                m += b
                if b != 255:
                    break
        m += 4
        start = len(out) - off
        if off <= 0 or start < 0:
            raise ValueError('lz4: match reaches before the start')
        if off >= m:
            out += out[start:start + m]
        else:
            pat = bytes(out[start:])
            q, r = divmod(m, off)
            out += pat * q + pat[:r]


def decompress(data, size_hint=0):
    """The content of one LZ4 frame (bytes or memoryview)."""
    if _fast is not None:
        return _fast.decompress(bytes(data))
    src = memoryview(data) if not isinstance(data, memoryview) else data
    if struct.unpack_from('<I', src, 0)[0] != MAGIC:
        raise ValueError('lz4: not a frame')
    flg = src[4]
    i = 6
    if flg & 0x08:
        i += 8
    if flg & 0x01:
        i += 4
    i += 1                                  # header checksum
    out = bytearray()
    block_sum = 4 if flg & 0x10 else 0
    while True:
        n = struct.unpack_from('<I', src, i)[0]
        i += 4
        if n == 0:
            break
        if n & 0x80000000:
            n &= 0x7FFFFFFF
            out += src[i:i + n]
        else:
            _block(src, i, i + n, out)
        i += n + block_sum
    return bytes(out)


def _selftest():
    import os
    if _fast is None:
        print('lz4 package not installed: pure-Python only')
        return
    for size in (0, 1, 100, 70000, 300000):
        raw = os.urandom(size // 3) + b'abcabcabc' * (size // 27) + bytes(size // 3)
        packed = _fast.compress(raw)
        g = globals()
        saved, g['_fast'] = g['_fast'], None
        try:
            assert decompress(packed) == raw, size
        finally:
            g['_fast'] = saved
    print('pure-Python decoder agrees with the lz4 package')


if __name__ == '__main__':
    _selftest()

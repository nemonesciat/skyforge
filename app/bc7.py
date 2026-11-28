"""BC7 (and BC4 / BC5) block decoding, for Skyrim Special Edition's textures. Standard library only.

BC7 keeps each 4 x 4 block of pixels in 16 bytes, read as one 128-bit number from its lowest bit up. The block
starts with its mode: as many 0 bits as the mode number, then a 1. A mode says how many subsets the block's pixels
are split into (1-3, the split chosen from a fixed table by the partition number), how many bits each endpoint
colour and alpha has, whether endpoints carry a p-bit (one more low bit, per endpoint or shared per subset), how many
bits each pixel's index has, and for modes 4 and 5 a rotation (alpha swapped with one colour channel afterwards) and
a second set of indices for alpha. All endpoints' red come first, then green, blue, alpha; then p-bits; then indices.
The first pixel of each subset (its anchor) stores its index with one bit fewer: the top bit is always 0.
A pixel's colour is ((64 - w) * e0 + w * e1 + 32) >> 6 per channel, w taken from the weight table for its index.

BC4 is DXT5's alpha block on its own (one channel); BC5 is two of them (red, green: a normal map's x and y)."""

#           subsets, partition bits, rotation bits, index-selection bits, colour bits, alpha bits,
#           endpoint p-bits, shared p-bits, index bits, second index bits
MODES = [(3, 4, 0, 0, 4, 0, 1, 0, 3, 0),
         (2, 6, 0, 0, 6, 0, 0, 1, 3, 0),
         (3, 6, 0, 0, 5, 0, 0, 0, 2, 0),
         (2, 6, 0, 0, 7, 0, 1, 0, 2, 0),
         (1, 0, 2, 1, 5, 6, 0, 0, 2, 3),
         (1, 0, 2, 0, 7, 8, 0, 0, 2, 2),
         (1, 0, 0, 0, 7, 7, 1, 0, 4, 0),
         (2, 6, 0, 0, 5, 5, 1, 0, 2, 0)]

WEIGHTS = {2: (0, 21, 43, 64), 3: (0, 9, 18, 27, 37, 46, 55, 64),
           4: (0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64)}

# Two subsets: bit i set means pixel i (row by row) is in subset 1.
P2 = (0xCCCC, 0x8888, 0xEEEE, 0xECC8, 0xC880, 0xFEEC, 0xFEC8, 0xEC80, 0xC800, 0xFFEC, 0xFE80, 0xE800, 0xFFE8,
      0xFF00, 0xFFF0, 0xF000, 0xF710, 0x008E, 0x7100, 0x08CE, 0x008C, 0x7310, 0x3100, 0x8CCE, 0x088C, 0x3110,
      0x6666, 0x366C, 0x17E8, 0x0FF0, 0x718E, 0x399C, 0xAAAA, 0xF0F0, 0x5A5A, 0x33CC, 0x3C3C, 0x55AA, 0x9696,
      0xA55A, 0x73CE, 0x13C8, 0x324C, 0x3BDC, 0x6996, 0xC33C, 0x9966, 0x0660, 0x0272, 0x04E4, 0x4E40, 0x2720,
      0xC936, 0x936C, 0x39C6, 0x639C, 0x9336, 0x9CC6, 0x817E, 0xE718, 0xCCF0, 0x0FCC, 0x7744, 0xEE22)
# Three subsets: 2 bits a pixel, pixel i at bits 2i.
P3 = (0xAA685050, 0x6A5A5040, 0x5A5A4200, 0x5450A0A8, 0xA5A50000, 0xA0A05050, 0x5555A0A0, 0x5A5A5050,
      0xAA550000, 0xAA555500, 0xAAAA5500, 0x90909090, 0x94949494, 0xA4A4A4A4, 0xA9A59450, 0x2A0A4250,
      0xA5945040, 0x0A425054, 0xA5A5A500, 0x55A0A0A0, 0xA8A85454, 0x6A6A4040, 0xA4A45000, 0x1A1A0500,
      0x0050A4A4, 0xAAA59090, 0x14696914, 0x69691400, 0xA08585A0, 0xAA821414, 0x50A4A450, 0x6A5A0200,
      0xA9A58000, 0x5090A0A8, 0xA8A09050, 0x24242424, 0x00AA5500, 0x24924924, 0x24499224, 0x50A50A50,
      0x500AA550, 0xAAAA4444, 0x66660000, 0xA5A0A5A0, 0x50A050A0, 0x69286928, 0x44AAAA44, 0x66666600,
      0xAA444444, 0x54A854A8, 0x95809580, 0x96969600, 0xA85454A8, 0x80959580, 0xAA141414, 0x96960000,
      0xAAAA1414, 0xA05050A0, 0xA0A5A5A0, 0x96000000, 0x40804080, 0xA9A8A9A8, 0xAAAAAA44, 0x2A4A5254)
# The anchor pixel of the second subset (two subsets), and of the second and third (three subsets).
A2 = (15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 2, 8, 2, 2, 8, 8, 15, 2, 8, 2, 2, 8, 8, 2, 2,
      15, 15, 6, 8, 2, 8, 15, 15, 2, 8, 2, 2, 2, 15, 15, 6, 6, 2, 6, 8, 15, 15, 2, 2, 15, 15, 15, 15, 15, 2, 2, 15)
A3B = (3, 3, 15, 15, 8, 3, 15, 15, 8, 8, 6, 6, 6, 5, 3, 3, 3, 3, 8, 15, 3, 3, 6, 10, 5, 8, 8, 6, 8, 5, 15, 15,
       8, 15, 3, 5, 6, 10, 8, 15, 15, 3, 15, 5, 15, 15, 15, 15, 3, 15, 5, 5, 5, 8, 5, 10, 5, 10, 8, 13, 15, 12, 3, 3)
A3C = (15, 8, 8, 3, 15, 15, 3, 8, 15, 15, 15, 15, 15, 15, 15, 8, 15, 8, 15, 3, 15, 8, 15, 8, 3, 15, 6, 10, 15, 15, 10, 8,
       15, 3, 15, 10, 10, 8, 9, 10, 6, 15, 8, 15, 3, 6, 6, 8, 15, 3, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 3, 15, 15, 8)


def _subsets(ns, part):
    """(subset of each pixel, anchor pixel of each subset)."""
    if ns == 1:
        return (0,) * 16, (0,)
    if ns == 2:
        m = P2[part]
        return tuple((m >> i) & 1 for i in range(16)), (0, A2[part])
    m = P3[part]
    return tuple((m >> (2 * i)) & 3 for i in range(16)), (0, A3B[part], A3C[part])


_SUBSETS = {(ns, p): _subsets(ns, p) for ns in (1, 2, 3) for p in range(64 if ns > 1 else 1)}


def _expand(v, n):
    v <<= 8 - n
    return v | (v >> n)


def block(b, off=0):
    """The 16 pixels (r, g, b, a) of one BC7 block, row by row."""
    v = int.from_bytes(b[off:off + 16], 'little')
    mode = 0
    while mode < 8 and not (v >> mode) & 1:
        mode += 1
    if mode == 8:
        return [(0, 0, 0, 0)] * 16                  # (reserved: transparent black, as the format says)
    pos = mode + 1

    def take(n):
        nonlocal pos
        x = (v >> pos) & ((1 << n) - 1)
        pos += n
        return x

    ns, pb, rb, isb, cb, ab, epb, spb, ib, ib2 = MODES[mode]
    part = take(pb)
    rot = take(rb)
    sel = take(isb)
    ne = ns * 2
    ends = [[0, 0, 0, 0] for _ in range(ne)]
    for c in range(3):
        for e in range(ne):
            ends[e][c] = take(cb)
    if ab:
        for e in range(ne):
            ends[e][3] = take(ab)
    bits_c, bits_a = cb, ab
    if epb:
        for e in range(ne):
            p = take(1)
            for c in range(4 if ab else 3):
                ends[e][c] = (ends[e][c] << 1) | p
        bits_c, bits_a = cb + 1, ab + 1 if ab else 0
    elif spb:
        for s in range(ns):
            p = take(1)
            for e in (2 * s, 2 * s + 1):
                for c in range(3):
                    ends[e][c] = (ends[e][c] << 1) | p
        bits_c = cb + 1
    for e in ends:
        for c in range(3):
            e[c] = _expand(e[c], bits_c)
        e[3] = _expand(e[3], bits_a) if ab else 255
    sub, anchors = _SUBSETS[(ns, part)]
    idx = []
    for i in range(16):
        idx.append(take(ib - 1 if i in anchors else ib))
    idx2 = [take(ib2 - 1 if i == 0 else ib2) for i in range(16)] if ib2 else None
    wc, wa = WEIGHTS[ib], WEIGHTS[ib]
    ic, ia = idx, idx
    if idx2 is not None:
        if sel:
            ic, ia, wc, wa = idx2, idx, WEIGHTS[ib2], WEIGHTS[ib]
        else:
            ic, ia, wc, wa = idx, idx2, WEIGHTS[ib], WEIGHTS[ib2]
    out = []
    for i in range(16):
        s = sub[i]
        e0, e1 = ends[2 * s], ends[2 * s + 1]
        w = wc[ic[i]]
        px = [((64 - w) * e0[c] + w * e1[c] + 32) >> 6 for c in range(3)]
        w = wa[ia[i]]
        px.append(((64 - w) * e0[3] + w * e1[3] + 32) >> 6)
        if rot:
            px[3], px[rot - 1] = px[rot - 1], px[3]
        out.append(tuple(px))
    return out


def channel(b, off=0):
    """The 16 values (0-255) of one BC4 block (DXT5's alpha block), row by row."""
    a0, a1 = b[off], b[off + 1]
    pal = [a0, a1] + ([((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)] if a0 > a1
                      else [((5 - k) * a0 + k * a1) // 5 for k in range(1, 5)] + [0, 255])
    v = int.from_bytes(b[off + 2:off + 8], 'little')
    return [pal[(v >> (3 * i)) & 7] for i in range(16)]

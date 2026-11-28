"""PNG, as far as height maps need it (standard library only): greyscale written at 16 bits with a text note, and
read back from greyscale or colour, 8 or 16 bits (the first channel is the height), any of the five row filters.
Interlaced and paletted images are refused: height map tools don't make them."""
import struct
import zlib

SIGNATURE = b'\x89PNG\r\n\x1a\n'


class PngError(ValueError):
    pass


def _chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_gray16(width, height, values, text=None):
    """values: width*height ints 0..65535, the top row first. text: {keyword: str} kept as tEXt chunks."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        raw += struct.pack('>%dH' % width, *values[y * width:(y + 1) * width])
    out = SIGNATURE + _chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 16, 0, 0, 0, 0))
    for k, v in (text or {}).items():
        out += _chunk(b'tEXt', k.encode('latin-1') + b'\0' + v.encode('latin-1'))
    return out + _chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + _chunk(b'IEND', b'')


def read(data):
    """(width, height, values 0..1 the top row first, {tEXt keyword: text})."""
    if not data.startswith(SIGNATURE):
        raise PngError('That isn\'t a PNG image.')
    p, idat, text, head = 8, bytearray(), {}, None
    while p + 8 <= len(data):
        n, tag = struct.unpack_from('>I4s', data, p)
        body = data[p + 8:p + 8 + n]
        p += 12 + n
        if tag == b'IHDR':
            head = struct.unpack('>IIBBBBB', body)
        elif tag == b'IDAT':
            idat += body
        elif tag == b'tEXt' and b'\0' in body:
            k, v = body.split(b'\0', 1)
            text[k.decode('latin-1')] = v.decode('latin-1')
        elif tag == b'IEND':
            break
    if not head:
        raise PngError('The PNG has no header.')
    w, h, depth, ctype, _comp, _filt, interlace = head
    if interlace:
        raise PngError('Interlaced PNGs aren\'t read: save it without interlacing.')
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    if channels is None or depth not in (8, 16):
        raise PngError('Only greyscale or colour PNGs of 8 or 16 bits are read (this one is type %d, %d bits).'
                       % (ctype, depth))
    bpp = channels * depth // 8
    stride = w * bpp
    raw = zlib.decompress(bytes(idat))
    if len(raw) < h * (stride + 1):
        raise PngError('The PNG\'s image data is short.')
    prev = bytearray(stride)
    vals = []
    top = 65535.0 if depth == 16 else 255.0
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
        elif f != 0:
            raise PngError('The PNG has an unknown row filter (%d).' % f)
        if depth == 16:
            vals += [((line[i] << 8) | line[i + 1]) / top for i in range(0, stride, bpp)]
        else:
            vals += [line[i] / top for i in range(0, stride, bpp)]
        prev = line
    return w, h, vals, text

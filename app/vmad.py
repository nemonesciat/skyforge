"""Scripts attached to a record or a reference (the VMAD field), in plain shapes and back.

    version i16, object format i16 (1: form ID then alias; 2: alias, unused, form ID), script count u16;
    a script: name (u16 length + text), status u8, property count u16;
    a property: name, type u8, status u8, value: 1 object (8 bytes), 2 string, 3 int32, 4 float, 5 bool (u8),
    11-15 arrays of those (u32 count first).

Shape: {'version', 'objfmt', 'scripts': [{'name', 'status', 'props': [{'name', 'type', 'status', 'value'}]}]};
an object value is [key, name, alias]. Quest and dialogue fragments after the scripts aren't read: such a VMAD is
left as it is (decode returns None). Text is latin-1 both ways, so every byte comes back as it was."""
import struct

TYPES = {1: 'Object', 2: 'String', 3: 'Int', 4: 'Float', 5: 'Bool', 11: 'Object[]', 12: 'String[]', 13: 'Int[]',
         14: 'Float[]', 15: 'Bool[]'}
BY_NAME = {v.lower(): k for k, v in TYPES.items()}
STATUS_EDITED = 1


def _wstr(b, p):
    n = struct.unpack_from('<H', b, p)[0]
    return b[p + 2:p + 2 + n].decode('latin-1'), p + 2 + n


def decode(b, key_of, name_of):
    """The scripts in a VMAD, or None when it holds more than scripts (fragments) or can't be read."""
    try:
        ver, fmt, n = struct.unpack_from('<hhH', b, 0)
        p = 6

        def obj(p):
            if fmt == 1:
                v, alias, unused = struct.unpack_from('<IhH', b, p)
            else:
                alias, unused, v = struct.unpack_from('<hHI', b, p)
            o = [key_of(v) if v else '', name_of(v) if v else '', alias]
            if unused:
                o.append(unused)
            return o, p + 8
        scripts = []
        for _ in range(n):
            name, p = _wstr(b, p)
            status = b[p]
            count = struct.unpack_from('<H', b, p + 1)[0]
            p += 3
            props = []
            for _ in range(count):
                pname, p = _wstr(b, p)
                t, st = b[p], b[p + 1]
                p += 2
                if t == 1:
                    v, p = obj(p)
                elif t == 2:
                    v, p = _wstr(b, p)
                elif t == 3:
                    v = struct.unpack_from('<i', b, p)[0]; p += 4
                elif t == 4:
                    v = struct.unpack_from('<f', b, p)[0]; p += 4
                elif t == 5:
                    v = b[p]; p += 1
                elif t in (11, 12, 13, 14, 15):
                    c = struct.unpack_from('<I', b, p)[0]
                    p += 4
                    v = []
                    for _ in range(c):
                        if t == 11:
                            x, p = obj(p)
                        elif t == 12:
                            x, p = _wstr(b, p)
                        elif t == 13:
                            x = struct.unpack_from('<i', b, p)[0]; p += 4
                        elif t == 14:
                            x = struct.unpack_from('<f', b, p)[0]; p += 4
                        else:
                            x = b[p]; p += 1
                        v.append(x)
                else:
                    return None
                props.append({'name': pname, 'type': t, 'status': st, 'value': v})
            scripts.append({'name': name, 'status': status, 'props': props})
        if p != len(b):
            return None
        return {'version': ver, 'objfmt': fmt, 'scripts': scripts}
    except (struct.error, IndexError, UnicodeDecodeError):
        return None


def encode(d, fid_of):
    """VMAD bytes from the shape. fid_of(key) -> form ID as written ('' -> 0)."""
    fmt = int(d.get('objfmt', 2))
    out = [struct.pack('<hhH', int(d.get('version', 5)), fmt, len(d['scripts']))]

    def wstr(s):
        e = str(s).encode('latin-1', 'replace')
        return struct.pack('<H', len(e)) + e

    def obj(o):
        o = list(o) if isinstance(o, (list, tuple)) else [o, '', -1]
        key, alias = o[0], int(o[2]) if len(o) > 2 else -1
        unused = int(o[3]) if len(o) > 3 else 0
        v = fid_of(key) if key else 0
        return struct.pack('<IhH', v, alias, unused) if fmt == 1 else struct.pack('<hHI', alias, unused, v)
    for s in d['scripts']:
        out.append(wstr(s['name']) + struct.pack('<BH', int(s.get('status', 0)), len(s['props'])))
        for pr in s['props']:
            t, v = int(pr['type']), pr['value']
            out.append(wstr(pr['name']) + struct.pack('<BB', t, int(pr.get('status', STATUS_EDITED))))
            if t == 1:
                out.append(obj(v))
            elif t == 2:
                out.append(wstr(v))
            elif t == 3:
                out.append(struct.pack('<i', int(v)))
            elif t == 4:
                out.append(struct.pack('<f', float(v)))
            elif t == 5:
                out.append(struct.pack('<B', 1 if v else 0))
            else:
                out.append(struct.pack('<I', len(v)))
                for x in v:
                    out.append(obj(x) if t == 11 else wstr(x) if t == 12 else struct.pack('<i', int(x)) if t == 13
                               else struct.pack('<f', float(x)) if t == 14 else struct.pack('<B', 1 if x else 0))
    return b''.join(out)


def keys_in(d):
    """The form keys a scripts shape points at."""
    out = []

    def obj(o):
        if isinstance(o, (list, tuple)) and o and o[0]:
            out.append(o[0])
    for s in (d or {}).get('scripts', []):
        for pr in s['props']:
            if pr['type'] == 1:
                obj(pr['value'])
            elif pr['type'] == 11:
                for o in pr['value']:
                    obj(o)
    return out

"""Scripts attached to a record or a reference (the VMAD field), in plain shapes and back.

    version i16, object format i16 (1: form ID then alias; 2: alias, unused, form ID), script count u16;
    a script: name (u16 length + text), status u8, property count u16;
    a property: name, type u8, status u8, value: 1 object (8 bytes), 2 string, 3 int32, 4 float, 5 bool (u8),
    11-15 arrays of those (u32 count first).
    A quest's goes on: extra i8, fragment count u16, its fragment script's name; each fragment: stage u16,
    unknown i16, log entry i32, flag u8, script name, function name; then alias count u16, each alias: an object
    (the alias and its quest), version i16, object format i16, script count u16, scripts as above.

Shape: {'version', 'objfmt', 'scripts': [{'name', 'status', 'props': [{'name', 'type', 'status', 'value'}]}],
'quest'?: {'extra', 'file', 'fragments': [...], 'aliases': [{'alias', 'version', 'objfmt', 'scripts'}]}}; an
object value is [key, name, alias(, unused)]. A response's / package's go on as 'info', a scene's as 'scene', a
perk's as 'perk' (extra i8, its fragment script's name, fragment count u16; each fragment: index u16 (the one in its
entry point's EPF3), unknown i16, unknown u8 (1), script name, function name: all 18 perks with fragments in the
game lay back). Text is latin-1 both ways, so every byte comes back as it was."""
import struct

TYPES = {1: 'Object', 2: 'String', 3: 'Int', 4: 'Float', 5: 'Bool', 11: 'Object[]', 12: 'String[]', 13: 'Int[]',
         14: 'Float[]', 15: 'Bool[]'}
BY_NAME = {v.lower(): k for k, v in TYPES.items()}
STATUS_EDITED = 1


class _Reader:
    def __init__(self, b, key_of, name_of):
        self.b, self.p, self.key_of, self.name_of = b, 0, key_of, name_of

    def take(self, fmt):
        v = struct.unpack_from(fmt, self.b, self.p)
        self.p += struct.calcsize(fmt)
        return v if len(v) > 1 else v[0]

    def wstr(self):
        n = self.take('<H')
        s = self.b[self.p:self.p + n].decode('latin-1')
        if len(s) != n:
            raise struct.error('short text')
        self.p += n
        return s

    def obj(self, fmt):
        # (format 2, the game's commonest: unused u16 first, then the alias i16 (-1 = none), then the form ID: measured
        # over Skyrim.esm's 23,352 object values, the first is always 0 and the second -1 or an alias ID. Read the other
        # way round until 3 Dec 2026, which laid the game's bytes back exactly but put the alias of every value Skyforge
        # built in the unused slot: the game read [quest, '', -1] as "alias 0 of quest" and refused it)
        if fmt == 1:
            v, alias, unused = self.take('<IhH')
        else:
            unused, alias, v = self.take('<HhI')
        o = [self.key_of(v) if v else '', self.name_of(v) if v else '', alias]
        if unused:
            o.append(unused)
        return o

    def scripts(self, fmt, n):
        out = []
        for _ in range(n):
            name = self.wstr()
            status, count = self.take('<BH')
            props = []
            for _ in range(count):
                pname = self.wstr()
                t, st = self.take('<BB')
                if t == 1:
                    v = self.obj(fmt)
                elif t == 2:
                    v = self.wstr()
                elif t == 3:
                    v = self.take('<i')
                elif t == 4:
                    v = self.take('<f')
                elif t == 5:
                    v = self.take('<B')
                elif t in (11, 12, 13, 14, 15):
                    c = self.take('<I')
                    v = [self.obj(fmt) if t == 11 else self.wstr() if t == 12 else self.take('<i') if t == 13
                         else self.take('<f') if t == 14 else self.take('<B') for _ in range(c)]
                else:
                    raise struct.error('property type %d' % t)
                props.append({'name': pname, 'type': t, 'status': st, 'value': v})
            out.append({'name': name, 'status': status, 'props': props})
        return out


def decode(b, key_of, name_of, rtype=None):
    """The scripts in a VMAD (a quest's with its fragments and aliases' scripts), or None when it holds fragments
    of a kind not read yet, or can't be read."""
    try:
        r = _Reader(b, key_of, name_of)
        ver, fmt, n = r.take('<hhH')
        d = {'version': ver, 'objfmt': fmt, 'scripts': r.scripts(fmt, n)}
        if r.p != len(b) and rtype == 'QUST':
            q = {'extra': r.take('<b')}
            nf = r.take('<H')
            q['file'] = r.wstr()
            q['fragments'] = []
            for _ in range(nf):
                stage, unk, log, flag = r.take('<HhiB')
                q['fragments'].append({'stage': stage, 'unknown': unk, 'log': log, 'flag': flag,
                                       'script': r.wstr(), 'function': r.wstr()})
            q['aliases'] = []
            for _ in range(r.take('<H')):
                alias = r.obj(fmt)
                av, af, an = r.take('<hhH')
                q['aliases'].append({'alias': alias, 'version': av, 'objfmt': af, 'scripts': r.scripts(af, an)})
            d['quest'] = q
        elif r.p != len(b) and rtype == 'SCEN':
            # (a scene's: like a response's begin / end, then its phases' fragments: count u16; each flags u8
            # (1 start, 2 end), phase u8, unknown i16, u8 (0), i8 (1), script name, function name)
            extra, flags = r.take('<bB')
            i = {'extra': extra, 'flags': flags, 'file': r.wstr()}
            for bit, k in ((1, 'begin'), (2, 'end')):
                if flags & bit:
                    unk = r.take('<b')
                    i[k] = {'unknown': unk, 'script': r.wstr(), 'function': r.wstr()}
            i['phases'] = []
            for _ in range(r.take('<H')):
                pf, ph, u1, u2, u3 = r.take('<BBhBb')
                i['phases'].append({'flags': pf, 'phase': ph, 'unknown': u1, 'unknown2': u2, 'unknown3': u3,
                                    'script': r.wstr(), 'function': r.wstr()})
            d['scene'] = i
        elif r.p != len(b) and rtype == 'PERK':
            k = {'extra': r.take('<b'), 'file': r.wstr(), 'fragments': []}
            for _ in range(r.take('<H')):
                idx, u1, u2 = r.take('<HhB')
                k['fragments'].append({'index': idx, 'unknown': u1, 'unknown2': u2, 'script': r.wstr(), 'function': r.wstr()})
            d['perk'] = k
        elif r.p != len(b) and rtype in ('INFO', 'PACK'):
            # (a response's: extra i8, flags u8 (1 begin, 2 end), its fragment script's name, then each fragment:
            # unknown i8, script name, function name; a package's the same with 4 for on change)
            extra, flags = r.take('<bB')
            i = {'extra': extra, 'flags': flags, 'file': r.wstr()}
            for bit, k in ((1, 'begin'), (2, 'end'), (4, 'change')):
                if flags & bit:
                    unk = r.take('<b')
                    i[k] = {'unknown': unk, 'script': r.wstr(), 'function': r.wstr()}
            d['info'] = i
        if r.p != len(b):
            return None
        return d
    except (struct.error, IndexError, UnicodeDecodeError):
        return None


def _wstr(s):
    e = str(s).encode('latin-1', 'replace')
    return struct.pack('<H', len(e)) + e


def _obj(o, fmt, fid_of):
    o = list(o) if isinstance(o, (list, tuple)) else [o, '', -1]
    key, alias = o[0], int(o[2]) if len(o) > 2 else -1
    unused = int(o[3]) if len(o) > 3 else 0
    if fmt != 1 and len(o) > 3 and int(o[2]) == 0 and int(o[3]) != 0:
        # (a value read before the fix: [key, name, the unused slot (always 0 in the game's), the alias as unsigned];
        # one written as [key, name, alias, unused] has an alias of -1 or more and an unused of 0)
        alias, unused = (unused - 0x10000 if unused >= 0x8000 else unused), int(o[2])
    v = fid_of(key) if key else 0
    return struct.pack('<IhH', v, alias, unused) if fmt == 1 else struct.pack('<HhI', unused & 0xFFFF, alias, v)


def _scripts(scripts, fmt, fid_of):
    out = []
    for s in scripts:
        out.append(_wstr(s['name']) + struct.pack('<BH', int(s.get('status', 0)), len(s['props'])))
        for pr in s['props']:
            t, v = int(pr['type']), pr['value']
            out.append(_wstr(pr['name']) + struct.pack('<BB', t, int(pr.get('status', STATUS_EDITED))))
            if t == 1:
                out.append(_obj(v, fmt, fid_of))
            elif t == 2:
                out.append(_wstr(v))
            elif t == 3:
                out.append(struct.pack('<i', int(v)))
            elif t == 4:
                out.append(struct.pack('<f', float(v)))
            elif t == 5:
                out.append(struct.pack('<B', 1 if v else 0))
            else:
                out.append(struct.pack('<I', len(v)))
                for x in v:
                    out.append(_obj(x, fmt, fid_of) if t == 11 else _wstr(x) if t == 12 else struct.pack('<i', int(x))
                               if t == 13 else struct.pack('<f', float(x)) if t == 14 else struct.pack('<B', 1 if x else 0))
    return b''.join(out)


def encode(d, fid_of):
    """VMAD bytes from the shape. fid_of(key) -> form ID as written ('' -> 0)."""
    fmt = int(d.get('objfmt', 2))
    out = [struct.pack('<hhH', int(d.get('version', 5)), fmt, len(d['scripts'])), _scripts(d['scripts'], fmt, fid_of)]
    q = d.get('quest')
    if q is not None:
        out.append(struct.pack('<bH', int(q.get('extra', 2)), len(q['fragments'])) + _wstr(q.get('file', '')))
        for f in q['fragments']:
            out.append(struct.pack('<HhiB', int(f['stage']), int(f.get('unknown', 0)), int(f.get('log', 0)),
                                   int(f.get('flag', 1))) + _wstr(f['script']) + _wstr(f['function']))
        out.append(struct.pack('<H', len(q['aliases'])))
        for a in q['aliases']:
            af = int(a.get('objfmt', 2))
            out.append(_obj(a['alias'], fmt, fid_of) + struct.pack('<hhH', int(a.get('version', 5)), af, len(a['scripts'])) +
                       _scripts(a['scripts'], af, fid_of))
    sc = d.get('scene')
    if sc is not None:
        flags = (1 if sc.get('begin') else 0) | (2 if sc.get('end') else 0) | (int(sc.get('flags', 0)) & ~3)
        out.append(struct.pack('<bB', int(sc.get('extra', 2)), flags) + _wstr(sc.get('file', '')))
        for k in ('begin', 'end'):
            f = sc.get(k)
            if f:
                out.append(struct.pack('<b', int(f.get('unknown', 1))) + _wstr(f['script']) + _wstr(f['function']))
        out.append(struct.pack('<H', len(sc['phases'])))
        for ph in sc['phases']:
            out.append(struct.pack('<BBhBb', int(ph['flags']), int(ph['phase']), int(ph.get('unknown', 0)),
                                   int(ph.get('unknown2', 0)), int(ph.get('unknown3', 1))) + _wstr(ph['script']) + _wstr(ph['function']))
    k = d.get('perk')
    if k is not None:
        out.append(struct.pack('<b', int(k.get('extra', 2))) + _wstr(k.get('file', '')) + struct.pack('<H', len(k['fragments'])))
        for f in k['fragments']:
            out.append(struct.pack('<HhB', int(f['index']), int(f.get('unknown', 0)), int(f.get('unknown2', 1))) +
                       _wstr(f['script']) + _wstr(f['function']))
    i = d.get('info')
    if i is not None:
        flags = (1 if i.get('begin') else 0) | (2 if i.get('end') else 0) | (4 if i.get('change') else 0) | \
            (int(i.get('flags', 0)) & ~7)
        out.append(struct.pack('<bB', int(i.get('extra', 2)), flags) + _wstr(i.get('file', '')))
        for k in ('begin', 'end', 'change'):
            f = i.get(k)
            if f:
                out.append(struct.pack('<b', int(f.get('unknown', 1))) + _wstr(f['script']) + _wstr(f['function']))
    return b''.join(out)


def keys_in(d):
    """The form keys a scripts shape points at."""
    out = []

    def obj(o):
        if isinstance(o, (list, tuple)) and o and o[0]:
            out.append(o[0])

    def scripts(ss):
        for s in ss:
            for pr in s['props']:
                if pr['type'] == 1:
                    obj(pr['value'])
                elif pr['type'] == 11:
                    for o in pr['value']:
                        obj(o)
    scripts((d or {}).get('scripts', []))
    for a in ((d or {}).get('quest') or {}).get('aliases', []):
        obj(a['alias'])
        scripts(a['scripts'])
    return out


def scene_phases_moved(d, moved):
    """A scene's scripts with its phase fragments following its phases: moved {old phase: new phase}; a fragment of
    a phase that isn't in moved (taken out) goes. Returns a new shape; d is left as it was."""
    import copy
    d = copy.deepcopy(d)
    sc = d.get('scene')
    if sc:
        keep = []
        for ph in sc.get('phases', []):
            if ph['phase'] in moved:
                ph['phase'] = moved[ph['phase']]
                keep.append(ph)
        sc['phases'] = keep
    return d

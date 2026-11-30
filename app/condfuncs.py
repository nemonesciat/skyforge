"""The condition functions, as the game itself has them: read from SkyrimSE.exe's script command table (its layout
after SKSE's ObScript.h: 0x50-byte entries, opcode = 0x1000 + the condition's function index, parameters
{type string, type, optional}), so the names and parameter kinds always match the installed game. Read only; the
result is cached in cache/ by the exe's size and time. When the exe can't be read, conditions still copy safely
(fidmap falls back to its rule of thumb) and show their function by number."""
import json
import os
import struct

import home

ENTRY, OPBASE, COUNT = 0x50, 0x1000, 0x400

# parameter kinds that hold a form (ObScriptParam types: reference, actor, spell, cell, magic item, sound, topic,
# quest, race, class, faction, object, map marker, actor base, container, worldspace, package, magic effect, weather,
# owner, effect shader, form list, perk, note, image space modifier, voice, encounter zone, message, object ID,
# equip type, music, keyword, ref type, location, form, shout, word of power, scene, association type, knowable form,
# global (0x13), furniture (0x14), idle form (0x33), object ID (0x38: GetIsUsedItem),
# region); checked against every condition in the game's plugins (tests: test_conditions_lay_back)
FORM = {0x04, 0x06, 0x07, 0x09, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x15, 0x18, 0x19, 0x1A, 0x1B, 0x1D, 0x1F,
        0x13, 0x14, 0x21, 0x23, 0x24, 0x25, 0x27, 0x28, 0x2A, 0x31, 0x32, 0x34, 0x35, 0x37, 0x39, 0x3B, 0x3C, 0x3D,
        0x3E, 0x40, 0x33, 0x38,
        0x41, 0x43, 0x45, 0x51, 0x52}
STRING, ACTOR_VALUE, AXIS, SEX = 0x00, 0x05, 0x08, 0x12

_funcs = None


def _exe():
    import gamedata
    d = gamedata.find_data_dir()
    return os.path.join(os.path.dirname(d), 'SkyrimSE.exe') if d else None


def _read(path):
    b = open(path, 'rb').read()
    pe = struct.unpack_from('<I', b, 0x3C)[0]
    nsec = struct.unpack_from('<H', b, pe + 6)[0]
    base = struct.unpack_from('<Q', b, pe + 24 + 24)[0]
    sect = pe + 24 + struct.unpack_from('<H', b, pe + 20)[0]
    secs = [struct.unpack_from('<8xIIII', b, sect + 40 * i) for i in range(nsec)]      # vsize, va, rsize, raw

    def off_of(addr):
        rva = addr - base
        for vs, va, rs, raw in secs:
            if va <= rva < va + max(vs, rs):
                return raw + rva - va
        return None

    def cstr(addr):
        o = off_of(addr) if addr else None
        return b[o:b.index(b'\0', o)].decode('latin-1') if o is not None else ''

    name = b.index(b'GetWantBlocking\0')
    va = next(base + va + name - raw for vs, va, rs, raw in secs if raw <= name < raw + rs)
    ptr = struct.pack('<Q', va)
    at = b.find(ptr)
    while at != -1 and struct.unpack_from('<I', b, at + 0x10)[0] != OPBASE:
        at = b.find(ptr, at + 1)
    if at == -1:
        raise ValueError('no command table')
    out = {}
    for i in range(COUNT):
        e = at + ENTRY * i
        lp, sp, op = struct.unpack_from('<QQI', b, e)
        if op != OPBASE + i:
            break
        n, pp = struct.unpack_from('<H', b, e + 0x22)[0], struct.unpack_from('<Q', b, e + 0x28)[0]
        if not struct.unpack_from('<Q', b, e + 0x40)[0]:
            continue                        # (no condition handler: a script-only command)
        params, names = [], []
        if n and pp:
            po = off_of(pp)
            for k in range(n):
                ts, t = struct.unpack_from('<QI', b, po + 16 * k)
                params.append(t)
                names.append(cstr(ts))            # (the game's own name for it: 'Actor Value', 'Quest'…)
        out[i] = {'name': cstr(lp), 'params': params, 'pnames': names,
                  'help': cstr(struct.unpack_from('<Q', b, e + 0x18)[0])}
    return out


def functions():
    """{index: {'name', 'params': [type, ...]}} for every function usable in a condition; {} if it can't be read."""
    global _funcs
    if _funcs is not None:
        return _funcs
    _funcs = {}
    path = _exe()
    if not path or not os.path.isfile(path):
        _funcs = shipped()
        return _funcs
    st = os.stat(path)
    cache = os.path.join(home.HOME, 'cache', 'condfuncs2-%d-%d.json' % (st.st_size, int(st.st_mtime)))
    try:
        _funcs = {int(k): v for k, v in json.load(open(cache, encoding='utf-8')).items()}
        return _funcs
    except (OSError, ValueError):
        pass
    try:
        _funcs = _read(path)
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        home.write_json(cache, _funcs, 0)
    except (OSError, ValueError, struct.error, IndexError):
        _funcs = shipped()                  # (an exe that can't be read: Game Pass's is encrypted)
    return _funcs


def shipped():
    """The table as read from SkyrimSE.exe 1.7.104, shipped in app/data (names and parameter kinds, no help text):
    used when this PC's exe can't be read. The functions' numbers are the same in every game version."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'condfuncs.json'),
                  encoding='utf-8') as f:
            got = json.load(f)['functions']
        return {int(k): dict(v, help='') for k, v in got.items()}
    except (OSError, ValueError, KeyError):
        return {}


def params(fn):
    """The parameter types of function fn, or None when it isn't known."""
    f = functions().get(fn)
    return f['params'] if f else None

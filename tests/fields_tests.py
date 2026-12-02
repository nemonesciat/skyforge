"""The fields added on 2 Dec 2026 (Model on the object kinds, item sounds, templates, equip types, flora and soul gem
keywords): every record of those kinds in the game's own plugins laid back through its shown fields gives the same
bytes, so showing them changes nothing. Reads the game's files. Imported by tests/run.py."""
import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))

KINDS = ('STAT', 'MSTT', 'MISC', 'WEAP', 'AMMO', 'BOOK', 'KEYM', 'ALCH', 'INGR', 'SLGM', 'SCRL', 'ACTI', 'CONT', 'DOOR',
         'FURN', 'FLOR', 'TREE', 'LIGH', 'APPA', 'ARMO', 'ARMA', 'TACT', 'ARTO', 'GRAS')


def _key(v):
    # (a form shown as [key, name] goes back as its key, as the page sends it)
    if isinstance(v, list) and len(v) == 2 and all(isinstance(a, str) for a in v):
        return v[0]
    return v


def _back(x):
    if x['kind'] == 'fids':
        return [k for k, _n in x['value']]
    if isinstance(x['value'], list) and x['value'] and isinstance(x['value'][0], dict):
        return [{c: _key(v) for c, v in row.items()} for row in x['value']]
    return x['value']


def test_new_fields_lay_back():
    import gamedata
    import schema
    import tes4
    from run import game
    data = game().data_dir
    seen = {}
    for name in gamedata.official_plugins(data):
        p = tes4.PluginFile(os.path.join(data, name))
        try:
            for rec, _grp in p.walk():
                if rec.tag not in KINDS or rec.flags & tes4.DELETED:
                    continue
                fields = list(tes4.iter_subrecords(p.data(rec)))
                text = lambda t, b: ('L%d' % struct.unpack('<I', b)[0]) if p.localized and len(b) == 4 else tes4.zstr(b)
                shown = schema.decode(rec.tag, fields, lambda v: '', lambda v: '%08X' % v, text)
                got = schema.apply(rec.tag, fields, {x['path']: _back(x) for x in shown}, lambda k: int(k, 16) if k else 0,
                                   lambda t: struct.pack('<I', int(t[1:])) if t.startswith('L') else t.encode('cp1252') + b'\0')
                assert got == fields, (name, rec.tag, hex(rec.formid),
                                       [(a, b) for a, b in zip(got, fields) if a != b][:2] or (len(got), len(fields)))
                seen[rec.tag] = seen.get(rec.tag, 0) + 1
        finally:
            p.close()
    assert all(seen.get(t) for t in KINDS), [t for t in KINDS if not seen.get(t)]
    print('    %d records of %d kinds' % (sum(seen.values()), len(seen)))

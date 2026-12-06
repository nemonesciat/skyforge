"""Decals: the game's placed Texture Sets with decal data (blood, scorch marks, Falmer glow, giant paint, thieves'
shadowmarks), drawn in the Render Window and painted with the Decal brush (a tester's idea, 6 Dec 2026: "paint brush
but specially for decals, so we could add like dirt decals or damage decals to building or walls or floor").

Measured over the game and DLC (6 Dec 2026): 3,179 placed decals of 46 Texture Sets, every one a plain REFR (NAME, DATA,
sometimes XSCL); 59 TXST carry decal data (DODT, 36 bytes: min/max width, min/max height, depth, shininess, parallax
scale (7 floats), parallax passes u8, flags u8 (1 parallax, 2 alpha blending, 4 alpha testing, 8 no subtextures), 2
unused, colour RGBA). A decal projects along its reference's own +Y: ground blood is turned 90 degrees about X (Y
pointing down), wall shadowmarks and giant paint stand upright. Without "no subtextures" its texture is a 2 x 2 sheet
the game picks a quarter of."""
import struct

S = None


def bind(server):
    global S
    S = server


def _tex_path(tex):
    tex = tex.replace('/', '\\').lstrip('\\')
    if tex and not tex.lower().startswith('textures\\'):
        tex = 'textures\\' + tex
    return tex


def decal_of(fid):
    """{tex, w, h, depth, sub (the texture is a 2 x 2 sheet), color} for a Texture Set with decal data, else None."""
    try:
        f = S.GD.fields(fid)
    except (KeyError, ValueError):
        return None
    d = f.get('DODT')
    if not d or len(d) < 36:
        return None
    w0, w1, h0, h1, depth = struct.unpack_from('<5f', d)
    flags = d[29]
    tex = _tex_path(f.get('TX00', b'').split(b'\0')[0].decode('latin-1'))
    return {'tex': tex, 'w': round((w0 + w1) / 2, 1), 'h': round((h0 + h1) / 2, 1), 'wmin': w0, 'wmax': w1,
            'hmin': h0, 'hmax': h1, 'depth': round(depth, 1), 'sub': not flags & 8, 'color': list(d[32:35])}


_LIST = {'gd': None, 'rows': None}


def decals():
    """Every Texture Set with decal data in the load order: [{key, edid, tex, w, h, depth, sub, uses}], most placed in
    the game first (counts once Skyforge has read what stands where; until then by editor ID)."""
    gd = S.GD
    if _LIST['gd'] is gd and _LIST['rows'] is not None:
        return {'decals': _LIST['rows']}
    import shelfserve
    ix = shelfserve.index()
    uses = ix['uses'] if ix else {}
    rows = []
    for fid, (_i, rec) in list(gd.forms.items()):
        if rec.tag != 'TXST':
            continue
        d = decal_of(fid)
        if d and d['tex']:
            rows.append(dict(d, key=gd.key(fid), edid=gd.edid(fid) or '', uses=uses.get(fid, 0)))
    rows.sort(key=lambda r: (-r['uses'], r['edid'].lower()))
    if ix:
        _LIST.update(gd=gd, rows=rows)
    return {'decals': rows}

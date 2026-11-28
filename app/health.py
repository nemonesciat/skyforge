"""The health check: what's wrong with the load order as it is, read only, the way the modding community's tools
look (xEdit's cleaning report, LOOT's master checks, the ESLify tools' range checks; MWWS's Health check for the
layout). Findings are 'fix' (Needs fixing: the game crashes or misbehaves), 'look' (Worth a look) or 'info' (Good
to know), each with the plugin and a few record keys to open.

The game's own files (Skyrim, its DLC, Creation Club) are never judged for cleaning: xEdit's rule is never to clean
them, and they're as Bethesda ships them."""
import os
import struct

import fidmap
import gamedata
import tes4

DELETED = 0x20
REF_TYPES = ('REFR', 'ACHR', 'PGRE', 'PMIS', 'PARW', 'PBAR', 'PBEA', 'PCON', 'PFLA', 'PHZD')
FULL_SLOTS, LIGHT_SLOTS = 254, 4096


def _finding(level, title, detail, plugin='', keys=(), count=None):
    return {'level': level, 'title': title, 'detail': detail, 'plugin': plugin, 'keys': list(keys)[:12],
            'count': count if count is not None else len(keys)}


def check(gd, progress=None):
    """[{level, title, detail, plugin, keys, count}] for the loaded load order, worst first."""
    out = []
    names = gd.names
    official = {n.lower() for n in gamedata.official_plugins(gd.data_dir)}
    lights = [n for n, p in zip(names, gd.plugins) if p.light]
    fulls = [n for n, p in zip(names, gd.plugins) if not p.light]
    # slots: what the game can load at all
    if len(fulls) > FULL_SLOTS:
        out.append(_finding('fix', 'Too many full plugins', '%d full plugins; the game loads at most %d. Make the small ones '
                            'light (ESL) or merge them.' % (len(fulls), FULL_SLOTS), count=len(fulls)))
    if len(lights) > LIGHT_SLOTS:
        out.append(_finding('fix', 'Too many light plugins', '%d light plugins; the game loads at most %d.'
                            % (len(lights), LIGHT_SLOTS), count=len(lights)))
    out.append(_finding('info', 'Load order', '%d plugins: %d full (of %d), %d light (of %d).'
                        % (len(names), len(fulls), FULL_SLOTS, len(lights), LIGHT_SLOTS), count=len(names)))
    by_name = {n: i for i, n in enumerate(names)}
    # (a cache of each master's own records by object ID, built only when a plugin overrides it)
    masters_index = {}

    def index_of(j):
        if j not in masters_index:
            d = {}
            for rec, _path in gd.plugins[j].walk():
                d[rec.formid] = rec
            masters_index[j] = d
        return masters_index[j]

    for i, (n, p) in enumerate(zip(names, gd.plugins)):
        if progress:
            progress(i / max(1, len(names)), n)
        h = p.header
        # masters: there, and loaded before
        for m in h.get('masters', []):
            j = by_name.get(m.lower())
            if j is None:
                out.append(_finding('fix', 'Missing master', '%s needs %s, which isn\'t loaded: the game won\'t start with it.'
                                    % (n, m), n))
            elif j > i:
                out.append(_finding('fix', 'Master loads after', '%s needs %s, which loads after it: move %s down.'
                                    % (n, m, n), n))
        # header version: made for the original Skyrim?
        if h.get('version', 0) and h['version'] < 1.7:
            out.append(_finding('look', 'Made for the original Skyrim', '%s has header %.2f (Skyrim LE). Converted ones say '
                                '1.70 or 1.71; open and save it in the Creation Kit, or check the mod page.'
                                % (n, h['version']), n))
        if n in official:
            continue
        own_index = len(h.get('masters', []))
        light_low = 0x001 if h.get('version', 0) >= 1.71 else 0x800
        out_of_range, itm, udr, navm = [], [], [], []
        for rec, _path in p.walk():
            own = (rec.formid >> 24) >= own_index
            if own and p.light and not (light_low <= (rec.formid & 0xFFFFFF) <= 0xFFF):
                out_of_range.append(rec)
            if rec.flags & DELETED:
                if rec.tag in REF_TYPES:
                    udr.append(rec)
                elif rec.tag == 'NAVM':
                    navm.append(rec)
                continue
            if not own:
                # an override: identical to the master that made the form? (xEdit compares with the master's own)
                mi = (rec.formid >> 24)
                mname = h['masters'][mi].lower() if mi < len(h['masters']) else None
                j = by_name.get(mname)
                if j is not None and rec.tag not in ('NAVM', 'LAND', 'CELL', 'WRLD', 'DIAL'):   # (a cell, world or topic
                    # copied unchanged carries its references or responses: needed, as the CK writes it, not an ITM)
                    own_j = len(gd.plugins[j].header.get('masters', []))     # (the master's own numbering)
                    mrec = index_of(j).get((own_j << 24) | (rec.formid & 0xFFFFFF))
                    if mrec is not None and mrec.tag == rec.tag and _same(gd, i, rec, j, mrec):
                        itm.append(rec)
        key = lambda r: '%s:%06X' % (gd.plugins[i].path.replace('\\', '/').rsplit('/', 1)[-1], r.formid & 0xFFFFFF) \
            if (r.formid >> 24) >= own_index else '%s:%06X' % (h['masters'][r.formid >> 24], r.formid & 0xFFFFFF)
        if out_of_range:
            out.append(_finding('fix', 'Light plugin out of range', '%s is light, but %d of its own records have form IDs '
                                'outside %03X–FFF (header %.2f): the game will mix them up. Compact its form IDs, or '
                                'make it a full plugin.' % (n, len(out_of_range), light_low, h.get('version', 0)), n,
                                [key(r) for r in out_of_range], len(out_of_range)))
        if navm:
            out.append(_finding('fix', 'Deleted navmeshes', '%s deletes %d of its masters\' navmeshes: the game can crash '
                                'when those cells load. Only the plugin\'s author can fix these properly.' % (n, len(navm)),
                                n, [key(r) for r in navm], len(navm)))
        if udr:
            out.append(_finding('look', 'Deleted references', '%s deletes %d placed things outright; other mods that '
                                'touch them can crash the game. Cleaning makes them disabled and sunk instead.'
                                % (n, len(udr)), n, [key(r) for r in udr], len(udr)))
        if itm:
            out.append(_finding('look', 'Identical to master', '%s carries %d records unchanged from its master '
                                '(ITMs): they undo later mods\' changes for nothing. Cleaning takes them out.'
                                % (n, len(itm)), n, [key(r) for r in itm], len(itm)))
        if p.light and not out_of_range:
            out.append(_finding('info', 'Light plugin', '%s is light (header %.2f): its own form IDs fit.'
                                % (n, h.get('version', 0)), n))
    rank = {'fix': 0, 'look': 1, 'info': 2}
    out.sort(key=lambda f: rank[f['level']])
    return out


def _same(gd, i, ra, j, rb):
    """Two records the same, as xEdit judges it: their flags (but the compressed one), and each field equal once
    form IDs are made global and text read out (a localized master keeps a string ID where a plugin that isn't keeps
    the text, and two files number the same form differently)."""
    if (ra.flags & ~tes4.COMPRESSED) != (rb.flags & ~tes4.COMPRESSED):
        return False
    pa, pb = gd.plugins[i], gd.plugins[j]
    da, db = pa.data(ra), pb.data(rb)
    if da == db:
        return True

    def norm(k, rec, data):
        to = lambda v: gd.to_global(k, v) if v else 0
        text = lambda b, tag='FULL': gd.text(k, rec.tag, tag, b).encode('utf-8') + b'\0'
        return [(t, fidmap.field(rec.tag, t, b, to, text)) for t, b in tes4.iter_subrecords(data)]
    try:
        return norm(i, ra, da) == norm(j, rb, db)
    except (fidmap.Unknown, KeyError, ValueError, struct.error):
        return False             # (a record Skyforge can't read field by field: only bytes tell, and they differ)

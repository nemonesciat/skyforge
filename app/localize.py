"""Localized plugins written: strings files, Localize / Delocalize, saving into a localized file, translation tables.

A localized plugin (header flag 0x80) keeps a 32-bit string ID where others keep text; the text is in
Strings\\<plugin>_<language>.STRINGS / .DLSTRINGS / .ILSTRINGS (strings.py reads them).

The game's own files, measured 28 Nov 2026 (Skyrim, Update, Dawnguard, Dragonborn; all 12 files):
- count, data size, then the directory (ID, offset) sorted by ID; the data part follows directly, its size exact;
- the data laid out in directory order, each distinct text stored ONCE (a later ID with the same text points at the
  earlier offset: Skyrim_english.STRINGS has 30,301 IDs and 21,700 texts) and no gaps;
- STRINGS entries are text + NUL; DLSTRINGS / ILSTRINGS a 32-bit length (counting the NUL), text, NUL;
- text is UTF-8 (every non-ASCII text in the English files is valid UTF-8, e.g. "Daedric\\u00a0Plate");
- IDs start at 1, 0 = no text; numbered per file (an ID may be in two of them: Dragonborn's 0x94 is a cell's
  name in STRINGS and a perk's description in DLSTRINGS). New IDs here follow the highest in any of the three.
build() writes exactly that: the game's own files parse and build back byte for byte (tests).

Which fields hold IDs (FIELDS / kind_of) was measured over the game's five masters: a (record, field) counts when
every one of its values is 0 or an ID in that plugin's tables and the values look like IDs (spread out, not all
small); the table each lives in is the one its IDs are found in. FULL everywhere, DESC everywhere (LSCR's in
STRINGS, the rest DLSTRINGS), GMST DATA of 's' settings, and the few named fields below. A perk entry point's EPFD
holding text (EPFT 7) is left as it is (4 in the game, not localized here)."""
import csv
import io
import os
import re
import shutil
import struct
import time
import xml.etree.ElementTree as ET

import fidmap
import strings
import tes4

LOCALIZED = tes4.LOCALIZED
TABLES = strings.TABLES
LANGUAGES = ('english', 'french', 'german', 'italian', 'spanish', 'polish', 'russian', 'japanese', 'chinese')
LANGUAGE_NAMES = {'english': 'English', 'french': 'Français', 'german': 'Deutsch', 'italian': 'Italiano',
                  'spanish': 'Español', 'polish': 'Polski', 'russian': 'Русский', 'japanese': '日本語', 'chinese': '中文'}
EXT = {'strings': 'STRINGS', 'dlstrings': 'DLSTRINGS', 'ilstrings': 'ILSTRINGS'}
LIST_OF = {'strings': 0, 'dlstrings': 1, 'ilstrings': 2}         # (xTranslator's List="n")
KIND_OF_LIST = {v: k for k, v in LIST_OF.items()}

# (record, field) -> table, besides FULL (STRINGS) and DESC (DLSTRINGS) in every record
FIELDS = {
    ('ACTI', 'RNAM'): 'strings', ('FLOR', 'RNAM'): 'strings', ('AMMO', 'ONAM'): 'strings',
    ('BPTD', 'BPTN'): 'strings', ('FACT', 'MNAM'): 'strings', ('FACT', 'FNAM'): 'strings',
    ('INFO', 'RNAM'): 'strings', ('INFO', 'NAM1'): 'ilstrings', ('LSCR', 'DESC'): 'strings',
    ('MESG', 'ITXT'): 'strings', ('MGEF', 'DNAM'): 'strings', ('NPC_', 'SHRT'): 'strings',
    ('PERK', 'EPF2'): 'strings', ('QUST', 'NNAM'): 'strings', ('QUST', 'CNAM'): 'dlstrings',
    ('BOOK', 'CNAM'): 'dlstrings', ('REGN', 'RDMP'): 'strings', ('WOOP', 'TNAM'): 'strings',
}


def kind_of(rtype, tag, edid=b''):
    """The strings table a field's text goes in when its plugin is localized, or None (not a text field)."""
    k = FIELDS.get((rtype, tag))
    if k:
        return k
    if tag == 'FULL' and rtype != 'TES4':
        return 'strings'
    if tag == 'DESC' and rtype != 'TES4':
        return 'dlstrings'
    if rtype == 'GMST' and tag == 'DATA' and edid[:1] in (b's', b'S'):
        return 'strings'
    return None


def plugin_encoding(lang):
    """How text is written into a plugin that isn't localized (Delocalize), by the game's language: Skyforge writes
    Western text as cp1252; the others as xEdit's code pages for them."""
    return {'polish': 'cp1250', 'russian': 'cp1251', 'japanese': 'utf-8', 'chinese': 'utf-8'}.get(lang, 'cp1252')


# ---------- strings files ----------

def build(table, kind):
    """A strings file's bytes from {ID: text}, laid out as the game's own (see the top of this file)."""
    ids = sorted(i for i in table if i)
    data, at, dirs = [], {}, []
    size = 0
    for sid in ids:
        b = table[sid].encode('utf-8') + b'\0'
        off = at.get(b)
        if off is None:
            off = at[b] = size
            piece = b if kind == 'strings' else struct.pack('<I', len(b)) + b
            data.append(piece)
            size += len(piece)
        dirs.append(struct.pack('<II', sid, off))
    return struct.pack('<II', len(ids), size) + b''.join(dirs) + b''.join(data)


def file_name(stem, lang, kind):
    return '%s_%s.%s' % (stem, lang, EXT[kind])


def stem_of(plugin):
    return os.path.splitext(os.path.basename(plugin))[0]


def read_tables(read_file, plugin, lang, fallback=True):
    """{kind: {ID: text}} of a plugin's strings files in one language (read_file: loose or archived, raises
    FileNotFoundError). fallback: English where that language has no file. Returns (tables, language read per kind)."""
    stem = stem_of(plugin).lower()
    out, got = {}, {}
    for kind in TABLES:
        out[kind], got[kind] = {}, None
        for lg in dict.fromkeys((lang, 'english') if fallback else (lang,)):
            try:
                out[kind] = strings.parse(read_file('strings\\%s_%s.%s' % (stem, lg, kind)), kind)
                got[kind] = lg
                break
            except FileNotFoundError:
                continue
    return out, got


def loose_languages(folder, plugin):
    """Languages a plugin has loose strings files for beside it (folder\\Strings)."""
    d = os.path.join(folder, 'Strings')
    stem = stem_of(plugin).lower()
    out = set()
    try:
        for n in os.listdir(d):
            m = re.match(r'^(.+)_([a-z]+)\.(strings|dlstrings|ilstrings)$', n.lower())
            if m and m.group(1) == stem:
                out.add(m.group(2))
    except OSError:
        pass
    return sorted(out, key=lambda x: (LANGUAGES.index(x) if x in LANGUAGES else 99, x))


class Pending:
    """Strings files made ready beside where they go (written and read back as .skyforge-tmp), then swapped in
    together with commit(); the old ones copied to backups first. drop() throws the ready ones away."""

    def __init__(self, folder, plugin, backups):
        self.folder, self.stem, self.backups = os.path.join(folder, 'Strings'), stem_of(plugin), backups
        self.ready = []         # [(tmp, final)]

    def add(self, lang, tables):
        os.makedirs(self.folder, exist_ok=True)
        for kind in TABLES:
            final = os.path.join(self.folder, file_name(self.stem, lang, kind))
            data = build(tables.get(kind, {}), kind)
            back = strings.parse(data, kind)
            if back != {k: v for k, v in tables.get(kind, {}).items() if k}:
                raise ValueError('%s didn\'t read back as written.' % os.path.basename(final))
            tmp = final + '.skyforge-tmp'
            with open(tmp, 'wb') as f:
                f.write(data)
            self.ready.append((tmp, final))

    def commit(self):
        os.makedirs(self.backups, exist_ok=True)
        stamp = time.strftime('%Y-%m-%d %H%M%S')
        written, backed = [], []
        for tmp, final in self.ready:
            # (an existing file of the same name, whatever its case on disk, is the one replaced)
            if os.path.exists(final):
                back = os.path.join(self.backups, '%s %s' % (stamp, os.path.basename(final)))
                shutil.copy2(final, back)
                backed.append(back)
            os.replace(tmp, final)
            written.append(final)
        self.ready = []
        return {'written': written, 'backups': backed}

    def drop(self):
        for tmp, _final in self.ready:
            try:
                os.remove(tmp)
            except OSError:
                pass
        self.ready = []


# ---------- a plugin tree's text fields ----------

def _text_fields(tree):
    """(record, fields, [(field index, kind, position)]) for every record holding text fields. position =
    (form ID, record type, field, n-th of that field in the record): where a text sits, kept across a save."""
    for r, _holder, _path in tree.records():
        fields = list(tes4.iter_subrecords(r.data()))
        edid = next((b for t, b in fields if t == 'EDID'), b'') if r.tag == 'GMST' else b''
        seen, hits = {}, []
        for n, (t, b) in enumerate(fields):
            k = kind_of(r.tag, t, edid)
            if k:
                c = seen.get(t, 0)
                seen[t] = c + 1
                hits.append((n, k, (r.formid, r.tag, t, c)))
        if hits:
            yield r, fields, hits


def _set(r, fields):
    data = fidmap.encode(fields)
    if r.flags & tes4.COMPRESSED:
        r.set_packed(data)
    else:
        r.set_data(data)



def zdecode(b):
    """A plugin's own text field's bytes as text (up to its NUL): UTF-8 when it is, else cp1252 as Skyforge writes."""
    cut = b.find(b'\0')
    return strings.decode(bytes(b if cut < 0 else b[:cut]))


def delocalize_tree(tree, tables, encoding='utf-8'):
    """Every ID in a localized plugin's tree replaced by its text (tables: {kind: {ID: text}}); the header's flag
    cleared. Returns ({position: ID}, IDs not found). An ID looked for first in its own table, then the others."""
    keep, missing = {}, []
    for r, fields, hits in _text_fields(tree):
        for n, kind, pos in hits:
            t, b = fields[n]
            if len(b) != 4:
                continue                # (text already: a file mixing both, as a half-made one might)
            sid = struct.unpack('<I', b)[0]
            text = '' if sid == 0 else tables.get(kind, {}).get(sid)
            if text is None:
                text = next((tables[o][sid] for o in TABLES if o != kind and sid in tables.get(o, {})), None)
            if text is None:
                missing.append(sid)
                text = ''
            keep[pos] = sid
            fields[n] = (t, text.encode(encoding, 'replace') + b'\0')
        _set(r, fields)
    tree.header.flags &= ~LOCALIZED
    return keep, missing


def localize_tree(tree, keep=None, start=1):
    """Every text field of a plugin's tree replaced by a string ID; returns {kind: {ID: text}} and sets the header's
    flag. keep {position: ID}: IDs the file had (delocalize_tree's), kept where the text still sits; a text that
    moved, or an ID now wanted in one table for two different texts, gets a new one. New IDs follow the highest kept one.
    No text = ID 0, as the game's files have it."""
    keep = keep or {}
    tables = {k: {} for k in TABLES}
    nxt = max([start - 1] + list(keep.values())) + 1
    for r, fields, hits in _text_fields(tree):
        for n, kind, pos in hits:
            t, b = fields[n]
            text = zdecode(b)
            sid = keep.get(pos)
            if not text and not (sid and sid not in tables[kind]):
                fields[n] = (t, b'\0\0\0\0')    # (an ID the file gave an empty text keeps it: the game has 70)
                continue
            if not sid or tables[kind].get(sid, text) != text:
                sid = nxt
                nxt += 1
            tables[kind][sid] = text
            fields[n] = (t, struct.pack('<I', sid))
        _set(r, fields)
    tree.header.flags |= LOCALIZED
    return tables


def texts_of(tree, tables):
    """[(kind, ID, record type, field, editor ID, form ID)] of a localized plugin's text, in file order (each ID once)."""
    out, seen = [], set()
    for r, fields, hits in _text_fields(tree):
        edid = tes4.zstr(next((b for t, b in fields if t == 'EDID'), b''))
        for n, kind, pos in hits:
            b = fields[n][1]
            if len(b) != 4:
                continue
            sid = struct.unpack('<I', b)[0]
            if sid and sid not in seen and sid in tables.get(kind, {}):
                seen.add(sid)
                out.append((kind, sid, r.tag, fields[n][0], edid, r.formid))
    return out


# ---------- saving into a localized active file (espwrite.Writer) ----------

class Saving:
    """A localized active file through Save: its tree delocalized before the edits go in (IDs remembered by where
    each text sits), localized again after with those IDs kept and new ones added; its strings files rewritten in the
    game's language, and every other language it has loose files for (new IDs there carry the text as written, so
    each language keeps every ID). name: the plugin the strings files are named after (Save As: the new name)."""

    def __init__(self, writer, lang):
        self.w, self.lang = writer, lang
        gd = writer.gd
        read = strings.beside(writer.path, gd.read_file)
        self.old, self.read_lang = read_tables(read, writer.name, lang)
        self.folder = os.path.dirname(writer.path)
        self.others = {}
        for lg in loose_languages(self.folder, writer.name):
            if lg != lang:
                self.others[lg] = read_tables(read, writer.name, lg, fallback=False)[0]
        self.keep, self.missing = delocalize_tree(writer.tree, self.old)
        self.tables = None
        self.pending = None

    def close(self):
        """The tree localized again (before the cell tables are worked out: sizes change)."""
        self.tables = localize_tree(self.w.tree, self.keep)
        if self.missing:
            self.w.warnings.append('%d string ID%s had no text in %s\'s strings files (left empty).'
                                   % (len(self.missing), '' if len(self.missing) == 1 else 's', self.w.name))

    def prepare(self, backups):
        name = getattr(self.w, 'strings_name', None) or self.w.name
        self.pending = Pending(getattr(self.w, 'strings_dir', None) or self.folder, name, backups)
        self.pending.add(self.lang, self.tables)
        for lg, old in self.others.items():
            t = {k: {sid: old.get(k, {}).get(sid, text) for sid, text in v.items()} for k, v in self.tables.items()}
            self.pending.add(lg, t)

    def commit(self):
        got = self.pending.commit()
        got['languages'] = [self.lang] + sorted(self.others)
        return got


# ---------- translation tables ----------

def export_xml(plugin, source_lang, dest_lang, rows):
    """xTranslator's XML exchange file (SSTXMLRessources, version 2): one String a text, List 0/1/2 = STRINGS /
    DLSTRINGS / ILSTRINGS, sID the ID in hex, REC 'TYPE:FIELD', Source and Dest. rows: [(kind, ID, type, field,
    edid, source, dest)]."""
    root = ET.Element('SSTXMLRessources')
    p = ET.SubElement(root, 'Params')
    for k, v in (('Addon', stem_of(plugin)), ('Source', source_lang), ('Dest', dest_lang), ('Version', '2')):
        ET.SubElement(p, k).text = v
    c = ET.SubElement(root, 'Content')
    for kind, sid, rtype, field, edid, src, dest in rows:
        s = ET.SubElement(c, 'String', {'List': str(LIST_OF[kind]), 'sID': '%06X' % sid})
        ET.SubElement(s, 'EDID').text = edid
        ET.SubElement(s, 'REC').text = '%s:%s' % (rtype, field)
        ET.SubElement(s, 'Source').text = src
        ET.SubElement(s, 'Dest').text = dest
    ET.indent(root, '  ')
    # (a reader turns a bare CR LF into LF: the game's book and dialogue text keeps CR LF, so CR goes as &#13;)
    return '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + \
        ET.tostring(root, encoding='unicode').replace('\r', '&#13;') + '\n'


CSV_HEAD = ['table', 'id', 'record', 'editor id', 'source', 'translation']


def export_csv(rows):
    """The same as a spreadsheet: table, id (hex), record (TYPE:FIELD), editor id, source, translation. UTF-8 with
    a byte-order mark so spreadsheet programs read the accents."""
    f = io.StringIO()
    w = csv.writer(f, lineterminator='\r\n')
    w.writerow(CSV_HEAD)
    for kind, sid, rtype, field, edid, src, dest in rows:
        w.writerow([kind, '%06X' % sid, '%s:%s' % (rtype, field), edid, src, dest])
    return '﻿' + f.getvalue()


def _sid(v):
    v = (v or '').strip()
    return int(v, 16) if v else 0


def parse_table(text):
    """A translation file read back: ({(kind, ID): translation}, {'dest': language or None}). XML (xTranslator's) or
    CSV (export_csv's columns; 'table' may be 0/1/2 too). An empty translation is left out (the source stays)."""
    text = text.lstrip('﻿')
    out, meta = {}, {'dest': None}
    if text.lstrip().startswith('<'):
        root = ET.fromstring(text.encode('utf-8') if text.lstrip().startswith('<?xml') else text)
        d = root.find('Params/Dest')
        meta['dest'] = (d.text or '').strip().lower() if d is not None and d.text else None
        for s in root.iter('String'):
            lst = s.get('List', '0').strip()
            kind = KIND_OF_LIST.get(int(lst)) if lst.isdigit() else None
            dest = s.find('Dest')
            if kind and dest is not None and dest.text:
                out[(kind, _sid(s.get('sID')))] = dest.text
        return out, meta
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return out, meta
    head = [h.strip().lower() for h in rows[0]]
    if 'id' not in head or 'translation' not in head:
        raise ValueError('The file isn\'t a translation table: it needs the columns %s.' % ', '.join(CSV_HEAD))
    ti, ii, di = head.index('table') if 'table' in head else None, head.index('id'), head.index('translation')
    for row in rows[1:]:
        if len(row) <= max(ii, di):
            continue
        k = row[ti].strip().lower() if ti is not None else 'strings'
        kind = KIND_OF_LIST.get(int(k)) if k.isdigit() else (k if k in TABLES else None)
        if kind and row[di]:
            out[(kind, _sid(row[ii]))] = row[di]
    return out, meta


def translated(source, table):
    """{kind: {ID: text}}: the source language's tables with the translation laid over. Returns (tables, done,
    left as source, unknown IDs in the file)."""
    out = {k: dict(v) for k, v in source.items()}
    done = unknown = 0
    for (kind, sid), text in table.items():
        if sid in out.get(kind, {}):
            out[kind][sid] = text
            done += 1
        else:
            hit = next((k for k in TABLES if sid in out.get(k, {})), None)
            if hit:
                out[hit][sid] = text
                done += 1
            else:
                unknown += 1
    total = sum(len(v) for v in source.values())
    return out, done, total - done, unknown


# ---------- whole files: File > Localize / Delocalize, Translation > Export / Import ----------

def _write_plugin(tree, path, backups):
    """A plugin tree written over its file: the old one copied to backups first, the new one written beside it, read
    back (every record) and only then swapped in. Returns the backup's path."""
    want = sum(1 for _r in tree.records())
    tmp = path + '.skyforge-tmp'
    with open(tmp, 'wb') as f:
        for chunk in tree.chunks():
            f.write(chunk)
    try:
        p = tes4.PluginFile(tmp)
        try:
            got = 0
            for rec, _path in p.walk():
                p.data(rec)
                got += 1
        finally:
            p.close()
        if got != want:
            raise ValueError('%d records read back instead of %d' % (got, want))
    except Exception:
        os.remove(tmp)
        raise
    os.makedirs(backups, exist_ok=True)
    stem, ext = os.path.splitext(os.path.basename(path))
    backup = os.path.join(backups, '%s %s%s' % (stem, time.strftime('%Y-%m-%d %H%M%S'), ext))
    shutil.copy2(path, backup)
    return tmp, backup


def localize_file(path, lang, backups):
    """A plugin that keeps its text in itself made localized, as xEdit's Localize: every text field gets a string ID
    (from 1, in file order), the header's flag set, and Strings\\<plugin>_<lang>.* written beside it."""
    import plugintree
    tree = plugintree.Plugin.read(path)
    if tree.header.flags & LOCALIZED:
        raise ValueError('%s is localized already.' % os.path.basename(path))
    tables = localize_tree(tree)
    pend = Pending(os.path.dirname(path), path, os.path.join(backups, 'strings'))
    tmp, backup = _write_plugin(tree, path, backups)
    try:
        pend.add(lang, tables)
    except Exception:
        pend.drop()
        os.remove(tmp)
        raise
    os.replace(tmp, path)
    got = pend.commit()
    return dict(got, backup=backup, texts=sum(len(v) for v in tables.values()), language=lang)


def delocalize_file(path, lang, read_file, backups):
    """A localized plugin given its text back (in its language's strings files, English where there are none), as
    xEdit's Delocalize; the header's flag cleared. The strings files are left where they are."""
    read_file = strings.beside(path, read_file)
    import plugintree
    tree = plugintree.Plugin.read(path)
    if not tree.header.flags & LOCALIZED:
        raise ValueError('%s isn\'t localized.' % os.path.basename(path))
    tables, read = read_tables(read_file, path, lang)
    if not any(read.values()):
        raise ValueError('%s has no strings files to take its text from.' % os.path.basename(path))
    keep, missing = delocalize_tree(tree, tables, plugin_encoding(lang))
    tmp, backup = _write_plugin(tree, path, backups)
    os.replace(tmp, path)
    return {'backup': backup, 'texts': sum(1 for v in keep.values() if v), 'missing': len(missing),
            'language': next((v for v in read.values() if v), lang)}


def export_table(path, read_file, source_lang, dest_lang, fmt='xml'):
    """A localized plugin's texts as a translation table: source in one language, the translation column filled from
    the other language's files where they exist (else the source again, as xTranslator does). Returns
    (file text, rows, how many already translated)."""
    read_file = strings.beside(path, read_file)
    import plugintree
    tree = plugintree.Plugin.read(path)
    if not tree.header.flags & LOCALIZED:
        raise ValueError('%s isn\'t localized: localize it first (File › Plugin tools › Localization › Localize…).' % os.path.basename(path))
    src, read = read_tables(read_file, path, source_lang)
    if not any(read.values()):
        raise ValueError('%s has no strings files.' % os.path.basename(path))
    dest = read_tables(read_file, path, dest_lang, fallback=False)[0] if dest_lang != source_lang else {}
    rows, have = [], 0
    for kind, sid, rtype, field, edid, _fid in texts_of(tree, src):
        d = dest.get(kind, {}).get(sid)
        have += d is not None and d != src[kind][sid]
        rows.append((kind, sid, rtype, field, edid, src[kind][sid], src[kind][sid] if d is None else d))
    text = export_csv(rows) if fmt == 'csv' else export_xml(path, source_lang, dest_lang, rows)
    return text, len(rows), have


def import_table(path, read_file, text, lang, source_lang, backups):
    """A translation read back and written as the plugin's strings files in that language: the source language's
    text with the translation laid over (an ID the file leaves out keeps the source text)."""
    read_file = strings.beside(path, read_file)
    if lang not in LANGUAGES:
        raise ValueError('Pick one of the game\'s languages.')
    table, meta = parse_table(text)
    src, read = read_tables(read_file, path, source_lang)
    if not any(read.values()):
        raise ValueError('%s has no strings files: localize it first (File › Plugin tools › Localization › Localize…).' % os.path.basename(path))
    tables, done, left, unknown = translated(src, table)
    pend = Pending(os.path.dirname(path), path, os.path.join(backups, 'strings'))
    try:
        pend.add(lang, tables)
    except Exception:
        pend.drop()
        raise
    got = pend.commit()
    return dict(got, translated=done, untranslated=left, unknown=unknown, language=lang, file_language=meta['dest'])

"""Localized text: what a localized plugin's FULL, DESC, NAM1... numbers stand for.

A plugin with the localized flag (Skyrim.esm, the DLC, Creation Club content, some mods) keeps a 32-bit string ID
where other plugins keep text, and the text sits in three files named after the plugin and the game's language,
loose in Data\\Strings or inside an archive (the game's own are in Skyrim - Interface.bsa):

    <plugin>_<language>.STRINGS     names and short text, NUL-terminated
    <plugin>_<language>.DLSTRINGS   descriptions and book text, each with a 32-bit length first
    <plugin>_<language>.ILSTRINGS   dialogue lines (INFO NAM1), the same layout as DLSTRINGS

Each file: string count, size of the data part, a directory of (ID, offset into the data part) pairs, the data.
Which file a subrecord's ID is looked up in follows the record and field (`table_for`); an ID not found in the
expected file is looked for in the other two, as the game's tools do."""
import os
import re
import struct

TABLES = ('strings', 'dlstrings', 'ilstrings')

# Fields whose ID lives in DLSTRINGS: descriptions, book text and the like. Dialogue's NAM1 in ILSTRINGS.
_DL = {'DESC', 'CNAM'}          # (CNAM is a book's / quest log's text in the records that localize it)
# (MGEF DNAM and LSCR DESC are in STRINGS: measured over the game's masters, see localize.py, which writes them)
_DL_RECORDS = {('BOOK', 'DESC'), ('BOOK', 'CNAM'), ('QUST', 'CNAM'), ('RACE', 'DESC'), ('CLAS', 'DESC'),
               ('AVIF', 'DESC'), ('PERK', 'DESC'), ('SPEL', 'DESC'), ('SHOU', 'DESC'), ('ARMO', 'DESC'),
               ('WEAP', 'DESC'), ('SCRL', 'DESC'), ('ALCH', 'DESC'), ('BOOK', 'DNAM'), ('COLL', 'DESC'),
               ('MESG', 'DESC'), ('NOTE', 'TNAM'), ('AMMO', 'DESC')}
_IL_RECORDS = {('INFO', 'NAM1')}


def table_for(record_type, field):
    if (record_type, field) in _IL_RECORDS:
        return 'ilstrings'
    if (record_type, field) in _DL_RECORDS:
        return 'dlstrings'
    return 'strings'


def decode(b):
    try:
        return b.decode('utf-8')
    except UnicodeDecodeError:
        return b.decode('cp1252', 'replace')


def parse(data, kind):
    """{ID: text} from one strings file's bytes."""
    if len(data) < 8:
        return {}
    count, size = struct.unpack_from('<II', data, 0)
    base = 8 + 8 * count
    out = {}
    for i in range(count):
        sid, off = struct.unpack_from('<II', data, 8 + 8 * i)
        p = base + off
        if kind == 'strings':
            end = data.find(b'\0', p)
            out[sid] = decode(bytes(data[p:end if end >= 0 else len(data)]))
        else:
            n = struct.unpack_from('<I', data, p)[0]
            out[sid] = decode(bytes(data[p + 4:p + 4 + n]).rstrip(b'\0'))
    return out


def language(game_ini_dir=None, default='english'):
    """The game's language as its Strings files name it: sLanguage from Skyrim.ini, SkyrimCustom.ini winning as in
    the game (it is read after); `default` when neither says."""
    if game_ini_dir is None:
        import hostos
        game_ini_dir = hostos.my_games()
    got = None
    for name in ('Skyrim.ini', 'SkyrimCustom.ini'):
        try:
            with open(os.path.join(game_ini_dir, name), encoding='utf-8', errors='replace') as f:
                for line in f:
                    k, _, v = line.partition('=')
                    if k.strip().lower() == 'slanguage' and v.strip():
                        got = v.strip().lower()
        except OSError:
            pass
    return got or default


def steam_language(data_dir):
    """The language picked for the game in Steam (its appmanifest_489830.acf beside the library's common folder),
    or None."""
    if not data_dir:
        return None
    lib = os.path.dirname(os.path.dirname(os.path.dirname(os.path.normpath(data_dir))))   # (…\steamapps)
    try:
        with open(os.path.join(lib, 'appmanifest_489830.acf'), encoding='utf-8', errors='replace') as f:
            m = re.search(r'"language"\s+"([A-Za-z]+)"', f.read())
        return m.group(1).lower() if m else None
    except OSError:
        return None


class Strings:
    """The text of one localized plugin, read lazily from wherever its files are. read_file(rel) returns a game
    file's bytes (loose or archived) or raises FileNotFoundError."""

    def __init__(self, plugin_name, read_file, lang='english'):
        self.stem = os.path.splitext(os.path.basename(plugin_name))[0].lower()
        self.read_file = read_file
        self.lang = lang
        self._tables = {}

    def table(self, kind):
        if kind not in self._tables:
            got = {}
            for lang in dict.fromkeys((self.lang, 'english')):
                try:
                    got = parse(self.read_file('strings\\%s_%s.%s' % (self.stem, lang, kind)), kind)
                    break
                except FileNotFoundError:
                    continue
            self._tables[kind] = got
        return self._tables[kind]

    def get(self, sid, kind='strings', strict=False):
        """The text for an ID, '' for 0 (no text), or None when no file has it. strict: only from that kind's table
        (an ID read in another file's tables must not land on an unrelated line of dialogue)."""
        if sid == 0:
            return ''
        t = self.table(kind).get(sid)
        if t is None and not strict:
            for other in TABLES:
                if other != kind:
                    t = self.table(other).get(sid)
                    if t is not None:
                        break
        return t


def beside(plugin_path, read_file):
    """read_file looking first in the Strings folder beside the plugin itself (a plugin loaded from outside Data, or
    one just written there), then wherever read_file looks."""
    folder = os.path.dirname(plugin_path)

    def read(rel):
        p = os.path.join(folder, rel)
        if os.path.isfile(p):
            with open(p, 'rb') as f:
                return f.read()
        return read_file(rel)
    return read

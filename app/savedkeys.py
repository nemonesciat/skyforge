"""Keys that outlive a Save (11 Dec 2026, Black Marsh).

Things placed, records and places made since the last Save go by stand-in keys ('+000801', '+R000802', '+C000803')
until Save gives them form IDs of the plugin's own. Two things went wrong with that, both costly:
- after Save the numbering started again at 0x800, so a stand-in an agent (or a page) still held could name a
  DIFFERENT new thing made since: wrong without any error;
- a stand-in from before the Save named nothing, so work redone with it was refused at the next Save (132 cells of
  Black Marsh pointed at music regions by their old stand-ins and the Save stopped).

Now the numbering never starts again (NEXT, kept in the home folder, is where the next run of edits begins) and
every Save's stand-ins are remembered with the keys they were saved as (MAP). Skyforge's server translates any
stand-in it is handed that has been saved (handler: requests, mcpserver: agents' calls) and says so in its answer
('keys_moved'), so the caller learns the saved key. A stand-in in use among the unsaved edits is never translated.
"""
import json
import os
import re
import threading

import home

KEEP = 400000                 # (the newest stand-ins remembered: a whole province is ~100,000 a Save)
STANDIN = re.compile(r'^\+[RC]?[0-9A-F]{6}$')
MAP = {}                      # {stand-in: saved key}, oldest first
NEXT = 0x800
_lock = threading.Lock()
_loaded = False


def _path():
    return os.environ.get('SKYFORGE_SAVED_KEYS') or os.path.join(home.HOME, 'saved-keys.json')


def load():
    """Read what earlier runs saved (once)."""
    global NEXT, _loaded
    with _lock:
        if _loaded:
            return
        _loaded = True
        try:
            with open(_path(), encoding='utf-8') as f:
                d = json.load(f)
            MAP.update(d.get('map') or {})
            NEXT = max(NEXT, int(d.get('next') or 0x800))
        except (OSError, ValueError):
            pass


def remember(mapping, next_used):
    """After a Save: its stand-ins and the saved keys they became; next_used = the edits' counter at Save, so the
    next stand-in made is past every one already given out."""
    global NEXT
    load()
    with _lock:
        for k, v in mapping.items():
            if STANDIN.match(k) and v:
                MAP.pop(k, None)
                MAP[k] = v
        while len(MAP) > KEEP:
            MAP.pop(next(iter(MAP)))
        NEXT = max(NEXT, int(next_used or 0))
        if NEXT > 0xF00000:           # (near the stand-ins' 24 bits, after hundreds of big Saves: start again, old ones
            NEXT = 0x800              # forgotten, as before this file)
            MAP.clear()
        try:
            home.write_json(_path(), {'next': NEXT, 'map': MAP}, indent=None)
        except OSError:
            pass                  # (not kept on disk: this run still translates and never reuses a number)
    return NEXT


def start():
    """Where a new run of edits starts numbering its stand-ins."""
    load()
    return NEXT


def translate(value, live=lambda k: False, moved=None):
    """value with every saved stand-in (a whole string, in any dict or list) replaced by its saved key; moved
    collects {stand-in: saved key}. live(key) True: the stand-in is among the unsaved edits, left alone."""
    if moved is None:
        moved = {}
    if not MAP:
        return value, moved

    def walk(v):
        if isinstance(v, str):
            if len(v) <= 8 and STANDIN.match(v) and v in MAP and not live(v):
                moved[v] = MAP[v]
                return MAP[v]
            return v
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return walk(value), moved

"""Object palettes (the Creation Kit's Object Palette window, 4 Dec 2026): named lists of records to place by hand with
some variety, kept in Skyforge's own folder (home.HOME/palettes/<name>.json), not in any plugin, as the CK keeps its
.pal files apart from plugins.

A palette: {'name', 'items': [{'key': record key, 'edid', 'on': in use, 'turn': ± degrees round Z, 'tilt': ± degrees
round X and Y, 'scale': [min, max], 'sink': [min, max] units into what it stands on, 'slope': lean with the ground}],
'saved'}. The page (web/palette.js) does the placing: Ctrl+Alt+click picks one of the ticked items at random and sends it
through /api/place (one Undo a click)."""
import json
import os
import re
import time

import home

DIR = os.path.join(home.HOME, 'palettes')


class PaletteError(ValueError):
    pass


def _safe(name):
    return re.sub(r'[^A-Za-z0-9 _\-]+', '', name or '').strip()[:60]


def _path(name):
    return os.path.join(DIR, _safe(name) + '.json')


def _num(v, lo, hi, d):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return d
    return d if v != v else max(lo, min(hi, v))


def _pair(v, lo, hi, d):
    v = v if isinstance(v, (list, tuple)) and len(v) == 2 else d
    a, b = _num(v[0], lo, hi, d[0]), _num(v[1], lo, hi, d[1])
    return [min(a, b), max(a, b)]


def clean_item(it):
    if not isinstance(it, dict) or not isinstance(it.get('key'), str) or ':' not in it['key']:
        raise PaletteError('A palette entry needs a record.')
    return {'key': it['key'], 'edid': str(it.get('edid') or '')[:200], 'on': it.get('on', True) is not False,
            'turn': _num(it.get('turn', 180), 0, 180, 180), 'tilt': _num(it.get('tilt', 0), 0, 90, 0),
            'scale': _pair(it.get('scale'), 0.01, 10, [1, 1]), 'sink': _pair(it.get('sink'), -1000, 1000, [0, 0]),
            'slope': bool(it.get('slope', False))}


def listing(S=None):
    out = []
    if not os.path.isdir(DIR):
        return out
    for f in sorted(os.listdir(DIR), key=str.lower):
        if not f.endswith('.json'):
            continue
        try:
            with open(os.path.join(DIR, f), encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError):
            continue
        items = []
        for it in d.get('items') or []:
            try:
                it = clean_item(it)
            except PaletteError:
                continue
            if S is not None and getattr(S, 'GD', None) is not None:
                it['missing'] = not _known(S, it['key'])
            items.append(it)
        out.append({'name': d.get('name') or f[:-5], 'items': items, 'saved': d.get('saved', 0)})
    return out


def _known(S, key):
    if key.startswith('%+R') or key.startswith('+R'):
        return ('%' + key.lstrip('%')) in S.ED.records
    try:
        return S.GD.from_key(key) in S.GD.forms
    except Exception:
        return False


def save(body):
    name = _safe(body.get('name'))
    if not name:
        raise PaletteError('Give the palette a name (letters, digits, spaces, - and _).')
    items = [clean_item(it) for it in body.get('items') or []]
    was = _safe(body.get('was') or '')
    if os.path.exists(_path(name)) and was.lower() != name.lower() and not body.get('replace'):
        return {'error': 'exists', 'name': name}
    os.makedirs(DIR, exist_ok=True)
    home.write_json(_path(name), {'name': name, 'items': items, 'saved': time.time()})
    if was and was.lower() != name.lower() and os.path.exists(_path(was)):
        _set_aside(was)
    return {'ok': True, 'name': name}


def _set_aside(name):
    """A dropped or renamed palette goes to backups/palettes, never deleted."""
    to = os.path.join(home.HOME, 'backups', 'palettes')
    os.makedirs(to, exist_ok=True)
    home.replace(_path(name), os.path.join(to, '%s %s.json' % (_safe(name), time.strftime('%Y-%m-%d %H%M%S'))))


def delete(body):
    name = _safe(body.get('name'))
    if not name or not os.path.exists(_path(name)):
        raise PaletteError('There\'s no palette "%s".' % (body.get('name') or ''))
    _set_aside(name)
    return {'ok': True}


def get(S, path, q):
    if path == '/api/palettes':
        return {'palettes': listing(S)}
    return None


def post(S, path, body):
    """Routes outside the plugin's edits (nothing to Undo: the files are Skyforge's own). None: not ours."""
    try:
        if path == '/api/palette/save':
            return save(body)
        if path == '/api/palette/delete':
            return delete(body)
    except PaletteError as e:
        return {'error': str(e)}
    return None

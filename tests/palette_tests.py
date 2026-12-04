"""The Object Palette's files (palettes.py): saved, listed back clean, renamed, refused over another, and a dropped or
renamed palette set aside in backups, never deleted. Works in a temp folder; reads no game files. Imported by
tests/run.py."""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_object_palettes_kept_as_files():
    import home
    import palettes
    tmp = tempfile.mkdtemp()
    old_home, old_dir = home.HOME, palettes.DIR
    home.HOME, palettes.DIR = tmp, os.path.join(tmp, 'palettes')
    try:
        it = {'key': 'Skyrim.esm:0319E3', 'edid': 'BasicTankard01', 'turn': 400, 'tilt': -5, 'scale': [2, 0.5],
              'sink': ['x', 3], 'slope': 1, 'missing': True}
        assert palettes.save({'name': 'Rocks/../..', 'items': [it]})['name'] == 'Rocks'
        got = palettes.listing()
        assert [p['name'] for p in got] == ['Rocks']
        e = got[0]['items'][0]
        # (values kept in range, pairs in order, a bad number its default, nothing the page added kept)
        assert e['turn'] == 180 and e['tilt'] == 0 and e['scale'] == [0.5, 2] and e['sink'] == [0, 3] and e['slope'] is True
        assert e['on'] is True and 'missing' not in e
        assert palettes.save({'name': 'Rocks', 'items': []})['error'] == 'exists'
        assert palettes.save({'name': 'Plants', 'items': []})['ok']
        assert palettes.save({'name': 'Plants', 'was': 'Rocks', 'items': []})['error'] == 'exists'
        assert palettes.save({'name': 'Stones', 'was': 'Rocks', 'items': [it]})['ok']
        assert sorted(p['name'] for p in palettes.listing()) == ['Plants', 'Stones']
        assert palettes.post(None, '/api/palette/delete', {'name': 'Plants'})['ok']
        assert 'error' in palettes.post(None, '/api/palette/delete', {'name': 'Plants'})
        assert 'error' in palettes.post(None, '/api/palette/save', {'name': 'x', 'items': [{'key': 'nothing'}]})
        aside = os.listdir(os.path.join(tmp, 'backups', 'palettes'))
        assert len(aside) == 2 and any(a.startswith('Rocks ') for a in aside) and any(a.startswith('Plants ') for a in aside)
        assert palettes.get(None, '/api/palettes', {})['palettes'][0]['name'] == 'Stones'
        assert palettes.get(None, '/api/other', {}) is None
    finally:
        home.HOME, palettes.DIR = old_home, old_dir
        shutil.rmtree(tmp, ignore_errors=True)

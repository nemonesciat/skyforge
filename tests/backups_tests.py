"""How many backups Skyforge keeps (the owner, 6 Dec 2026: a big mod's backups had taken 8 GB). Imported by tests/run.py."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_backups_keep_the_newest_few():
    """A plugin's automatic earlier copies beyond the newest few are deleted; copies under other names (before
    cleaning, a named copy, another plugin's) stay; Preferences › Backups kept sets how many."""
    import json
    import home
    was = home.BACKUPS, home.SETTINGS
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS, home.SETTINGS = os.path.join(out, 'backups'), os.path.join(out, 'skyforge_settings.json')
    try:
        os.makedirs(home.BACKUPS)
        made = ['Mod 2026-12-%02d 1200%02d.esp' % (d, m) for d in (1, 2, 3, 4) for m in (0, 1, 2, 3)]
        others = ['Mod 2026-12-01 120000 before cleaning.esp', 'Mod towns-v2 2026-12-06 131321.esp',
                  'Other 2026-12-01 120000.esp', 'Mod 2026-12-01 120000.esm']
        for n in made + others:
            open(os.path.join(home.BACKUPS, n), 'wb').close()
        assert home.backups_keep() == home.BACKUPS_KEEP == 10
        assert home.prune_backups('Mod.esp') == len(made) - 10
        left = sorted(os.listdir(home.BACKUPS))
        assert sorted(made)[-10:] == [n for n in left if n in made], 'the newest ten kept'
        assert all(n in left for n in others), 'other copies untouched'
        with open(home.SETTINGS, 'w', encoding='utf-8') as f:
            json.dump({'backups_keep': 3}, f)
        assert home.prune_backups('mod.ESP') == 7          # (Windows names: either case)
        assert [n for n in sorted(os.listdir(home.BACKUPS)) if n in made] == sorted(made)[-3:]
    finally:
        home.BACKUPS, home.SETTINGS = was

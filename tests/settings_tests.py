"""Preferences › Reset all settings (server.settings_reset; app.js resetAllSettings). A temp home only. Imported by
tests/run.py."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def test_reset_all_settings():
    """skyforge_settings.json is moved into backups, byte for byte, never deleted; with none there, nothing happens;
    the page keeps the named groups (work, not settings) and clears the rest of its own storage."""
    import home
    import server
    out = tempfile.mkdtemp(prefix='skyforge-reset-')
    keep = (home.SETTINGS, home.BACKUPS)
    home.SETTINGS = os.path.join(out, 'skyforge_settings.json')
    home.BACKUPS = os.path.join(out, 'backups')
    try:
        body = json.dumps({'mo2': {'folder': 'X', 'profile': 'P'}, 'last': {'plugins': ['A.esp']}}).encode()
        with open(home.SETTINGS, 'wb') as f:
            f.write(body)
        got = server.settings_reset({})
        assert got['moved'] and not os.path.exists(home.SETTINGS), got
        assert open(got['moved'], 'rb').read() == body and os.path.basename(got['moved']).startswith('settings ')
        assert server._settings() == {}, 'the defaults from now on'
        assert server.settings_reset({}) == {'moved': None}
    finally:
        home.SETTINGS, home.BACKUPS = keep
    src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app', 'web', 'app.js'),
               encoding='utf-8').read()
    i = src.index('async function resetAllSettings')
    fn = src[i:src.index('\n}\n', i)]
    assert "startsWith('skyforge-groups:')" in fn and '/api/settings/reset' in fn and 'ask(' in fn

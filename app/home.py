"""Where Skyforge keeps its own things (settings, backups, logs): its folder, or SKYFORGE_HOME."""
import os

HOME = os.environ.get('SKYFORGE_HOME') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = os.path.join(HOME, 'skyforge_settings.json')
BACKUPS = os.path.join(HOME, 'backups')


def write_text(path, text, encoding='utf-8', newline=None):
    """A file written whole or not at all: into a temp file beside it, then swapped in, tried again for a few seconds
    while something (an antivirus, the game, a reader) holds the file (Windows: PermissionError). As MWWS's
    project.write_json."""
    import time
    tmp = '%s.%d.tmp' % (path, os.getpid())
    with open(tmp, 'w', encoding=encoding, newline=newline) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for k in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if k == 19:
                try:
                    os.remove(tmp)
                except OSError:
                    pass
                raise
            time.sleep(0.15)


def write_json(path, data, indent=1):
    import json
    write_text(path, json.dumps(data, indent=indent))

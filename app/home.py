"""Where Skyforge keeps its own things (settings, backups, logs): its folder, or SKYFORGE_HOME."""
import os

HOME = os.environ.get('SKYFORGE_HOME') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS = os.path.join(HOME, 'skyforge_settings.json')
BACKUPS = os.path.join(HOME, 'backups')

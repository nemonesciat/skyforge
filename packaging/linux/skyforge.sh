#!/bin/sh
# Skyforge on Linux: starts the editor and opens its window (a Chromium-family browser's app window, else your
# browser). Keep it running while you work; Ctrl+C (or File > Quit in the page) stops it.
#
#   ./skyforge.sh                     start Skyforge
#   ./skyforge.sh --install-desktop   add Skyforge to your applications menu (~/.local/share/applications)
#   ./skyforge.sh --no-browser        start the server only (open the address it prints yourself)
#   ./skyforge.sh --no-log            don't write skyforge.log (it's written beside the settings otherwise)
#
# Environment: SKYFORGE_PYTHON (which Python), SKYFORGE_HOME (settings, backups, logs), SKYFORGE_DATA (the game's
# Data folder, when it isn't found by itself).
HERE="$(cd "$(dirname "$0")" && pwd)"

if [ "$1" = "--install-desktop" ]; then
  apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  mkdir -p "$apps"
  cat > "$apps/skyforge.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Skyforge
Comment=Skyrim Special Edition editor
Exec="$HERE/skyforge.sh"
Icon=$HERE/skyforge.svg
Terminal=false
Categories=Game;Development;
EOF
  echo "Added: $apps/skyforge.desktop"
  exit 0
fi

PY="${SKYFORGE_PYTHON:-}"
if [ -z "$PY" ]; then
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
      PY="$c"
      break
    fi
  done
fi
if [ -z "$PY" ]; then
  echo "Skyforge needs Python 3.8 or newer (the python3 package of your distribution)." >&2
  exit 1
fi

# Skyforge keeps its settings, backups and logs in its own folder; when that can't be written (installed for
# everyone, or a read-only mount), in ~/.local/share/skyforge.
if [ -z "$SKYFORGE_HOME" ] && [ ! -w "$HERE" ]; then
  SKYFORGE_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/skyforge"
  mkdir -p "$SKYFORGE_HOME"
  export SKYFORGE_HOME
fi

# skyforge.log beside its settings, as the Windows launcher keeps it (the last run's as skyforge.previous.log); the
# output still shows in the terminal when there is one (a tester, 7 Dec 2026: "win version creates log, not in linux").
LOGDIR="${SKYFORGE_HOME:-$HERE}"
LOG="$LOGDIR/skyforge.log"
if [ "$1" != "--no-log" ] && touch "$LOG" 2>/dev/null; then
  [ -s "$LOG" ] && cp -f "$LOG" "$LOGDIR/skyforge.previous.log" 2>/dev/null
  echo "Skyforge started $(date)" > "$LOG"
  export PYTHONUNBUFFERED=1
  if [ -t 1 ]; then
    "$PY" "$HERE/app/server.py" "$@" 2>&1 | tee -a "$LOG"
    exit 0
  fi
  exec "$PY" "$HERE/app/server.py" "$@" >> "$LOG" 2>&1
fi
[ "$1" = "--no-log" ] && shift
exec "$PY" "$HERE/app/server.py" "$@"

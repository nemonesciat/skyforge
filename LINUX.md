# Skyforge on Linux

Skyforge runs on Linux with Skyrim Special Edition installed through Steam and played with Proton. It is the same
program as on Windows: a small Python server and a page in a browser window. Nothing has to be compiled.

**Status: not yet tried on a real Linux machine.** The Linux code is tested on Windows against made-up folder trees
(`tests/test_linux.py`). The list at the end says what still has to be checked on Linux itself.

## What you need

- Python 3.8 or newer. Most distributions already have it (`python3 --version`). Only the standard library is used.
- Optional, but worth it for worlds made from a height picture: numpy (`pip install numpy`, or your distribution's
  `python3-numpy`). With it a big world is made and painted in seconds; without it, tens of minutes and one texture.
- Skyrim Special Edition from Steam, set to run with Proton, and **started once**. The first start makes the Proton
  prefix where the game keeps `Skyrim.ini`, your saves and `plugins.txt`.
- A Chromium-family browser (Chromium, Google Chrome, Microsoft Edge, Brave or Vivaldi) if you want Skyforge in a
  window of its own. Without one, Skyforge opens in your default browser (`xdg-open`).
- Optional:
  - `espeak-ng`, for spoken stand-in voices on dialogue lines.
  - The Creation Kit's tools installed into the game's folder, plus Proton or Wine to run them: the Papyrus compiler
    and LipGenerator (see "Windows programs" below).

## Install

1. Download `Skyforge <version> linux.tar.gz` and unpack it wherever you like:

   ```sh
   tar xf "Skyforge 0.11.0 linux.tar.gz"
   cd "Skyforge 0.11.0"
   ./skyforge.sh
   ```

2. Optional: add Skyforge to your applications menu with `./skyforge.sh --install-desktop`.

Skyforge keeps its settings, backups, recovery copy and caches in its own folder. If that folder can't be written to
(for example, it was installed for every user), it uses `~/.local/share/skyforge` instead. You can also set
`SKYFORGE_HOME` to choose a folder yourself.

From a copy of the source code, run `python3 app/server.py` instead.

## Where Skyforge looks for things

| What | Where on Linux |
|---|---|
| Steam | `~/.steam/steam`, `~/.steam/root`, `~/.local/share/Steam`, Flatpak's `~/.var/app/com.valvesoftware.Steam/.local/share/Steam`, Snap's `~/snap/steam/common/.local/share/Steam` |
| Other Steam libraries | the ones listed in `steamapps/libraryfolders.vdf` |
| The game | `<library>/steamapps/common/Skyrim Special Edition` (you can also choose the folder in the page, or set `SKYFORGE_DATA`) |
| Proton prefix | `<library>/steamapps/compatdata/489830/pfx` (beside the game first, then in every library) |
| Skyrim.ini, SkyrimPrefs.ini, Saves | `pfx/drive_c/users/steamuser/Documents/My Games/Skyrim Special Edition` (older prefixes: `My Documents`) |
| plugins.txt | `pfx/drive_c/users/steamuser/AppData/Local/Skyrim Special Edition` (older prefixes: `Local Settings/Application Data`) |
| skyforge.log (and the last run's skyforge.previous.log) | beside the settings: Skyforge's own folder, or `SKYFORGE_HOME` (`~/.local/share/skyforge` when the folder can't be written); `./skyforge.sh --no-log` leaves it out |

Linux file names are case-sensitive, but the game ignores case. When Skyforge opens a loose file by the name a record
gives it (such as `meshes\clutter\bucket01.nif`), it finds the file however its letters are cased on disk (for
example `Meshes/Clutter/Bucket01.NIF`). When it writes into a folder that already exists in another case, such as
`sound/voice` or `seq`, it uses the folder that's there.

## What works differently

- **Play here, Open in game.** Skyforge sets up the test plugin, `Skyrim.ini` and `plugins.txt` inside the Proton
  prefix as it does on Windows. It then starts the game with `steam -applaunch 489830` (or Flatpak's Steam, or the
  `steam://` link through `xdg-open`). If SKSE is installed and matches the game's version, its loader is run through
  the game's Proton instead. To check whether the game is running, Skyforge looks for `SkyrimSE.exe` in `/proc`.
  When the game closes, everything is put back, just as on Windows.
- **Mod Organizer 2** isn't looked for on Linux (it runs inside a Wine prefix of its own). Give File > Data > Data
  folders its folder (the one with `ModOrganizer.ini`, or its `mods` folder): Skyforge says it's MO2's and offers
  **Load that profile**, which reads every mod that's on in MO2's order, its Windows paths (`Z:\...`, `C:\...`)
  turned into the prefix's own. It's remembered under **Load from** after that. Play here through MO2 isn't
  available on Linux: start the game from MO2 to play with its mods.
- **Windows programs.** The Creation Kit's Papyrus compiler (compiling scripts and quest/dialogue fragments) and
  LipGenerator (lip files for voiced lines) are Windows programs. Skyforge runs them through the Proton the game
  uses (named in `compatdata/489830/config_info`, otherwise the newest Proton installed). Without Proton it uses Wine
  (`wine64` or `wine`, in the game's prefix). File paths are passed to them as `Z:\…` paths. With neither:
  - Compiling is refused with a message.
  - Voices are saved without lip files, and the Dialogue card says so.
- **Spoken stand-ins** for dialogue lines use eSpeak NG (`espeak-ng`, or `espeak`) in place of Windows' voice.
  Without it, "Speak it" is greyed out, but recordings (.wav) still work.
- **The window** is a Chromium-family browser's `--app` window, 1440 × 900, like Edge's on Windows. Without one,
  Skyforge opens in your default browser.
- **No tray icon, installer or uninstaller.** `skyforge.sh` runs the server directly. Stop it with Ctrl+C in the
  terminal it runs in. Unsaved edits are kept in the recovery copy, as they are when Windows closes Skyforge.

## Building the package

On Windows or Linux, from the source folder:

```sh
python3 packaging/build_linux.py      # Linux
py -3 packaging\build_linux.py        # Windows
```

This makes `packaging/out-linux/Skyforge <version> linux.tar.gz`. Nothing is compiled or downloaded, and the scripts
inside stay executable even when the package is built on Windows. The Windows Setup.exe and portable zip are still
made by `packaging/build.py`, on Windows only.

## Not yet checked on Linux

These parts have only been tested against made-up folders on Windows:

- That the server starts and draws the game's cells under a real Linux Python, reading a real Proton install.
- Play here end to end: Steam starting the game through `-applaunch`, the start-up settings being taken from the
  prefix's `Skyrim.ini`, the process check in `/proc`, and putting things back when the game closes.
- SKSE's loader started through `proton run` from outside Steam.
- PapyrusCompiler.exe under Proton or Wine. It is a .NET Framework program, so it depends on the prefix's Wine Mono.
- LipGenerator under Proton or Wine.
- eSpeak NG voices, as heard in the game.
- The app window with each browser, and the `.desktop` entry.
- Steam installed as a Flatpak or a Snap.

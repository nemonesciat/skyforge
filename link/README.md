# SkyforgeLink

The live link's SKSE plugin: the game Skyforge's Play starts connects back to Skyforge through it. Plan and steps:
`docs/live-link.md`; Skyforge's side: `app/liveserve.py`, `app/web/live.js`.

- **Off unless asked:** Skyforge ships the DLL in `app/data/link`. Play puts it into the game's Data, with a one-time
  key in `SkyforgeLink.json`, only when Preferences › Live link is on, and takes both away when the game closes.
  Without that json the DLL does nothing.
- **Talks to Skyforge only:** over 127.0.0.1 (WinHTTP).
  - It long-polls `GET /api/live/next`, runs each command on the game's thread, and answers on `POST /api/live/report`.
  - A fault inside a command is caught and reported, so it doesn't crash the game to the desktop.
- **Build:** run `link\build.ps1` in PowerShell. It needs:
  - Visual Studio 2022 with C++;
  - vcpkg and CommonLibSSE-NG v20.0.0 (alandtse's), both in `E:\SkyforgeLink` by default.
- **Licence:** GPL-3.0-or-later (`LICENSE`), because it statically links CommonLibSSE-NG, which is GPL-3.0-or-later.
  Skyforge itself stays CC BY-NC 4.0. The two are separate programs that only talk over the local connection.

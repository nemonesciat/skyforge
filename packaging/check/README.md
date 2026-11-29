# Before every build ships

`smoke.py` stresses a build the way users meet it, in headless Edge on a home folder of its own:

    py -3 packaging\check\smoke.py packaging\check <unzipped portable Skyforge folder> <empty scratch folder> 5

Each round starts Skyforge (the build's own Python), opens the page (whole: icons, menus), waits for the game,
opens every menu, an interior, an exterior, a record and a character sheet, places a thing, then quits the way
the tray does (X-Skyforge-Quit). It checks: Quit in a few seconds, the running file gone, the recovery copy
offered back at the next start, a second Skyforge on the same folder leaving the first's running file alone, and
no tracebacks or page errors in the log. "ALL GOOD" or a list of problems (exit 1).

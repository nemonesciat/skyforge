"""Tests run on the owner's PC while MO2, Steam or Skyrim may be open (1 Dec 2026: four tests failed only because MO2
and Skyrim were running then). @quiet_pc fakes what's running as a known state: no MO2, no Skyrim, Steam running;
a test about those checks themselves fakes them its own way."""
import functools
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def quiet_pc(fn):
    @functools.wraps(fn)
    def run(*a, **kw):
        import hostos
        import mo2
        import playtest
        keep = (hostos.running, mo2.mo2_running, playtest.game_running)
        hostos.running = lambda exe: exe.lower() == 'steam.exe'
        mo2.mo2_running = lambda: False
        playtest.game_running = lambda: False
        try:
            return fn(*a, **kw)
        finally:
            hostos.running, mo2.mo2_running, playtest.game_running = keep
    return run

"""The 3D view's basics are where people look (the owner, 8 Dec 2026: no grid setting, no field of view slider)."""
import os
import re

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app', 'web')


def _read(name):
    with open(os.path.join(WEB, name), encoding='utf-8') as f:
        return f.read()


def _plan_labels():
    m = _read('menus.js')
    plan = m[m.index('const MENU_PLAN'):]
    plan = plan[:plan.index('\n];')]
    out = set()
    for a, b in re.findall(r"'((?:[^'\\]|\\.)*)'|\"([^\"]*)\"", plan):
        s = (a or b).replace("\\'", "'")
        if s and s not in ('g', 'items'):
            out.add(s)
    return out, plan


def test_view_menu_starts_with_the_grid_and_view_settings():
    _labels, plan = _plan_labels()
    view = plan[plan.index("['View', ["):]
    assert view.startswith("['View', ['View settings…', 'Grid', 'Axes', 'Measure', 'Terrain view', null,"), view[:120]
    vs = _read('viewset.js')
    for want in ('Show the grid', 'Spacing', 'Size', 'Colour', 'Strength', 'Show through walls', 'Field of view',
                 'Move speed', 'Look speed', 'Wheel speed', 'Put the grid here'):
        assert want in vs, want
    assert '<script src="/web/viewset.js"></script>' in _read('index.html')


def test_every_planned_menu_entry_has_a_tip():
    labels, _plan = _plan_labels()
    tips = _read('menutips.js')
    have = set()
    for a, b in re.findall(r"^\s*'((?:[^'\\]|\\.)*)'\s*:|^\s*\"([^\"]*)\"\s*:", tips, re.M):
        have.add((a or b).replace("\\'", "'"))
    bar = {'File', 'Edit', 'View', 'World', 'NavMesh', 'Character', 'Gameplay', 'Tools', 'Help'}   # (whatsthis WT_MENUS)
    missing = sorted(l for l in labels if l not in have and l not in bar)
    assert not missing, missing

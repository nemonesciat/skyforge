"""Tests for gameplay.py (Tools › Gameplay: skills and perks, magic, arms and armour); run.py picks them up."""


def _game():
    import sys
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):           # (run on its own, not through run.py)
        import run as main
    return main.game()


def test_gameplay_skills_learned_from_the_data():
    """The skills are the actor values with a perk tree, as the data has them: the game's 18, in its menu order."""
    import edits
    import gameplay
    import schema
    import server
    server.GD, server.ED = _game(), edits.Edits()
    got = gameplay.skills({})['skills']
    assert [s['name'].lower() for s in got] == [s.lower() for s in schema.SKILL_ORDER], [s['name'] for s in got]
    one = got[0]
    assert one['edid'] == 'AVOneHanded' and one['perks'] >= 8 and one['abbr'], one
    assert gameplay.skills({'keys': one['key']})['skills'] == [one]


def test_gameplay_magic_by_the_games_types():
    """Spells, powers, abilities… by SPIT type, shouts with their words, enchantments and scrolls; school and level
    from the first effect with a school."""
    import edits
    import gameplay
    import server
    server.GD, server.ED = _game(), edits.Edits()
    rows = gameplay.magic({})['rows']
    by = {r['edid']: r for r in rows}
    f = by['Flames']
    assert (f['type'], f['kind'], f['school'], f['cost'], f['cast']) == ('SPEL', 'spell', 'Destruction', 14, 'Concentration'), f
    assert by['Fireball']['level'] == 50 and by['Fireball']['school'] == 'Destruction', by['Fireball']
    fus = by['UnrelentingForceShout']
    assert fus['kind'] == 'shout' and [w['word'][1] for w in fus['words']][:2] == ['Fus', 'Ro'], fus
    assert [w['recovery'] for w in fus['words']] == [15, 20, 45]
    kinds = {r['kind'] for r in rows}
    assert {'spell', 'power', 'lesser', 'ability', 'shout', 'enchantment', 'staff', 'scroll', 'disease'} <= kinds, kinds
    assert any(r['kind'] == 'voice' for r in rows)          # (the spells a shout's words cast)


def test_gameplay_arms_and_the_edited_rows():
    """Weapons by animation type, armour by type and slots, ammunition; an edit shows in the edited=1 answer (the
    page's refresh), a copy appears as new, and Undo takes them back."""
    import edits
    import gameplay
    import server
    server.GD, server.ED = _game(), edits.Edits()
    rows = gameplay.arms({})['rows']
    by = {r['edid']: r for r in rows}
    s = by['IronSword']
    assert (s['kind'], s['sub'], s['damage'], s['weight'], s['value'], s['hide']) == ('one', 'Sword', 7, 9.0, 25, False), s
    a = by['ArmorIronCuirass']
    assert (a['kind'], a['sub'], a['rating'], a['armour']) == ('heavy', 'Body', 25.0, 'Heavy'), a
    assert by['ArmorIronShield']['kind'] == 'shield' and by['JewelryRingGold']['kind'] == 'jewel'
    assert by['DaedricWarhammer']['sub'] == 'Warhammer' and by['IronArrow']['kind'] == 'arrow'
    assert by['ClothesPrisonerTunic']['kind'] == 'cloth'
    assert sum(r['hide'] for r in rows) > 50                 # (creatures' weapons, skins: hidden by default)
    assert gameplay.arms({'edited': '1'})['rows'] == []
    server.record_edit({'key': s['key'], 'set': {'DATA.damage': 9}, 'label': 'Iron Sword: damage 9'})
    got = gameplay.arms({'edited': '1'})['rows']
    assert len(got) == 1 and got[0]['damage'] == 9 and got[0]['changed'], got
    made = server.record_new({'from': a['key']})
    got = {r['key']: r for r in gameplay.arms({'edited': '1'})['rows']}
    assert got[made['key']]['new'] and got[made['key']]['rating'] == 25.0 and got[made['key']]['edid'] == 'ArmorIronCuirassCopy'
    server.undo_redo('undo')
    server.undo_redo('undo')
    assert gameplay.arms({'edited': '1'})['rows'] == []
    assert gameplay.arms({'keys': s['key']})['rows'][0]['damage'] == 7

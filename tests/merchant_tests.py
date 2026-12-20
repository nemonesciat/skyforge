"""Merchants (merchants.py, web/merchant.js): imported by tests/run.py. They read the game's own files and write only
to temp folders."""
import os
import struct
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
if APP not in sys.path:
    sys.path.insert(0, APP)


def _game():
    main = sys.modules.get('__main__')
    if not hasattr(main, 'game'):
        import run as main
    return main.game()


def _server():
    import edits
    import home
    import server
    g = _game()
    out = tempfile.mkdtemp(prefix='skyforge-test-')
    home.BACKUPS = os.path.join(out, 'backups')
    server.RECOVERY = os.path.join(out, 'recovery.json')
    server.GD, server.ED = g, edits.Edits()
    return server, g, out


def _by(g, edid):
    return next(f for f in g.forms if g.edid(f) == edid)


def test_merchant_learnt_from_the_game():
    """The kinds start from the game's own vendors (each loaded, no conditions of its own, its chest there); the
    barter line asks for JobMerchantFaction (why a new merchant joins it); the game's vendors read back as they are
    (Belethor 8-20 in his shop, buying all but VendorNoSale/VendorItemKey); the kind that fits a person comes from
    their job, class, the place's owners and kind."""
    import condfuncs
    import merchants
    import tes4
    server, g, _out = _server()
    I = merchants._index()
    assert set(I['templates']) == {k[0] for k in merchants.KINDS}, I['templates']
    for k, t in I['templates'].items():
        assert not I['vendors'][t]['conds'] and I['vendors'][t]['chest'] in g.forms, (k, g.edid(t))
    assert len(I['vendors']) > 100 and len(I['gold']) >= 8
    # (the game's own barter line: every response asks GetInFaction(JobMerchantFaction) and GetOffersServicesNow)
    fn = {v['name']: k for k, v in condfuncs.functions().items()}
    topic = _by(g, 'OfferServicesTopic')
    merchant = _by(g, 'JobMerchantFaction')
    infos = list(g.topic_infos[topic])
    assert len(infos) >= 30
    for inf in infos:
        i, rec = g.forms[inf]
        conds = [(struct.unpack_from('<H', b, 8)[0], g.to_global(i, struct.unpack_from('<I', b, 12)[0]))
                 for t, b in tes4.iter_subrecords(g.plugins[i].data(rec)) if t == 'CTDA']
        assert any(c[0] == fn['GetOffersServicesNow'] for c in conds), g.edid(inf)
        assert (fn['GetInFaction'], merchant) in conds or any(c[0] == fn['GetInFaction'] and g.edid(c[1]) == 'JobInnServer'
                                                              for c in conds)
    key = lambda e: g.key(_by(g, e))
    c = server_card = merchants.card({'key': key('Belethor')})
    cur = c['current']
    assert cur['edid'] == 'ServicesWhiterunBelethorsGoods' and cur['kind'] == 'general', cur
    assert (cur['open'], cur['close'], cur['where'], cur['inverted'], cur['stolen']) == (8, 20, 'cell', True, False), cur
    assert [b['edid'] for b in cur['buys']] == ['VendorNoSale', 'VendorItemKey'] and cur['respawn']
    assert g.edid(g.from_key(cur['gold'])) == 'VendorGoldMisc' and cur['stock'] and cur['shared'] >= 1
    assert server_card['kind'] == 'general' and any('LocTypeStore' in w for w in server_card['why'])
    assert merchants.card({'key': key('Hulda')})['current']['kind'] == 'inn'
    ton = merchants.card({'key': key('Tonilia')})
    assert ton['kind'] == 'fence' and ton['current']['stolen'] and ton['current']['kind'] == 'fence'
    adr = merchants.card({'key': key('AdrianneAvenicci')})
    assert adr['kind'] == 'blacksmith' and 'in JobBlacksmithFaction' in adr['why']
    ulf = merchants.card({'key': key('Ulfberth')})          # (no job of his own: the shop's owners are blacksmiths)
    assert ulf['kind'] == 'blacksmith' and any('WhiterunWarmaidensFaction' in w for w in ulf['why']), ulf['why']
    ys = merchants.card({'key': key('Ysolda')})             # (in Belethor's faction, but not one of his sellers)
    assert ys['current'] is None and ys['person']['ref'] and ys['person']['interior']
    assert {k['id'] for k in ys['kinds']} == {k[0] for k in merchants.KINDS}
    misc = next(l for l in ys['lists'] if l['edid'] == 'VendorItemsMisc')
    assert misc['inverted'] and not next(l for l in ys['lists'] if l['edid'] == 'VendorItemsBlacksmith')['inverted']
    got = merchants.setup_get({'fact': key('ServicesWhiterunWarmaidens')})       # (Use an existing vendor's setup)
    assert got['kind'] == 'blacksmith' and not any(x['edid'].startswith('PerkInvestor') for x in got['stock'])


def test_merchant_make_save_and_read_back():
    """Make Ysolda a blacksmith (one Undo: a vendor faction, a chest of her own under her feet, her own buy list with
    gems added, her factions), change Belethor's hours, Save, and read the plugin back: FACT VENC / VENV / VEND / PLVD
    bytes, the chest persistent in her house, its contents respawning, her SNAM."""
    import espwrite
    import gamedata
    import merchants
    import tes4
    server, g, out = _server()
    key = lambda e: g.key(_by(g, e))
    ys = key('Ysolda')
    c = merchants.card({'key': ys})
    k = next(x for x in c['kinds'] if x['id'] == 'blacksmith')['setup']
    gem, sword = key('VendorItemGem'), key('IronSword')
    body = {'key': ys, 'kind': 'blacksmith', 'open': 7, 'close': 21, 'radius': 0, 'where': 'cell', 'stolen': False,
            'inverted': False, 'vend': k['vend'], 'buys': [x['key'] for x in k['buys']] + [gem], 'gold': k['gold'],
            'stock': [{'item': x['key'], 'count': x['count']} for x in k['stock']] + [{'item': sword, 'count': 3}],
            'respawn': True}
    n = len(server.ED.undo)
    got = merchants.apply(body)
    assert len(server.ED.undo) == n + 1 and server.ED.undo[-1][0] == 'Make Ysolda a merchant'
    assert len(got['made']) == 3 and got['chest'].startswith('+')           # (FLST, CONT, FACT; the chest placed)
    # (indoors the chest goes under the room's lowest floor, not under her: a trader upstairs had one hanging in the
    # room below, Black Marsh, 19 Dec 2026)
    house_things = server.cell_things(_by(g, 'WhiterunYsoldasHouse'))
    lowest = min(t['p'][2] for t in house_things if t.get('p') and t.get('key') != got['chest'])
    assert server.ED.new[got['chest']]['p'][2] <= lowest - 299, (server.ED.new[got['chest']]['p'][2], lowest)
    s = got['setup']
    assert (s['open'], s['close'], s['where'], s['target']) == (7, 21, 'cell', g.key(_by(g, 'WhiterunYsoldasHouse')))
    plain = {p['path']: p for p in server.record_plain(got['fact'])}
    assert plain['VENC']['name'].endswith('(placed)') and plain['VENV.open']['value'] == 7
    assert merchants.card({'key': ys})['current']['fact'] == got['fact']   # (she's a vendor now)
    # (refused: selling "in this place" outside; a thing that can't go in a chest)
    for bad in ({'stock': [{'item': key('WhiterunYsoldasHouse'), 'count': 1}]}, {'open': 25}):
        try:
            merchants.apply(dict(body, **bad))
            assert False, bad
        except ValueError:
            pass
    # (one of the game's vendors: only his faction changes)
    bel = merchants.card({'key': key('Belethor')})['current']
    got2 = merchants.apply({'key': key('Belethor'), 'kind': 'general', 'open': 9, 'close': 20, 'where': 'cell',
                            'inverted': True, 'vend': bel['vend'], 'gold': bel['gold'], 'respawn': True,
                            'stock': [{'item': x['key'], 'count': x['count']} for x in bel['stock']]})
    assert got2['made'] == [] and server.ED.undo[-1][0] == 'Merchant: Belethor'
    w = espwrite.Writer(g, server.ED, 'MerchantTest.esp', out)
    w.write()
    path = os.path.join(out, 'MerchantTest.esp')
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [path])
    try:
        me = len(g2.plugins) - 1
        glob = lambda fid: (me << 24) | (fid & 0xFFFFFF)
        fact = glob(w.new_records[got['fact']])
        d = g2.fields(fact)
        assert g2.edid(fact) == 'ServicesYsolda' and struct.unpack('<I', d['DATA'][:4])[0] & merchants.VENDOR
        assert d['VENV'] == struct.pack('<HHIBBH', 7, 21, 0, 0, 0, 0), d['VENV'].hex()
        house = _by(g, 'WhiterunYsoldasHouse')
        where, cell, _x = struct.unpack('<IIi', d['PLVD'])
        assert where == 1 and g2.to_global(me, cell) == house
        venc = g2.to_global(me, struct.unpack('<I', d['VENC'])[0])
        i, rec = g2.forms[venc]
        assert i == me and rec.tag == 'REFR' and rec.flags & tes4.PERSISTENT and g2.ref_cell[venc] == house
        rf = g2.plugins[i].fields(rec)
        z = struct.unpack_from('<3f', rf['DATA'])[2]
        ysref = g2.forms[g2.from_key(c['person']['ref'])]
        assert z < struct.unpack_from('<3f', g2.plugins[ysref[0]].fields(ysref[1])['DATA'])[2] - 200     # (out of reach)
        base = g2.to_global(me, struct.unpack('<I', rf['NAME'])[0])
        assert base >> 24 == me and g2.fields(base)['DATA'][0] & merchants.RESPAWN
        i, rec = g2.forms[base]
        items = {g2.edid(g2.to_global(i, struct.unpack_from('<I', b)[0])): struct.unpack_from('<i', b, 4)[0]
                 for t, b in tes4.iter_subrecords(g2.plugins[i].data(rec)) if t == 'CNTO'}
        assert items['IronSword'] == 3 and items[g.edid(g.from_key(k['gold']))] == 1 and len(items) == len(k['stock']) + 2
        vend = g2.to_global(me, struct.unpack('<I', d['VEND'])[0])
        i, rec = g2.forms[vend]
        kws = [g2.edid(g2.to_global(i, struct.unpack('<I', b)[0])) for t, b in tes4.iter_subrecords(g2.plugins[i].data(rec)) if t == 'LNAM']
        assert vend >> 24 == me and kws[-1] == 'VendorItemGem' and 'VendorItemWeapon' in kws
        i, rec = g2.forms[_by(g, 'Ysolda')]
        snam = [(g2.edid(g2.to_global(i, struct.unpack_from('<I', b)[0])), struct.unpack_from('<b', b, 4)[0])
                for t, b in tes4.iter_subrecords(g2.plugins[i].data(rec)) if t == 'SNAM']
        assert i == me and snam[0] == ('ServicesYsolda', 0), snam
        assert ('JobMerchantFaction', 0) in snam and ('JobBlacksmithFaction', 0) in snam
        assert ('ServicesWhiterunBelethorsGoods', 0) in snam                 # (what she had stays)
        bf = _by(g, 'ServicesWhiterunBelethorsGoods')
        assert g2.forms[bf][0] == me and g2.fields(bf)['VENV'][:4] == struct.pack('<HH', 9, 20)
        assert g2.fields(bf)['VENV'][9] == 1                                  # (still buys all but the list)
    finally:
        for p in g2.plugins[len(g.plugins):]:
            p.close()
    # (Undo takes the whole setup away)
    server.ED.do_undo()
    server.ED.do_undo()
    assert not server.ED.records and not server.ED.new


def test_merchant_outdoors():
    """Someone outside: a food stall near where they stand (the game's stalls sell near a thing, 8-20); "in this
    place" refused; the chest, persistent, is written into the world's persistent cell, as the game keeps its
    outdoor vendors' chests."""
    import espwrite
    import gamedata
    import merchants
    import tes4
    server, g, out = _server()
    placed = server._placed_people()
    tamriel = next(w for w in g.worlds() if g.edid(w) == 'WhiterunWorld')
    who = None
    for npc, refs in placed.items():
        cell = g.ref_cell[refs[0]]
        if g.forms[npc][1].tag == 'NPC_' and g.ext_cells.get(cell) == tamriel and len(refs) == 1:
            c = merchants.card({'key': g.key(npc)})
            if c['current'] is None and c['person']['templated'] is False:
                who = npc
                break
    assert who is not None
    c = merchants.card({'key': g.key(who)})
    assert not c['person']['interior']
    k = next(x for x in c['kinds'] if x['id'] == 'street')['setup']
    body = {'key': g.key(who), 'kind': 'street', 'open': 8, 'close': 20, 'radius': 512, 'where': 'cell',
            'vend': k['vend'], 'gold': k['gold'], 'stock': [{'item': x['key'], 'count': x['count']} for x in k['stock']]}
    try:
        merchants.apply(body)
        assert False, 'in this place outside'
    except ValueError:
        pass
    got = merchants.apply(dict(body, where='near'))
    assert got['setup']['where'] == 'near' and got['setup']['target'] == c['person']['ref']
    w = espwrite.Writer(g, server.ED, 'MerchantOut.esp', out)
    w.write()
    g2 = gamedata.GameData(g.data_dir, [p.path for p in g.plugins] + [os.path.join(out, 'MerchantOut.esp')])
    try:
        me = len(g2.plugins) - 1
        fact = (me << 24) | (w.new_records[got['fact']] & 0xFFFFFF)
        d = g2.fields(fact)
        assert d['VENV'] == struct.pack('<HHIBBH', 8, 20, 512, 0, 0, 0)
        where, ref, _x = struct.unpack('<IIi', d['PLVD'])
        assert where == 0 and g2.to_global(me, ref) == g2.from_key(c['person']['ref'])
        venc = g2.to_global(me, struct.unpack('<I', d['VENC'])[0])
        assert g2.forms[venc][1].flags & tes4.PERSISTENT and g2.ref_cell[venc] == g2.world_persistent[tamriel]
    finally:
        for p in g2.plugins[len(g.plugins):]:
            p.close()

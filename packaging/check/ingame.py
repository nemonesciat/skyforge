"""The in-game check: a small mod made by Skyforge's own functions (the ones the page uses), for a person to play and
look at what only the game can show. Nothing here starts the game, and nothing is written into the game's Data:
the mod is saved into a folder of its own and packed as a zip to install with a mod manager.

    py -3 packaging\\check\\ingame.py <out folder>

Writes <out>\\Skyforge Check\\ (laid out as Data: the plugin, its scripts, FaceGen, voices, SEQ), <out>\\Skyforge
Check <version>.zip (install it like any mod) and <out>\\in-game-check.md (what to look at, step by step, and what
each step proves). A part that can't be made on this PC (no Creation Kit: no script; no Windows voices: a silent
line) is left out of the mod and the list, and said so.

Version 1: a house made by New house (its navmesh; made a player home), a person whose face is changed (FaceGen
remade at Save), who says a new line (Windows' voice, lip-synced) that pays 77 gold through a response script, and
who follows and can be married; a second person, a merchant."""
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'app')
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), 'out', 'ingame-check'))
os.environ['SKYFORGE_HOME'] = os.path.join(OUT, 'home')     # (Skyforge's own files for this run: not the owner's)
os.environ['SKYFORGE_NO_GAME'] = '1'                       # (and nothing here may start the game)
os.makedirs(os.environ['SKYFORGE_HOME'], exist_ok=True)
sys.path.insert(0, APP)

import edits        # noqa: E402
import espwrite     # noqa: E402
import gamedata     # noqa: E402
import home         # noqa: E402
import scripts      # noqa: E402
import server       # noqa: E402
import version      # noqa: E402

PLUGIN = 'SkyforgeCheck.esp'
MOD = os.path.join(OUT, 'Skyforge Check')
STEPS = []          # (title, what to do in game, what it proves) for the list
LEFT = []           # what couldn't be made here, and why


def say(*a):
    print(*a, flush=True)


def by_edid(g, edid, tag=None):
    return next(f for f in g.forms if g.edid(f) == edid and (tag is None or g.forms[f][1].tag == tag))


def main():
    if os.path.isdir(MOD):
        shutil.rmtree(MOD)
    os.makedirs(MOD)
    t0 = time.time()
    g = gamedata.GameData()
    server.GD, server.ED, server.ACTIVE, server.NEW_NAME = g, edits.Edits(), None, PLUGIN
    server.RECOVERY = os.path.join(home.HOME, 'recovery.json')
    say('Loaded the game: %d plugins, %.0f s' % (len(g.plugins), time.time() - t0))

    # ---------- a house, as New house makes them (its navmesh with it) ----------
    import house as housemod
    import houseserve
    kit = 'architecture\\whiterun\\wrinteriors'
    houseserve._CAT.update(gd=g, cat=housemod.catalogue(g), state='ready')
    size, pick = next((z, s) for z in housemod.SIZES for s in range(20)
                      if housemod.plan(houseserve._CAT['cat'], kit, z, 'home', s)['edid'] == 'WhiterunBreezehome')
    r = houseserve.plan_start({'kit': kit, 'size': size, 'kind': 'home', 'seed': pick})
    if r['state'] != 'ready':
        raise SystemExit('The house could not be chosen: %s' % r)
    made = houseserve.make({'job': r['id'], 'name': 'Skyforge Check House', 'furnish': True, 'navmesh': True})
    house = made['key']
    place = server.ED.places[house]
    edid = place.get('edid') or 'SkyforgeCheckHouse'
    say('House: %s from %s, %d things, navmesh %s' % (edid, made['from'], made['placed'], bool(made.get('navmesh'))))
    STEPS.append(('The house', 'Open the console (~) and type `coc %s`.' % edid,
                  'You arrive inside Breezehome rebuilt by New house as a place of its own: its walls, stairs and '
                  'upstairs, its furniture as when bought, lit like Breezehome. Walk upstairs and through every room.'))
    # (a spot on the floor a step in from the front door, for the people: make's camera point is 110 over it)
    cx, cy, cz = made['entrance'][0], made['entrance'][1], made['entrance'][2] - 110

    def stand(dx, dy):
        return [round(cx + dx, 1), round(cy + dy, 1), round(cz, 1), 0.0, 0.0, 0.0]

    # ---------- the people: copies of Ysolda (a plain townsperson; copies carry no quest of the game's) ----------
    ys = g.key(by_edid(g, 'Ysolda', 'NPC_'))
    # (their own routine: stay round where they're placed. A copy keeps Ysolda's (her market stall, the Bannered Mare,
    # her house): in the game both walked off to Whiterun, the owner, 1 Dec 2026)
    stay = g.key(by_edid(g, 'DefaultSandboxEditorLocation512', 'PACK'))
    a = server.record_new({'from': ys, 'set': {'EDID': 'SkyforgeCheckFriend', 'FULL': 'Tova the Tester', 'PKID': [stay]}})['key']
    b = server.record_new({'from': ys, 'set': {'EDID': 'SkyforgeCheckTrader', 'FULL': 'Brand the Trader', 'PKID': [stay]}})['key']
    server.place({'label': 'Place', 'cell': house, 'items': [{'base': a, 'p': stand(-80, 0), 's': 1},
                                                             {'base': b, 'p': stand(80, 0), 's': 1}]})

    # (her face: Lydia's, with Lydia's race; the game's head for her is made again at Save)
    import faceserve
    lydia = g.key(by_edid(g, 'HousecarlWhiterun', 'NPC_'))
    faceserve.copy({'key': a, 'from': lydia, 'race': True})
    STEPS.append(('A new face', 'Look at Tova the Tester, in the house.',
                  'She has Lydia\'s face (eyes, hair and skin the right colour; not a dark or grey face, which is what '
                  'a head the game wasn\'t given looks like). Skyforge remade her head at Save.'))

    # (a line of her own, spoken by Windows' voice, lip-synced, that pays 77 gold through a script)
    d = server.dialogue_add({'npc': a, 'player': 'Are you the Skyforge check?',
                             'says': 'I am. Skyforge made me, my words and my voice. Here is your pay.'})
    voiced = False
    try:
        server.voice_set({'info': d['info'], 'n': 1, 'speak': True})
        voiced = True
    except Exception as e:
        LEFT.append('Her line has no voice: Windows\' speech wasn\'t available (%s).' % e)
    paid = False
    if scripts.status()['compiler'] and scripts.status()['zip']:
        src = tempfile.mkdtemp(prefix='skyforge-check-')
        with zipfile.ZipFile(scripts.where()['zip']) as z:
            z.extractall(src, [n for n in z.namelist() if n.startswith(scripts.ZIP_DIR)])
        got = server.info_fragment_set({'key': d['info'], 'which': 'end',
                                        'code': 'Game.GetPlayer().AddItem(Game.GetForm(0x0000000F), 77)'},
                                       folder=os.path.join(MOD, 'Source', 'Scripts'),
                                       extra_imports=[os.path.join(src, 'Source', 'Scripts')],
                                       out_dir=os.path.join(MOD, 'Scripts'))
        if got.get('ok'):
            paid = True
        else:
            LEFT.append('Her line\'s script didn\'t compile: %s' % (got.get('log') or '')[:300])
    else:
        LEFT.append('No Creation Kit compiler here: her line pays nothing (no script).')
    STEPS.append(('A new line', 'Talk to Tova. Pick "Are you the Skyforge check?".',
                  'She answers with the new line' + (', spoken (Windows\' voice) with her lips moving' if voiced else '') +
                  ' (a new topic in a quest of the plugin\'s own, started with the game: its SEQ file works)' +
                  ('. When she finishes, you get 77 gold (a response script Skyforge wrote and compiled).' if paid else '.')))

    # (she follows, and can be married)
    server.companion_set({'npc': a, 'follower': True, 'spouse': True, 'behave': True})
    STEPS.append(('A follower and spouse', 'Talk to Tova again: ask her to follow you, and walk through every room of '
                  'the house; tell her to wait, then to come along. Then get an Amulet of Mara (console: '
                  '`player.additem 000C891B 1`), put it on and talk to her.',
                  'The game\'s own "Follow me" lines are there for her, and she follows you through every room without '
                  'getting stuck or walking through walls (the navmesh New house made). With the amulet on, she offers to '
                  'marry you (the wedding itself is at the Temple of Mara in Riften: not needed for this check).'))

    # (he's a merchant: general goods)
    import merchants
    c = merchants.card({'key': b})
    kind = next((x for x in c['kinds'] if x['id'] in ('general', 'generalstore', 'goods')), c['kinds'][0])
    k = kind['setup']
    merchants.apply({'key': b, 'kind': kind['id'], 'open': 0, 'close': 24, 'radius': 0, 'where': 'cell', 'stolen': False,
                     'inverted': False, 'vend': k['vend'], 'buys': [x['key'] for x in k['buys']], 'gold': k['gold'],
                     'stock': [{'item': x['key'], 'count': x['count']} for x in k['stock']], 'respawn': True})
    STEPS.append(('A merchant', 'Talk to Brand the Trader; pick the trade line.',
                  'He trades (%s): he has goods to sell and gold to buy with, and buys what that kind of merchant buys.'
                  % kind.get('label', kind['id'])))

    # (a quest made in the quest flow: talk to Tova, pick up the wooden bowl in the game's own Breezehome, give it
    # to her; no Creation Kit needed: Skyforge's shipped scripts and the game's own)
    import flowserve
    bowl_ref = by_edid(g, 'WhiterunBreezehome', 'CELL')
    bowl = next(r for r in g.refs(bowl_ref) if r['base'] in g.forms and g.forms[r['base']][1].tag == 'MISC'
                and g.name(r['base']) == 'Wooden Bowl' and not r['persistent'])
    made = flowserve.flow_new({'title': 'Skyforge Check: The Wooden Bowl'})
    fl = made['flow']
    tova = [a, 'Tova the Tester']
    fl['steps'] = [
        {'id': 1, 'stage': 10, 'when': {'kind': 'talk', 'who': tova, 'player': 'Need anything?',
                                         'says': 'My wooden bowl. I left it in Breezehome.'},
         'then': [{'kind': 'journal', 'text': 'Tova the Tester left her wooden bowl in Breezehome.'},
                  {'kind': 'objective', 'text': 'Find Tova\'s bowl in Breezehome', 'target': [g.key(bowl['ref']), 'Wooden Bowl']}],
         'ends': ''},
        {'id': 2, 'stage': 20, 'when': {'kind': 'pickup', 'thing': [g.key(bowl['ref']), 'Wooden Bowl']},
         'then': [{'kind': 'objective', 'text': 'Bring the bowl to Tova'}], 'ends': ''},
        {'id': 3, 'stage': 30, 'when': {'kind': 'give', 'who': tova, 'item': [g.key(bowl['base']), 'Wooden Bowl'], 'count': 1,
                                         'player': 'Here is your bowl.', 'says': 'You found it! Take this for your trouble.'},
         'then': [{'kind': 'gold', 'count': 50}, {'kind': 'journal', 'text': 'I gave Tova her bowl back.'}], 'ends': 'done'}]
    got = flowserve.flow_set({'key': made['key'], 'flow': fl})
    if got['problems']:
        LEFT.append('The quest flow check has problems: %s' % '; '.join(p['text'] for p in got['problems']))
    STEPS.append(('A quest made in the quest flow', 'Open the journal (J): Miscellaneous or Quests. Talk to Tova and pick '
                  '"Need anything?". Then go to Breezehome (console: `coc WhiterunBreezehome`), pick up the wooden bowl the '
                  'quest marker shows, come back (`coc %s`), talk to Tova and pick "Here is your bowl."' % edid,
                  'After her answer, "Skyforge Check: The Wooden Bowl" is in the journal with "Find Tova\'s bowl in '
                  'Breezehome" and a quest marker on the bowl. Picking it up completes that objective and shows "Bring the '
                  'bowl to Tova". "Here is your bowl." is offered only while you carry it; after her answer the bowl is '
                  'gone from your inventory, you have 50 gold more, and the quest is completed. No Creation Kit was '
                  'used: the quest runs on two small scripts Skyforge ships and one of the game\'s own.'))

    # (the house is the player's)
    try:
        server.home_make({'cell': house, 'name': 'Skyforge Check House'})
        STEPS.append(('A player home', 'Drop something on the floor of the house (from your inventory: Drop). Go '
                      'somewhere else (console: `coc WhiterunBanneredMare`), wait there (T) 24 hours ten times, and come '
                      'back (`coc %s`). Then sleep in the bed.' % edid,
                      'What you dropped is still there: the house never resets, as the game\'s player houses don\'t. '
                      'Sleeping in the bed isn\'t a crime: it\'s yours.'))
    except Exception as e:
        LEFT.append('The house couldn\'t be made a player home: %s' % e)

    # ---------- Save, as the page's Save does, into the mod's folder ----------
    w = espwrite.Writer(g, server.ED, PLUGIN, MOD, author='Skyforge', description='Skyforge in-game check %s' % version.VERSION)
    got = w.write()
    say('Saved %s: %s' % (PLUGIN, {k: got[k] for k in got if k in ('new', 'changed', 'facegen', 'voices', 'path')}))
    return got


def pack(got):
    ver = version.VERSION
    zpath = os.path.join(OUT, 'Skyforge Check %s.zip' % ver)
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _d, files in os.walk(MOD):
            for f in files:
                p = os.path.join(root, f)
                z.write(p, os.path.relpath(p, MOD))
    lines = ['# Skyforge in-game check (%s)' % ver, '',
             'A small mod Skyforge made with its own tools, to see in the game what Skyforge can only check on paper.',
             'Install `%s` like any mod (Mod Organizer 2: Install a mod from an archive; or unzip it into Data), '
             'switch on `%s`, and start a **new** game (from the menu, or `coc` from the title screen).' % (os.path.basename(zpath), PLUGIN),
             '', 'For each step: what to do, then what you should see. Note what isn\'t so, with a screenshot.', '']
    for n, (title, do, see) in enumerate(STEPS, 1):
        lines += ['## %d. %s' % (n, title), '', '**Do:** ' + do, '', '**You should see:** ' + see, '']
    if LEFT:
        lines += ['## Not in this check', ''] + ['- ' + x for x in LEFT] + ['']
    lines += ['Remove the mod afterwards (it was made for this check only). Made by Skyforge %s.' % ver]
    md = os.path.join(OUT, 'in-game-check.md')
    with open(md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    say('Packed %s and %s' % (zpath, md))


if __name__ == '__main__':
    pack(main())

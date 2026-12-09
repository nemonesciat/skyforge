"""Wait for the next thing a bench run does in Skyforge, then print it and stop (the supervisor posts it and starts
this again): new finished calls since the last look, or a note after `quiet` seconds with none. The last look is
kept in <run folder>/seen.json.

    py -3 watch.py <run folder> [--quiet 360]"""
import json
import os
import sys
import time
import urllib.request

folder = sys.argv[1]
quiet = int(sys.argv[sys.argv.index('--quiet') + 1]) if '--quiet' in sys.argv else 360
meta = json.load(open(os.path.join(folder, 'meta.json'), encoding='utf-8'))
seen_f = os.path.join(folder, 'seen.json')
seen = json.load(open(seen_f, encoding='utf-8')) if os.path.isfile(seen_f) else []


def log():
    with urllib.request.urlopen(meta['base'] + '/api/agents?since=1000000000&log=%d' % meta['log0'], timeout=10) as r:
        return json.load(r).get('log') or []


t0 = time.time()
while True:
    try:
        rows = log()
    except OSError:
        rows = []
    new = [e for e in rows if e['state'] in ('done', 'failed', 'say') and e['n'] not in seen]
    if new:
        for e in new:
            mark = {'done': 'OK  ', 'failed': 'FAIL', 'say': 'SAYS'}[e['state']]
            print('%s %s %s | %s | %s' % (time.strftime('%H:%M', time.localtime(e['t'])), mark, e['tool'],
                                          (e.get('what') or '')[:100], (e.get('text') or '')[:200].replace('\n', ' ')))
        json.dump(seen + [e['n'] for e in new], open(seen_f, 'w', encoding='utf-8'))
        break
    running = [e for e in rows if e['state'] == 'running']
    if time.time() - t0 > quiet:
        print('quiet %d min%s' % (quiet // 60, (': running ' + running[0]['tool']) if running else ': thinking'))
        break
    time.sleep(4)

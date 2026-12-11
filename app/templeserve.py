"""The server's side of the stepped temple (temple.py lays it out): GET /api/temple tells what one would be (pieces,
size), POST /api/temple builds it outside at a spot, its ground levelled under it, trees and rocks in its way taken
away, its stair facing where asked. One Undo.

POST /api/temple {place | world, x, y, facing (degrees, 0 north: where the stair looks), base (tiles across the bottom,
odd), tiers, pieces {mid, corner, stair, top?, fill?} (editor IDs or keys), tile (256), tier (128), sink (how far the
bottom tier stands in the ground, default 16), flatten (default yes), clear (default yes), preview (nothing changed)}"""
import math

import temple

S = None


def bind(server):
    global S
    S = server


def _opts(body):
    import exteriorserve as X
    pieces = body.get('pieces') or {}
    for need in ('mid', 'corner', 'stair'):
        if not pieces.get(need):
            raise ValueError('A stepped temple needs its pieces: {"mid": .., "corner": .., "stair": .., "top": ..} '
                             '(editor IDs of terrace blocks one tile square and one tier tall).')
    keys = {r: S.layoutserve._record(n) for r, n in pieces.items() if n}
    base = int(body.get('base') or 7)
    if base < 1 or base > 41:
        raise ValueError('base is the tiles across the bottom tier: 1 to 41 (7 is a temple, 15 a great one).')
    tile, tier = float(body.get('tile') or temple.TILE), float(body.get('tier') or temple.TIER)
    tiers = body.get('tiers')
    _rows, n = temple.layout(base, tiers, tile, tier)
    world, cell_at = X._place_world(body)
    return keys, base, n, tile, tier, world, cell_at


def info(q):
    """GET /api/temple?base=&tiers=&tile=&tier=: what a temple of that size is (no pieces needed)."""
    base = int(q.get('base') or 7)
    tile, tier = float(q.get('tile') or temple.TILE), float(q.get('tier') or temple.TIER)
    rows, n = temple.layout(base, q.get('tiers'), tile, tier)
    return {'tiers': n, 'blocks': len(rows) - 1, 'across': base * tile, 'height': n * tier,
            'by_role': {r: sum(1 for x in rows if x[0] == r) for r in ('mid', 'corner', 'stair', 'fill', 'top')}}


def build(body):
    import exteriorserve as X
    keys, base, n, tile, tier, world, cell_at = _opts(body)
    x, y = float(body['x']), float(body['y'])
    facing = float(body.get('facing', 180))
    half = base * tile / 2.0
    reach = half * math.sqrt(2) + 96
    with S._lock:
        g = X._ground(world, x, y)
        if g is None:
            raise ValueError('There is no ground at %d, %d: choose a spot on land in an outdoor cell.' % (x, y))
        # (the lowest ground under the bottom tier: so no block's foot hangs over a slope)
        ring = [X._ground(world, x + half * math.cos(a), y + half * math.sin(a)) for a in
                [k * math.pi / 8 for k in range(16)]]
        low = min([h for h in ring if h is not None] + [g])
        sink = float(body.get('sink', 16))
        z = (g if body.get('flatten', True) else low) - sink
        rows = temple.placed(keys, (x, y), facing, z, base, n, tile, tier)
        out = {'tiers': n, 'blocks': len(rows), 'across': base * tile, 'height': n * tier, 'ground': round(g, 1),
               'foot': round(z, 1), 'slope_under': round(max(h for h in ring if h is not None) - low, 1) if any(
                   h is not None for h in ring) else 0}
        if body.get('preview'):
            out['pieces'] = [{'base': k, 'p': [round(v, 1) for v in p[:3]] + [round(math.degrees(p[5]))]} for k, p in rows]
            return out
        n0 = len(S.ED.undo)
        notes = []
        if body.get('flatten', True):
            import agenttools

            class _A:
                srv = S
                cell = None
            try:
                fl = agenttools.x_flatten_ground(_A(), x, y, min(4096.0, reach), level=g, edge=0.3, world=world)
                if fl.get('warning'):
                    notes.append(fl['warning'])
            except ValueError as e:
                notes.append('Ground not levelled: %s' % e)
        changes, placed = {}, []
        if body.get('clear', True):
            seen = set()
            cs = S.GD.CELL_SIZE
            for ax in range(int(math.floor((x - reach) / cs)), int(math.floor((x + reach) / cs)) + 1):
                for ay in range(int(math.floor((y - reach) / cs)), int(math.floor((y + reach) / cs)) + 1):
                    try:
                        seen.add(cell_at(ax * cs + 1, ay * cs + 1))
                    except ValueError:
                        pass
            for ck in seen:
                for t in S.cell(ck)['things']:
                    tp = t.get('p') or [0, 0, 0]
                    low_b = str(t.get('base') or '').lower()
                    if t.get('state') == 'removed' or abs(tp[0] - x) > half + 64 or abs(tp[1] - y) > half + 64:
                        continue
                    # (inside the temple's square, turned or not: its widest reach)
                    if t.get('type') in ('TREE', 'FLOR', 'GRAS') or (t.get('type') == 'STAT' and
                                                                       any(w in low_b for w in X.CLEAR_WORDS)):
                        changes[t['key']] = None if t['key'].startswith('+') else dict(
                            S.ED.get(t['key']) or S._game_state(t['key']), removed=True)
        for k, p in rows:
            nk = S.ED.new_key()
            changes[nk] = {'base': k, 'cell': cell_at(p[0], p[1]), 'p': [float(v) for v in p], 's': 1.0}
            placed.append(nk)
        title = 'Stepped temple (%d tiers, %d across)' % (n, base)
        S.ED.apply(title, changes)
        S.ED.merge_last(len(S.ED.undo) - n0, title)
        if hasattr(S, 'keep_recovery'):
            S.keep_recovery()
    return dict(out, placed=placed, removed=len(changes) - len(placed), notes=notes, label=title,
                edits=S.ED.summary())


GET = {'/api/temple': info}
POST = {'/api/temple': build}

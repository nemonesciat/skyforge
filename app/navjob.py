"""Navmesh for a whole world of one's own as a background job (6 Dec 2026, for a height-map world: 8,558 land cells).

FOLab's Waikiki lesson: a whole-world navmesh run took hours, couldn't be stopped or resumed, and nothing was kept
until a batch ended. Here a job goes over a world's land cells (or a rectangle of them) row by row, south to north,
west to east, each cell made by the same outdoor generation as Generate navmesh (navgen.generate on the cell's
square, its border laid on the navmeshes already made round it) and joined to them at once, both ways; an open edge
toward a cell not made yet is joined when that cell is made.

Kept as it goes, in a store of its own beside the height map (home/worlds/<id>.nav/: one file a cell, NVNM
compressed, and index.json with each cell's state and signature), not in the edits: the edits hold only
'$nav|<world key>' {file: id} (meta), set when the job starts, so the whole job is one Undo and recovery stays small.
A cell with a navmesh in the edits (generated or edited by hand later) wins over the store; editing a stored one by
hand takes a copy into the edits (navserve._nav_take). Save writes the store's cells as it writes the edits' (a NAVM
each, an NVMI each in NAVI, joins both ways), reading them one at a time (espwrite: Writer._write_navmeshes).

Resumable: stop at any point (the cells in hand are dropped); start again carries on from the first cell not made;
a cell made before is made again only when its signature changed (its ground, water or the things standing in and
round it: FOLab's idea). Cells all under water get none.

The generation itself runs in worker processes of their own (python navjob.py --worker, below-normal priority, no
window): navgen is pure Python and takes 2-7 s a cell, so the server's page stays quick; the server thread only
gathers each cell's input (under server._lock) and joins and writes the results."""
import hashlib
import json
import os
import pickle
import queue
import struct
import subprocess
import sys
import threading
import time
import zlib

import navgame
import navgen
import navmesh

S = None            # (server.py)
MAGIC = b'SFNM'
PIECE_MOST = navgame.PIECE_MOST
SIG_VERSION = 2         # (part of every cell's signature: raised when generation changes, so made cells are made again;
                        # 2: open ground simplified toward the game's density, 6 Dec 2026)


def bind(server):
    global S
    S = server


# ---------- the store: home/worlds/<id>.nav/ ----------

def _folder():
    import relief
    return relief.folder()


class Store:
    """One world's navmeshes made by the job: x_y.nm a cell (b'SFNM', u32 header length, header JSON {doors: door keys
    in the navmesh's door order, nb: cell names its links point at}, then zlib(NVNM) with each link's navmesh = 0 for
    itself, else 1 + its index in nb), and index.json {world, cells: {'x,y': {s: done | water | none | big, sig, tris,
    doors, sec}}}."""
    def __init__(self, jid):
        if not jid or any(ch in str(jid) for ch in '\\/:.'):
            raise ValueError('Not a world navmesh store: %r' % jid)
        self.jid = jid
        self.dir = os.path.join(_folder(), jid + '.nav')
        self.index = {'cells': {}}
        self._cache = {}
        p = os.path.join(self.dir, 'index.json')
        if os.path.isfile(p):
            try:
                with open(p, encoding='utf-8') as f:
                    self.index = json.load(f)
            except (OSError, ValueError):
                pass
        self.index.setdefault('cells', {})
        self.lock = threading.RLock()   # (held while a cell is joined and written, and while Save reads the store)
        self.stamp = 0                  # (changes when a cell's navmesh changes: views and Save read again)

    def path(self, x, y):
        return os.path.join(self.dir, '%d_%d.nm' % (x, y))

    def cell(self, x, y):
        return self.index['cells'].get('%d,%d' % (x, y))

    def done(self):
        return [tuple(int(v) for v in k.split(',')) for k, c in list(self.index['cells'].items()) if c.get('s') == 'done']

    def get(self, x, y):
        """A made cell's navmesh as the edits keep one: {nvnm (links to other cells name them 'x,y'), doors}, or None."""
        c = self.cell(x, y)
        if not c or c.get('s') != 'done':
            return None
        hit = self._cache.get((x, y))
        if hit is not None:
            return hit
        try:
            with open(self.path(x, y), 'rb') as f:
                b = f.read()
        except OSError:
            return None
        if b[:4] != MAGIC:
            return None
        n = struct.unpack_from('<I', b, 4)[0]
        head = json.loads(b[8:8 + n].decode('utf-8'))
        nm = navmesh.decode(zlib.decompress(b[8 + n:]))
        nb = head.get('nb') or []
        nm['links'] = [[t, '' if o == 0 else nb[o - 1], tri] for t, o, tri in nm['links']]
        nm['world'], nm['cell'], nm['grid'] = 0, 0, None
        e = {'nvnm': nm, 'doors': head.get('doors') or [], 'how': 'world navmesh', 'replace': []}
        if len(self._cache) > 24:
            self._cache.pop(next(iter(self._cache)))
        self._cache[(x, y)] = e
        return e

    def raw(self, x, y):
        """(header {doors, nb}, NVNM bytes as stored) of a made cell, or None."""
        c = self.cell(x, y)
        if not c or c.get('s') != 'done':
            return None
        try:
            with open(self.path(x, y), 'rb') as f:
                b = f.read()
        except OSError:
            return None
        if b[:4] != MAGIC:
            return None
        n = struct.unpack_from('<I', b, 4)[0]
        return json.loads(b[8:8 + n].decode('utf-8')), zlib.decompress(b[8 + n:])

    def put(self, x, y, e):
        nm = e['nvnm']
        nb = sorted(set(o for _t, o, _tri in nm['links'] if o != ''))
        at = {o: n + 1 for n, o in enumerate(nb)}
        enc = dict(nm, world=0, cell=0, grid=None, links=[[t, 0 if o == '' else at[o], tri] for t, o, tri in nm['links']])
        hb = json.dumps({'doors': e.get('doors') or [], 'nb': nb}).encode('utf-8')
        os.makedirs(self.dir, exist_ok=True)
        tmp = self.path(x, y) + '.part'
        with open(tmp, 'wb') as f:
            f.write(MAGIC + struct.pack('<I', len(hb)) + hb + zlib.compress(navmesh.encode(enc), 6))
        import home
        home.replace(tmp, self.path(x, y))
        # (kept as written: the next cell along the row reads it straight back to join to it)
        self._cache.pop((x, y), None)
        if len(self._cache) > 24:
            self._cache.pop(next(iter(self._cache)))
        self._cache[(x, y)] = {'nvnm': dict(nm, world=0, cell=0, grid=None), 'doors': list(e.get('doors') or []),
                               'how': 'world navmesh', 'replace': []}
        self.stamp += 1

    def drop(self, x, y):
        self._cache.pop((x, y), None)
        try:
            os.remove(self.path(x, y))
        except OSError:
            pass
        self.stamp += 1

    def save_index(self):
        import home
        os.makedirs(self.dir, exist_ok=True)
        home.write_json(os.path.join(self.dir, 'index.json'), self.index, indent=None)

    def size(self):
        """Bytes the store takes on the drive."""
        try:
            return sum(e.stat().st_size for e in os.scandir(self.dir))
        except OSError:
            return 0


_STORES = {}


def store(jid):
    s = _STORES.get(jid)
    if s is None:
        s = _STORES[jid] = Store(jid)
    return s


def pointer(world, ed=None):
    """The store id the edits point at for a world, or None."""
    ed = ed or S.ED
    p = (getattr(ed, 'meta', None) or {}).get('$nav|' + world)
    return p.get('file') if p else None


def _split(key):
    """'+C000801|3,-2' -> ('+C000801', 3, -2), or None for anything else."""
    if not key.startswith('+C') or '|' not in key:
        return None
    w, xy = key.split('|')[:2]
    if xy == 'persistent' or ',' not in xy:
        return None
    x, y = (int(v) for v in xy.split(','))
    return w, x, y


def entry(key, ed=None):
    """A cell's navmesh from its world's job store (None when the edits don't point at one, or it has none)."""
    got = _split(key)
    if not got:
        return None
    jid = pointer(got[0], ed)
    if not jid:
        return None
    return store(jid).get(got[1], got[2])


def nav_entry(key):
    """A cell's navmesh waiting for Save: the edits' own (generated or edited by hand: it wins), else the world job's."""
    return S.ED.nav.get('~' + key) or entry(key)


def saved_cells(ed):
    """Save's list: [(cell key, store, x, y)] the job stores' made cells of worlds still in the edits whose navmesh
    the edits don't hold themselves, in a fixed order."""
    out = []
    for k in sorted(getattr(ed, 'meta', {}) or {}):
        if not k.startswith('$nav|'):
            continue
        w = k[len('$nav|'):]
        pl = ed.places.get(w)
        if not pl or pl.get('kind') != 'world' or not (ed.meta[k] or {}).get('file'):
            continue
        import relief
        x0, y0, x1, y1 = relief.bounds(pl)
        st = store(ed.meta[k]['file'])
        for x, y in sorted(st.done()):
            ck = '%s|%d,%d' % (w, x, y)
            if x0 <= x <= x1 and y0 <= y <= y1 and '~' + ck not in ed.nav:
                out.append((ck, st, x, y))
    return out


def save_bytes(head, b, world, x, y, me, fid_of, door_ref):
    """Save's quick way with a stored cell (no decoding of its triangles: ~8,500 a a height-map world cell): the NVNM bytes
    with the world and grid square set, each link's navmesh made a form ID (fid_of(cell name), me for itself) and each
    door's reference set (door_ref(door key)). (bytes, centre, form IDs it links to), or None when an edge must be
    opened (a cell not written from the store) or a door is gone: then it goes the long way (decoded)."""
    names = head.get('nb') or []
    fids = []
    for o in names:
        f = fid_of(o)
        if not f:
            return None
        fids.append(f)
    doors = head.get('doors') or []
    refs = []
    for k in doors:
        r = door_ref(k) if k else 0
        if not r:
            return None
        refs.append(r)
    out = bytearray(b)
    struct.pack_into('<Ihh', out, 8, world, y, x)          # (world, then the grid square: y, x)
    q = 16
    nv = struct.unpack_from('<I', out, q)[0]
    vb = q + 4
    q = vb + 12 * nv
    nt = struct.unpack_from('<I', out, q)[0]
    q += 4 + 16 * nt
    nl = struct.unpack_from('<I', out, q)[0]
    q += 4
    linked = set()
    for k in range(nl):
        o = struct.unpack_from('<I', out, q + 10 * k + 4)[0]
        f = me if o == 0 else fids[o - 1]
        struct.pack_into('<I', out, q + 10 * k + 4, f)
        linked.add(f)
    q += 10 * nl
    nd = struct.unpack_from('<I', out, q)[0]
    if nd != len(refs):
        return None
    q += 4
    for k in range(nd):
        struct.pack_into('<II', out, q + 10 * k + 2, 0xE48B73F3, refs[k])
    if nv:
        sx = sy = sz = 0.0
        for a, bb, c in struct.iter_unpack('<3f', bytes(out[vb:vb + 12 * nv])):
            sx += a; sy += bb; sz += c
        centre = [sx / nv, sy / nv, sz / nv]
    else:
        centre = [0.0, 0.0, 0.0]
    return bytes(out), centre, linked, refs


# ---------- the worker process: navgen on one cell at a time ----------

def _send(f, obj):
    b = pickle.dumps(obj, protocol=4)
    f.write(struct.pack('<Q', len(b)) + b)
    f.flush()


def _recv(f):
    head = f.read(8)
    if len(head) < 8:
        return None
    n = struct.unpack('<Q', head)[0]
    b = f.read(n)
    if len(b) < n:
        return None
    return pickle.loads(b)


def worker_main():
    """python navjob.py --worker: requests (tris, doors, area, water, seams) on stdin, (nm, stats) on stdout."""
    inp, out = sys.stdin.buffer, sys.stdout.buffer
    while True:
        req = _recv(inp)
        if req is None:
            return
        try:
            t0 = time.time()
            nm, stats = navgen.generate(req['tris'], req['doors'], area=req['area'], water=req['water'], seams=req['seams'],
                                        ground=req.get('ground'))
            stats['seconds'] = round(time.time() - t0, 2)
            _send(out, (nm, stats))
        except Exception as e:            # (a cell that fails says why; the job goes on with the next)
            _send(out, (None, {'why': 'Generation failed: %s' % e}))


class Worker:
    def __init__(self):
        flags = 0x00004000 | 0x08000000 if os.name == 'nt' else 0      # (below normal priority, no window)
        kw = {'creationflags': flags} if os.name == 'nt' else {'preexec_fn': lambda: os.nice(10)}
        self.p = subprocess.Popen([sys.executable, os.path.abspath(__file__), '--worker'], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, **kw)

    def run(self, req):
        _send(self.p.stdin, req)
        got = _recv(self.p.stdout)
        if got is None:
            raise OSError('The navmesh worker stopped.')
        return got

    def kill(self):
        try:
            self.p.kill()
        except OSError:
            pass


# ---------- the job ----------

JOB = {'thread': None, 'stop': None, 'status': {'state': 'none'}, 'workers': []}


def _cell_key(w, x, y):
    return '%s|%d,%d' % (w, x, y)


def _land_heights(w, pl, x, y):
    import relief
    e = S.ED.land.get('#' + _cell_key(w, x, y))
    return e['h'] if e and e.get('h') else relief.base_heights(pl, x, y)


def _is_land(w, pl, x, y):
    water = pl.get('water')
    return water is None or max(_land_heights(w, pl, x, y)) > water


def signature(w, x, y):
    """What a cell's navmesh is made from, hashed: its ground, its water, and the things standing in it and within
    1,500 of it (what each is, where, how turned and scaled, kept or taken away) and the doors there."""
    got = S.world_cells(w, [(xx, yy) for yy in (y - 1, y, y + 1) for xx in (x - 1, x, x + 1)])
    mid = next((c for c in got if c['x'] == x and c['y'] == y), None)
    if not mid or not mid.get('land'):
        return None
    size = S.GD.CELL_SIZE
    x0, y0, reach = x * size, y * size, 1500.0
    things = []
    for c in got:
        for t in c.get('things', []):
            p = t['p']
            if not (x0 - reach <= p[0] <= x0 + size + reach and y0 - reach <= p[1] <= y0 + size + reach):
                continue
            things.append([t['key'], t.get('bkey') or '', t.get('model') or '', t['type'], [round(v, 1) for v in p[:3]],
                           [round(v, 4) for v in p[3:6]], round(t.get('s') or 1.0, 4), t.get('state') or '',
                           bool(t.get('door'))])
    things.sort()
    body = json.dumps([SIG_VERSION, [round(v) for v in mid['land']['h']], mid.get('water'), things], separators=(',', ':'))
    return hashlib.sha1(body.encode('utf-8')).hexdigest()[:20]


def _order(rect):
    """Rows, south to north, west to east: each cell's west and south neighbours are made before it."""
    x0, y0, x1, y1 = rect
    return [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]


def _finished(c):
    return bool(c) and c.get('s') in ('done', 'none', 'big', 'hand', 'water')


def status(q=None):
    """{state: none | running | stopping | stopped | done | error, world, done, total (land cells), made, on [x, y],
    what, cell_seconds, left (seconds), file}."""
    st = dict(JOB['status'])
    w = (q or {}).get('world')
    if w and st.get('world') not in (None, w):
        st = {'state': 'none'}
    if w and st.get('state') in (None, 'none'):
        jid = pointer(w)
        if jid:                                     # (a job stopped before a restart: what its store has)
            s = store(jid)
            cells = list(s.index['cells'].values())
            total = s.index.get('total', 0)
            done = sum(1 for c in cells if _finished(c) and c.get('s') != 'water')
            st = {'state': 'done' if total and done >= total else 'stopped' if cells else 'none', 'world': w,
                  'file': jid, 'done': done, 'total': total, 'made': sum(1 for c in cells if c.get('s') == 'done')}
    return st


def start(body):
    """Start (or carry on) navmesh for a whole world of the plugin's own: {world, rect: [x0, y0, x1, y1] (cells;
    default the whole world), workers: 1-3 processes (default 1: light; 0 = in this process)}. The first start is one
    Undo step (the edits point at the world's store); later starts carry on in the same store."""
    import relief
    w = body.get('world') or ''
    if JOB['thread'] is not None and JOB['thread'].is_alive():
        raise ValueError('World navmesh is running already (%s): stop it first.' % JOB['status'].get('world'))
    with S._lock:
        pl = S.ED.places.get(w)
        if not pl or pl.get('kind') != 'world':
            raise ValueError('Give world: a worldspace of the plugin\'s own (its +C key).')
        bx0, by0, bx1, by1 = relief.bounds(pl)
        rect = body.get('rect') or [bx0, by0, bx1, by1]
        rect = [max(bx0, int(rect[0])), max(by0, int(rect[1])), min(bx1, int(rect[2])), min(by1, int(rect[3]))]
        if rect[0] > rect[2] or rect[1] > rect[3]:
            raise ValueError('That rectangle is outside the world (%d,%d to %d,%d).' % (bx0, by0, bx1, by1))
        jid = pointer(w)
        if not jid:
            jid = time.strftime('n%Y%m%d%H%M%S')
            while os.path.exists(os.path.join(_folder(), jid + '.nav')) or jid in _STORES:
                jid += 'b'
            S.ED.apply('Navmesh the world: ' + (pl.get('name') or pl.get('edid') or w), {'$nav|' + w: {'file': jid}})
            if hasattr(S, 'keep_recovery'):
                S.keep_recovery()
        st = store(jid)
        st.index['world'] = w
        st.index['relief'] = pl.get('relief')
    workers = max(0, min(3, int(body.get('workers', 1))))
    stop = threading.Event()
    JOB.update(stop=stop, status={'state': 'running', 'world': w, 'file': jid, 'rect': rect, 'done': 0, 'total': 0,
                                  'made': 0, 'made_now': 0, 'what': 'Counting the land cells', 'workers': workers,
                                  'started': time.time()})
    t = threading.Thread(target=_run, args=(w, jid, rect, workers, stop, int(body.get('limit') or 0)), daemon=True,
                         name='world navmesh')
    JOB['thread'] = t
    t.start()
    return status()


def stop_job(body=None):
    """Stop the running job: the cells in hand are dropped, every cell finished is kept."""
    t = JOB['thread']
    if t is None or not t.is_alive():
        return status(body)
    JOB['status']['state'] = 'stopping'
    JOB['stop'].set()
    for wk in list(JOB['workers']):
        wk.kill()
    if (body or {}).get('wait', True):
        t.join(30)
    return status()


def wait(seconds=None):
    """Until the running job ends (tests, the agent tool's wait)."""
    t = JOB['thread']
    if t is not None:
        t.join(seconds)
    return status()


def _run(w, jid, rect, workers, stop, limit):
    st = store(jid)
    s = JOB['status']
    pool = []
    try:
        with S._lock:
            pl = S.ED.places.get(w)
            if not pl:
                raise ValueError('The world is gone.')
            order = _order(rect)
            land = [(x, y) for x, y in order if _is_land(w, pl, x, y)]
        landset = set(land)
        with st.lock:
            for x, y in order:                      # (cells all under water: none)
                if (x, y) not in landset:
                    if (st.cell(x, y) or {}).get('s') == 'done':
                        _unmake(st, x, y)
                    st.index['cells']['%d,%d' % (x, y)] = {'s': 'water'}
            st.index['total'] = len(land)
            st.index['rect'] = rect
            st.save_index()
        s.update(total=len(land), water=len(order) - len(land),
                 made=sum(1 for c in list(st.index['cells'].values()) if c.get('s') == 'done'))
        todo, results = queue.Queue(), queue.Queue()
        if workers:
            pool = [Worker() for _ in range(workers)]
            JOB['workers'] = pool

            def serve(wk):
                while not stop.is_set():
                    try:
                        item = todo.get(timeout=0.3)
                    except queue.Empty:
                        continue
                    try:
                        results.put((item, wk.run(item['req']), None))
                    except Exception as e:
                        results.put((item, None, e))
                        return
            for wk in pool:
                threading.Thread(target=serve, args=(wk,), daemon=True).start()
        run = {'made': 0, 'done': 0, 't0': None, 'times': []}
        busy = set()

        def finish(item, got, err):
            x, y = item['x'], item['y']
            busy.discard((x, y))
            if err is not None or got is None:
                raise err or OSError('No answer for cell %d,%d.' % (x, y))
            nm, stats = got
            with st.lock:
                was = (st.cell(x, y) or {}).get('s') == 'done'
                _keep(st, x, y, nm, stats, item)
                now = (st.cell(x, y) or {}).get('s') == 'done'
            run['times'].append(stats.get('seconds') or 0)
            run['made'] += 1
            run['done'] += 1
            s['made'] += int(now) - int(was)
            s['triangles'] = s.get('triangles', 0) + (stats.get('triangles') or 0)
            _progress(s, st, run, workers)
            if limit and run['made'] >= limit:
                stop.set()

        it = iter(land)
        ended, flying = False, 0
        while not stop.is_set():
            # (each worker kept busy: one cell more than there are workers is gathered, so the next one is ready when a
            # worker is free; memory stays small)
            while not ended and flying < (workers + 1 if workers else 1) and not stop.is_set():
                try:
                    x, y = next(it)
                except StopIteration:
                    ended = True
                    break
                item = _prepare(w, jid, st, x, y, busy)
                if item == 'gone':
                    raise ValueError('The world\'s navmesh was undone: the job stopped (start it again to carry on).')
                if item is None:
                    run['done'] += 1
                    s['done'] = run['done']
                    continue
                busy.add((x, y))
                s['on'], s['what'] = [x, y], 'Cell %d, %d' % (x, y)
                run['t0'] = run['t0'] or time.time()
                if workers:
                    todo.put(item)
                    flying += 1
                    continue
                req = item['req']
                t1 = time.time()
                nm, stats = navgen.generate(req['tris'], req['doors'], area=req['area'], water=req['water'],
                                            seams=req['seams'], ground=req.get('ground'))
                stats['seconds'] = round(time.time() - t1, 2)
                finish(item, (nm, stats), None)
            if not flying:
                if ended:
                    break
                continue
            try:
                item, got, err = results.get(timeout=0.3)
            except queue.Empty:
                continue
            flying -= 1
            finish(item, got, err)
        with st.lock:
            st.save_index()
        left = sum(1 for xy in land if not _finished(st.cell(*xy)))
        s.update(state='stopped' if left else 'done', what='Stopped' if left else 'Done', left=None, on=None,
                 done=len(land) - left)
    except Exception as e:
        try:
            with st.lock:
                st.save_index()
        except OSError:
            pass
        s.update(state='stopped' if stop.is_set() else 'error', error=None if stop.is_set() else str(e), on=None)
    finally:
        stop.set()
        for wk in pool:
            wk.kill()
        JOB['workers'] = []
        s['seconds'] = round(time.time() - s.get('started', time.time()), 1)


def _progress(s, st, run, workers):
    s['done'] = run['done']
    s['made_now'] = run['made']
    el = time.time() - (run['t0'] or time.time())
    rate = run['made'] / el if el > 0 and run['made'] else 0
    s['cell_seconds'] = round(sum(run['times']) / len(run['times']), 2) if run['times'] else None
    s['left'] = round((s['total'] - s['done']) / rate) if rate else None
    if run['made'] % 10 == 0:                       # (the index on the drive: often enough to lose little)
        with st.lock:
            st.save_index()


def _prepare(w, jid, st, x, y, busy):
    """Under the lock: None when the cell needs nothing (made already and unchanged, or the edits have their own),
    'gone' when the edits no longer point at this store, else what the worker needs."""
    key = _cell_key(w, x, y)
    with S._lock:
        if pointer(w) != jid or w not in S.ED.places:
            return 'gone'
        name = '%d,%d' % (x, y)
        c = st.cell(x, y) or {}
        if '~' + key in S.ED.nav:                   # (one of the edits' own: it wins; the store's is kept for Undo)
            if c.get('s') != 'done':
                st.index['cells'][name] = dict(c, s='hand')
            return None
        sig = signature(w, x, y)
        if c.get('sig') == sig and c.get('s') in ('done', 'none', 'big'):
            return None
        tris, doors, water, area, ground = S._nav_input_out(w, x, y, ground=True)
        seams = S._nav_seams(key, set(busy))
    return {'x': x, 'y': y, 'sig': sig, 'doors': doors,
            'req': {'tris': tris, 'doors': [(a, b, z, 0) for a, b, z, _k in doors], 'area': area, 'water': water,
                    'seams': seams, 'ground': ground}}


def _unmake(st, x, y):
    """A made cell taken out: its neighbours' links to it opened again."""
    me = '%d,%d' % (x, y)
    for dx, dy in navgame.SIDES:
        n = st.get(x + dx, y + dy)
        if n:
            n = json.loads(json.dumps(n))
            if navgame.release(n['nvnm'], {me}):
                st.put(x + dx, y + dy, n)
    st.drop(x, y)
    st.index['cells'].pop(me, None)


def _keep(st, x, y, nm, stats, item):
    """A finished cell into the store, joined to the made cells round it (both ways)."""
    import math
    name = '%d,%d' % (x, y)
    if (st.cell(x, y) or {}).get('s') == 'done':
        _unmake(st, x, y)
    if nm is None:
        st.index['cells'][name] = {'s': 'none', 'sig': item['sig'], 'why': stats.get('why', '')}
        return
    if len(nm['tris']) > PIECE_MOST:                # (over the game's limit for one navmesh: Generate navmesh cuts those)
        st.index['cells'][name] = {'s': 'big', 'sig': item['sig'], 'tris': len(nm['tris'])}
        return
    doors = item['doors']
    order = []
    for tri, _crc, _ref in nm['doors']:
        c = [sum(nm['verts'][v][k] for v in nm['tris'][tri][:3]) / 3 for k in range(2)]
        order.append(min(doors, key=lambda d: math.hypot(d[0] - c[0], d[1] - c[1]))[3])
    nm['links'] = [[t, '' if o in ('', 0) else o, tri] for t, o, tri in nm.get('links', [])]
    navs = [(name, nm, (0, x, y), False)]
    near = {}
    for dx, dy in navgame.SIDES:
        n = st.get(x + dx, y + dy)
        if n:
            n = json.loads(json.dumps(n))           # (a copy: the store's cache stays as the file is until it's written)
            navgame.release(n['nvnm'], {name})
            near[(x + dx, y + dy)] = n
            navs.append(('%d,%d' % (x + dx, y + dy), n['nvnm'], (0, x + dx, y + dy), True))
    navgame.join(navs, S.GD.CELL_SIZE)
    st.put(x, y, {'nvnm': nm, 'doors': order})
    for (nx, ny), n in near.items():
        st.put(nx, ny, n)
    st.index['cells'][name] = {'s': 'done', 'sig': item['sig'], 'tris': len(nm['tris']), 'doors': [d for d in order if d],
                               'sec': stats.get('seconds')}


# ---------- routes ----------

def route_start(body):
    got = start(body)
    with S._lock:
        got['edits'] = S.ED.summary()
    return got


def route_stop(body):
    return stop_job(body)


def route_status(q):
    return status(q)


GET = {'/api/navmesh/world': route_status}
POST = {'/api/navmesh/world': route_start, '/api/navmesh/world/stop': route_stop}


if __name__ == '__main__' and '--worker' in sys.argv:
    worker_main()

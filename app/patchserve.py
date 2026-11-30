"""File › Make patch and File › Merge another plugin in, on top of server.py's own state (GD, ED, ACTIVE,
NEW_NAME). patch.py and mergein.py do the work; here they meet the edits:

- GET /api/patch?kinds=&removals=  what Make patch would merge (nothing changes); POST /api/patch the same laid into
  the active plugin as record edits, one Undo ('Make patch').
- GET /api/merge?plugin=  what merging that plugin in would do, or why it can't be; POST /api/merge {plugin} asks for it
  (one Undo; Save does it, then loads the game again without the merged plugin); POST /api/merge/cancel {plugin}.

bind(server) is called once by server.py."""
import os

import mergein
import patch

S = None


def bind(server):
    global S
    S = server
    # (the Changes panel lists plugins waiting to be merged in; its × takes one back)
    shown, drop = server.changes_list, server.changes_drop

    def changes_list():
        got = shown()
        rows = [{'key': mergein.KEY + ':' + p, 'label': p, 'sub': 'merged in at the next Save', 'go': {'kind': 'none'}}
                for p in mergein.pending(S.ED)]
        if rows:
            got['groups'].append({'group': 'Plugins merged in', 'rows': rows})
        return got

    def changes_drop(body):
        keys = body.get('keys') or []
        mine = [k for k in keys if k.startswith(mergein.KEY + ':')]
        if mine and len(mine) == len(keys):
            rest = [p for p in mergein.pending(S.ED) if mergein.KEY + ':' + p not in mine]
            S.ED.apply('Don\'t merge %s' % ', '.join(k.split(':', 1)[1] for k in mine), {mergein.KEY: rest or None})
            return {'edits': S.ED.summary()}
        return drop({'keys': [k for k in keys if k not in mine]})
    server.changes_list, server.changes_drop = changes_list, changes_drop


def _active():
    """(load-order index of the active file or None, its name or the new plugin's)."""
    if S.ACTIVE and S.ACTIVE.lower() in S.GD.names:
        return S.GD.names.index(S.ACTIVE.lower()), S.ACTIVE
    return None, S.NEW_NAME


def _kinds(q):
    got = q.get('kinds')
    if isinstance(got, str):
        got = [k for k in got.split(',') if k]
    return [k for k in (got or patch.KINDS) if k in patch.KINDS]


def patch_plan(q):
    ai, name = _active()
    if q.get('into') == 'new':              # (into a new plugin: it will load after everything)
        ai, name = None, q.get('name') or 'a new plugin'
    removals = 'tagged' if q.get('removals') == 'tagged' else 'all'
    got = patch.plan(S.GD, ai, _kinds(q), removals)
    got.update(active=name, new=ai is None and bool(name), unsaved=bool(S.ED),
               kind_labels=[[k, v[0]] for k, v in patch.KINDS.items()],
               already=sum(1 for r in got['records'] if '%' + r['key'] in S.ED.records))
    return got


def patch_make(body):
    ai, name = _active()
    if not name:
        return {'error': 'There is no plugin to put the patch in: make a new plugin first (File › New plugin…).'}
    removals = 'tagged' if body.get('removals') == 'tagged' else 'all'
    found = patch.plan(S.GD, ai, _kinds(body), removals)
    if not found['records']:
        return {'error': 'Nothing to merge: every record those plugins change comes out as the last of them has it.',
                'left': found['left']}
    changes, kept = patch.changes(found, S.ED.records)
    S.ED.apply('Make patch (%d record%s)' % (len(changes), '' if len(changes) == 1 else 's'), changes)
    return {'edits': S.ED.summary(), 'records': len(changes), 'kept': kept, 'left': len(found['left']), 'into': name}


def _merge_choices(ai):
    import gamedata
    official = {n.lower() for n in gamedata.official_plugins(S.GD.data_dir)}
    return [os.path.basename(p.path) for j, p in enumerate(S.GD.plugins)
            if j != ai and S.GD.names[j] not in official]


def merge_look(q):
    ai, name = _active()
    choices = _merge_choices(ai)
    plugin = q.get('plugin') or (choices[-1] if choices else '')
    out = {'choices': choices, 'into': name, 'unsaved': bool(S.ED), 'pending': mergein.pending(S.ED)}
    if not plugin:
        out['refuse'] = ['There\'s no other plugin loaded to merge in: tick it in File > Data.']
        return out
    try:
        i = mergein._index(S.GD, plugin)
    except mergein.CantMerge as e:
        out['refuse'] = [str(e)]
        return out
    out.update(mergein.look(S.GD, i, ai, name, S.ED))
    out['pending'] = mergein.pending(S.ED)
    return out


def merge_ask(body):
    ai, name = _active()
    got = merge_look({'plugin': body.get('plugin')})
    if got.get('refuse'):
        return {'error': ' '.join(got['refuse'])}
    now = mergein.pending(S.ED)
    if got['plugin'] in now:
        return {'error': '%s is already being merged in at the next Save.' % got['plugin']}
    # (whatever the edits point at in it is re-pointed at Save; what it is changed into by other edits stays theirs)
    S.ED.apply('Merge %s in' % got['plugin'], {mergein.KEY: now + [got['plugin']]})
    return {'edits': S.ED.summary(), 'pending': mergein.pending(S.ED), 'into': name}


def merge_cancel(body):
    now = mergein.pending(S.ED)
    p = body.get('plugin')
    if p not in now:
        return {'error': '%s isn\'t waiting to be merged.' % p}
    rest = [x for x in now if x != p]
    S.ED.apply('Don\'t merge %s' % p, {mergein.KEY: rest or None})
    return {'edits': S.ED.summary(), 'pending': rest}


def after_save(loaded, edits):
    """The plugins to load again after Save: those merged into the active file aren't (it holds them now)."""
    gone = {n.lower() for n in mergein.pending(edits)}
    return [n for n in loaded if n.lower() not in gone]


GET = {'/api/patch': patch_plan, '/api/merge': merge_look}
POST = {'/api/patch': patch_make, '/api/merge': merge_ask, '/api/merge/cancel': merge_cancel}

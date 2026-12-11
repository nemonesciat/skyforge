"""What a mesh may not do that none of the game's own meshes does: faults that have crashed Skyrim, measured against
every mesh in the game's archives. One place for the rules, used by Import (refused), Save (refused), Play (refused,
loose meshes in the data folders checked, a file read again only when it changes) and World > Check models.

Measured on the game's meshes (game and DLC archives):
  * every bhkCompressedMeshShape (8,187) has the model's root as its target, those under a collision hung on a side
    node too. One pointing at a side node made Skyrim close while loading a cell (6 Dec 2026).
  * NOT a rule: a plain bhkRigidBody on a side node. 3,052 of the game's 27,755 meshes do it (measured 11 Dec 2026,
    when a harvestable lily pad built that way crashed the game); its cause is still unproven, so it isn't refused.

Each fault is a sentence; an empty list is a mesh the game takes."""
import struct



def _name(nf, i):
    b = nf.blocks[i] if 0 <= i < len(nf.blocks) else None
    n = b.f.get('name') if b is not None and isinstance(b.f, dict) else None
    return '"%s"' % n if n else 'block %d' % i


def faults(data):
    """Sentences for each way the mesh differs from all of the game's own, [] when none (or it can't be read: reading
    is Import's own check)."""
    try:
        import nifwrite
        nf = nifwrite.read(data)
    except Exception:
        return []
    out = []
    for b in nf.blocks:
        if b.type != 'bhkCompressedMeshShape' or not isinstance(b.f, dict):
            continue
        raw = b.f.get('raw')
        if isinstance(raw, (bytes, bytearray)) and len(raw) >= 4:
            t = struct.unpack_from('<i', raw)[0]
            if t > 0:
                out.append('its collision mesh points at %s, not the model\'s root; none of the game\'s 8,187 do, and '
                           'one such mesh made Skyrim close while loading a cell: rebuild its collision on the root'
                           % _name(nf, t))
                break
    return out

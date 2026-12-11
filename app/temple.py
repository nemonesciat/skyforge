"""A stepped temple (a pyramid of terraces, as the Argonians' xanmeer, the Maya's and Aztecs' temples) built from a
kit's terrace pieces: a mod's own blocks, one tile square and one tier tall (Black Marsh, 10 Dec 2026: "more in the
stone temple setting"; its xanmeer kit has TerraceMid01, TerraceCorner01, TerraceStair01 and TopShrine01).

The pieces, all a tile square (default 256) and a tier tall (default 128), their front toward -y, z 0 at their foot:
  mid     an edge block, carved on its front
  corner  an outer corner, carved on its front and its left (-x)
  stair   a stair up its middle from its front (-y) to its back, as tall as a tier
  top     (optional) what stands on the top tier: a shrine, a temple house
Tier t is a ring of blocks t tiles in from the base all round, so each tier leaves a walk round the one above it; the
top tier is whole. One stair a tier stands in the middle of the front side, so the stairs make one flight to the top.
Only blocks that show are laid (nothing under a higher tier but its ring).

Placed as the game turns: rz clockwise from above, a piece's front (-y) turned by rz faces (sin, cos) of rz + 180."""
import math

TILE = 256.0
TIER = 128.0


def layout(base=7, tiers=None, tile=TILE, tier=TIER, stairs=True):
    """[(role, x, y, z, rz)] in the temple's own frame (its middle at 0, 0; ground z 0; the stair side toward -y).
    base: tiles across the bottom tier (odd keeps the stair in the middle); tiers: how many (default as many as fit,
    the top tier at least three tiles across)."""
    base = max(1, int(base))
    most = max(1, (base - 1) // 2)       # (the top tier at least three across: its stair in front, the top on its middle)
    tiers = most if tiers is None else max(1, min(int(tiers), most))
    out = []
    for t in range(tiers):
        n = base - 2 * t
        top = t == tiers - 1
        z = t * tier
        mid_i = (n - 1) // 2 if n % 2 else n // 2
        for j in range(n):
            for i in range(n):
                edge = i in (0, n - 1) or j in (0, n - 1)
                if not edge and not top:
                    continue                                # (under the next tier: never seen)
                x, y = (i - (n - 1) / 2.0) * tile, (j - (n - 1) / 2.0) * tile
                if n == 1:
                    role, rz = ('stair', 0.0) if stairs and not top else ('mid', 0.0)
                elif stairs and j == 0 and i == mid_i:
                    role, rz = 'stair', 0.0
                elif (i, j) == (0, 0):
                    role, rz = 'corner', 0.0
                elif (i, j) == (n - 1, 0):
                    role, rz = 'corner', 270.0
                elif (i, j) == (n - 1, n - 1):
                    role, rz = 'corner', 180.0
                elif (i, j) == (0, n - 1):
                    role, rz = 'corner', 90.0
                elif j == 0:
                    role, rz = 'mid', 0.0
                elif j == n - 1:
                    role, rz = 'mid', 180.0
                elif i == 0:
                    role, rz = 'mid', 90.0
                elif i == n - 1:
                    role, rz = 'mid', 270.0
                else:
                    role, rz = 'fill', 0.0                  # (the top tier's middle)
                out.append((role, x, y, z, rz))
    out.append(('top', 0.0, 0.0, tiers * tier, 0.0))
    return out, tiers


def size(base=7, tile=TILE):
    """Half the temple's width (its middle to a corner of its bottom tier)."""
    return base * tile / 2.0 * math.sqrt(2)


def placed(pieces, at, facing=180.0, z=0.0, base=7, tiers=None, tile=TILE, tier=TIER, stairs=True):
    """[(record key, [x, y, z, 0, 0, rz radians])]: the layout turned so its stair faces `facing` (degrees, 0 north,
    90 east), its middle at `at`, its foot at z. pieces: {mid, corner, stair, top?, fill?} record keys (fill: the top
    tier's middle, default mid)."""
    rows, _n = layout(base, tiers, tile, tier, stairs)
    turn = math.radians((facing - 180.0) % 360)         # (the stair side is -y, which faces 180 unturned)
    c, s = math.cos(turn), math.sin(turn)
    out = []
    for role, x, y, dz, rz in rows:
        key = pieces.get(role) or (pieces.get('mid') if role == 'fill' else None)
        if not key:
            continue
        wx, wy = x * c + y * s, -x * s + y * c             # (turned clockwise, as the game turns)
        out.append((key, [at[0] + wx, at[1] + wy, z + dz, 0.0, 0.0, (math.radians(rz) + turn) % (2 * math.pi)]))
    return out

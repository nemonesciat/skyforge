"""A helper process for World > Generate LOD (lodserve._generate_objects): builds a batch of far-off object tiles on a
core of its own, so a big world's tiles are made side by side (Black Marsh's 775 tiles: about 3 hours on one core).

    python lodworker.py <job.pkl> <out.pkl> <progress.txt>

job: {'edid', 'tiles': [((level, x, y), old, new, game tile bytes or None)], 'models': {mesh path: bytes}}; it writes
[(tile path, bytes or None, info)] to out (a .part file, renamed when whole) and how many tiles it has done to progress.
Nothing else: the server checks and writes the files."""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main(job_path, out_path, prog_path):
    import meshmerge
    import objlod
    with open(job_path, 'rb') as f:
        job = pickle.load(f)
    models = job['models']
    cache = {}
    out = []
    for n, ((lv, x, y), old, new, game) in enumerate(job['tiles']):
        b, got = objlod.make_tile(game, lv, (x, y), old, new, models.get, meshmerge.euler_matrix, cache)
        out.append((objlod.bto_path(job['edid'], lv, x, y), b, got))
        with open(prog_path, 'w') as f:
            f.write(str(n + 1))
    with open(out_path + '.part', 'wb') as f:
        pickle.dump(out, f, protocol=pickle.HIGHEST_PROTOCOL)
    with open(out_path + '.done', 'w') as f:
        f.write('1')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])

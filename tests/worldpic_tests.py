"""World › New world from a picture (reliefserve: picture_upload, from_picture, picture_to_world). Imported by
tests/run.py."""
import base64
import math
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app'))


def _wait(reliefserve, limit=600):
    for _ in range(int(limit * 4)):
        st = reliefserve.from_picture_job()
        if st['state'] != 'running':
            return st
        time.sleep(0.25)
    raise AssertionError('the job never finished: %s' % st)


def test_new_world_from_a_picture():
    """The page's way to a world from a height picture (the owner, 6 Dec 2026): the picture sent from the page is kept
    in pictures\\heightmaps and its value range read; Make makes the world at the size asked (cells across), the sea
    where the slider put it and the highest point as high as asked, paints it by the regions' bands, puts a town's map
    marker where it was pinned on the picture (also with the land turned a little), fits the world map: one Undo together."""
    import land_tests
    import pngio
    import relief
    import reliefserve
    with land_tests._Home() as H:
        server = H.server
        keep = relief.folder
        relief.folder = lambda: os.path.join(H.out, 'worlds')
        try:
            w, h = 128, 96                       # (a sea on the left, a hill round (90, 40))
            vals = []
            for y in range(h):
                for x in range(w):
                    d = math.hypot(x - 90, y - 40)
                    vals.append(8000 if x < 20 else int(20000 + 40000 * math.exp(-(d / 22.0) ** 2)))
            data = base64.b64encode(pngio.write_gray16(w, h, vals)).decode()
            pic = reliefserve.picture_upload({'name': 'Test Isle.png', 'data': data})
            assert pic['w'] == w and pic['h'] == h and os.path.isfile(pic['path'])
            assert abs(pic['lo'] - 8000 / 65535.0) < 0.001 and pic['hi'] > 0.9, pic
            regions = [r['key'] for r in __import__('landserve').regions()['regions']]
            steps = len(server.ED.undo)
            for turn, pin in ((0, (90, 40)), (15, (90, 40))):
                server.ED.undo, server.ED.redo = server.ED.undo[:steps], []
                body = {'path': pic['path'], 'name': 'Test Isle', 'cells': 4, 'turn': turn, 'lo': pic['lo'],
                        'hi': pic['hi'], 'sea': 15000 / 65535.0, 'top': 6000, 'depth': 1500,
                        'bands': [{'region': regions[0], 'to': 3000}, {'region': regions[-1], 'from': 3000}],
                        'grow': False, 'towns': [{'name': 'Hilltop', 'type': 'Town', 'at': list(pin)}]}
                reliefserve.from_picture(body)
                st = _wait(reliefserve)
                assert st['state'] == 'done', st
                got = st['result']
                cols, rows = got['cells']
                assert (cols, rows) == (4, 3), got['cells']
                assert abs(got['highest'] - 6000) < 120 and got['water'] == 0, got
                assert got['textures'] and got['textures'].get('keys'), got['textures']
                key = got['world']
                assert len(server.ED.undo) == steps + 1 and server.ED.undo[-1][0].startswith('New world from a picture')
                town = got['towns'][0]
                rel = relief.load(got['relief'])
                # (the pin was the hill's top: the marker stands near the highest ground of the world)
                assert rel.at(town['p'][0], town['p'][1]) > got['highest'] - 400, (town, got['highest'])
                st_town = server.ED.new[town['key']]
                assert st_town['props']['marker']['name'] == 'Hilltop'
                assert server.worldmapserve.has_map(server, key), 'the world map fitted'
            # (the picture's north-west corner is the world's: x0, y1 for an unturned picture)
            head = relief.load(got['relief']).head
            x, y = reliefserve.picture_to_world(dict(head, made=dict(head['made'], turn=0)), 0, 0)
            assert x < 0 and y > 0
        finally:
            relief.folder = keep

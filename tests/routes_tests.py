"""Every address the page asks the server for has a route that answers it (6 Dec 2026: 1.0.7 shipped Open a place's page
side, which asks /api/places/find, without the server half; the box found nothing for a mod's own world). Reads the
source only: no game, no server."""
import os
import re

APP = os.environ.get('SKYFORGE_APP') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app')


def _server_routes():
    exact, prefixes = set(), set()
    for fn in os.listdir(APP):
        if not fn.endswith('.py'):
            continue
        with open(os.path.join(APP, fn), encoding='utf-8') as f:
            src = f.read()
        for m in re.finditer(r"""['"](/api/[\w/.-]*)['"]""", src):
            r = m.group(1)
            # (u.path.startswith('/api/x/') and tables of routes ending in '/': a family of addresses)
            (prefixes if r.endswith('/') else exact).add(r)
        for m in re.finditer(r"""startswith\(\s*['"](/api/[\w/.-]*)['"]""", src):
            prefixes.add(m.group(1))
    prefixes.discard('/api/')                   # (any address at all: says nothing about a route)
    return exact, prefixes


def _page_addresses():
    out = {}
    web = os.path.join(APP, 'web')
    for fn in os.listdir(web):
        if not fn.endswith('.js'):
            continue
        with open(os.path.join(web, fn), encoding='utf-8') as f:
            src = f.read()
        for m in re.finditer(r"""['"`](/api/[\w/.-]+)""", src):
            path = m.group(1).rstrip('/')
            out.setdefault(path, set()).add(fn)
    return out


def test_every_page_address_has_a_server_route():
    exact, prefixes = _server_routes()
    missing = {}
    for path, files in _page_addresses().items():
        if path in exact or path + '/' in exact or any(path.startswith(p) or (path + '/').startswith(p) for p in prefixes):
            continue
        # (an address built in pieces, '/api/x/' + name: its fixed head must be a route family)
        if any(r.startswith(path + '/') for r in exact):
            continue
        missing[path] = sorted(files)
    assert not missing, 'the page asks for addresses no server route answers: %s' % missing


if __name__ == '__main__':
    test_every_page_address_has_a_server_route()
    print('ok')

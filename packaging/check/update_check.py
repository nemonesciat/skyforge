"""Updating over an installed Skyforge, as a user does, with no window on screen (5 Dec 2026, after the owner's update
stopped at "Could not replace ...\\python": Claude Code's links to Skyforge were running from it).

    py -3 packaging\\check\\update_check.py <old Setup.exe> <new Setup.exe> <empty scratch folder>

1. The old Setup unpacks Skyforge into the scratch folder (Setup /extract: the same step that replaces the program files
   when updating), with a settings file, a backup and cache lists in it as a user's would have.
2. A coding agent's link (app\\mcp_stdio.py run by that folder's Python, stdin kept open as Claude Code does) is started.
3. The new Setup updates over it. It must succeed, close the link, keep the user's files, and leave the new version.
Prints ALL GOOD or the problems (exit 1). Nothing outside the scratch folder is touched; no window is opened.
"""
import json
import os
import subprocess
import sys
import time

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def run_setup(exe, target):
    r = subprocess.run([exe, '/extract', target], capture_output=True, text=True, errors='replace', timeout=600,
                       creationflags=NO_WINDOW)
    return r.returncode, (r.stdout + r.stderr).strip()


def version_of(target):
    for line in open(os.path.join(target, 'app', 'version.py'), encoding='utf-8'):
        if line.startswith('VERSION'):
            return line.split('=', 1)[1].strip().strip('\'"')


def main(old, new, scratch):
    problems = []
    target = os.path.join(os.path.abspath(scratch), 'Skyforge')
    code, out = run_setup(old, target)
    if code:
        print('the old Setup could not unpack: ' + out)
        return 1
    was = version_of(target)
    # (a user's own files beside the program)
    mine = {'skyforge_settings.json': '{"page": {"skyforge-x": "1"}}', os.path.join('backups', 'Mine 2026.esp'): 'TES4',
            os.path.join('cache', 'voice-made.json'): '[]'}
    for rel, text in mine.items():
        p = os.path.join(target, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
    link = subprocess.Popen([os.path.join(target, 'python', 'python.exe'), os.path.join(target, 'app', 'mcp_stdio.py')],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            creationflags=NO_WINDOW)
    time.sleep(2)
    if link.poll() is not None:
        problems.append('the agent link did not stay running (exit %s): the check proves nothing' % link.returncode)
    code, out = run_setup(new, target)
    if code:
        problems.append('the update failed: ' + out)
    time.sleep(1)
    if link.poll() is None:
        problems.append('the agent link was left running')
        link.kill()
    now = version_of(target)
    if now == was and os.path.basename(old) != os.path.basename(new):
        problems.append('still the old version (%s)' % now)
    for rel, text in mine.items():
        p = os.path.join(target, rel)
        if not os.path.isfile(p) or open(p, encoding='utf-8').read() != text:
            problems.append('the user\'s %s was not kept' % rel)
    print('updated %s -> %s' % (was, now))
    if problems:
        print('PROBLEMS:\n  ' + '\n  '.join(problems))
        return 1
    print('ALL GOOD')
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:4]))

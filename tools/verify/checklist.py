#!/usr/bin/env python3
"""Which of tools/verify/checklist.toml's items a change has to answer.

    python3 tools/verify/checklist.py                 the working tree against HEAD
    python3 tools/verify/checklist.py --commit SHA    what that commit had to answer
    python3 tools/verify/checklist.py --run           and run the items that have a command

The list is read as HEAD has it, so a change cannot quiet the items its own diff
fires (a change to the list counts from the commit after it). check.py calls
matching() and run(); the tests call parse() and fire() on made-up diffs and on
the commits where each item's incident was seen.

A file named like one that holds a key, the PIN or the pairing (SECRET_NAMES) is
in a change by its name alone: this program never opens it, and git is asked for
none of its lines. git itself may still look at a tracked or a staged one, or read
it, to tell whether it changed; it hands back the name alone. rules.py stops a
change that has one, by that name. A new link is taken as git takes one, by the
name it points at, so a link of another name never opens such a file either; and a
name is kept byte for byte as the file system has it, so one that is not UTF-8 is
still left out of what git is asked for.

A file git keeps out of a release (marked export-ignore: released.py beside this file) fires
only the items that say `anywhere = true`: those guard what must never be in git at all (a
key, the PIN), where the others ask about what a release holds. changes() still has such a
file, lines and all, for those items and for rules.py.
"""
import fnmatch
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

# Where a file of the app is in a tree laid out either way (layout.py beside this file): an item's
# paths (and skips) match a changed file under any name it has had or came to have, so an item
# written with the names of before the app's code had folders fires for the files where they are
# now, and the reverse (an item's incident is a commit of its own time). NEVER is matched by the
# exact name alone.
_SPEC = importlib.util.spec_from_file_location('verify_layout', Path(__file__).resolve().with_name('layout.py'))
app_files = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(app_files)
# Which files git keeps out of a release (released.py beside this file).
_SPEC = importlib.util.spec_from_file_location('verify_released', Path(__file__).resolve().with_name('released.py'))
released = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(released)

HERE = 'tools/verify/checklist.toml'
NEVER = (HERE, 'ledlab/vendor/*', 'ledlab/page/vendor/*', 'orchestratorgb/page/vendor/*',
         'THANKS.md')     # text that names the triggers itself (by its exact name: never another's)
# The files the beat's key, a player's key, the PIN and the pairing are kept in (ledlab/pair.py,
# ledlab/role.py). A model should never be able to read them.
SECRET_NAMES = re.compile(r'(^|/)(beat\.key|beat-pin|beat-pairing\.json|role\.json)$|(^|/)players/[^/]+\.key$')


def secret(path):
    """Whether `path` is named like a file that holds a key, the PIN or the pairing."""
    return bool(SECRET_NAMES.search(path))


def _git(root, *args):
    return subprocess.run(['git', '-C', str(root), *args], capture_output=True, check=True).stdout


def _names(output):
    """git's -z list of names, each byte for byte as the file system has it (os.fsdecode:
    a byte that is not UTF-8 goes back to git as the same byte, never as a stand-in that
    names another file; a key's file named players/\\xff.key sent to git as
    players/\\ufffd.key would leave nothing out)."""
    return [os.fsdecode(name) for name in output.split(b'\0') if name]


def _secret_names(output):
    """The paths named like a key's or the PIN's file among git's -z list of names."""
    return sorted({path for path in _names(output) if secret(path)})


def _new_lines(file):
    """A new file's lines as git would add them: a link's one line is the name it points
    at, and what it points at is never opened (else a link named notes.txt to a key's
    file is read through); a file that cannot be read as text has none."""
    try:
        if file.is_symlink():
            return [os.readlink(file)]
        return file.read_text().splitlines()
    except (OSError, UnicodeDecodeError):
        return []


def _left_out(paths):
    """Pathspecs for git: everything, but for each of `paths` by its exact name."""
    return ['--', '.', *(f':(exclude,literal){path}' for path in paths)]


def _by_name(change, paths):
    """`paths` put in a change with no lines: there by their names alone."""
    for path in paths:
        change[path] = {'added': [], 'removed': [], 'at': []}
    return change


def kept_out(root, paths, source=None):
    """Those of `paths` git keeps out of a release (released.kept_out: by the marks that are
    staged and, for a new file, the working tree's; or by the commit `source`). A file named
    like a key's or the PIN's is never asked about, so it is never one of them: its name
    stops a change wherever it lies."""
    return released.kept_out(root, [path for path in paths if not secret(path)], source)


def load(root, base='HEAD'):
    """The items, and where they were read from ('HEAD' or 'tree')."""
    try:
        text, source = _git(root, 'show', f'{base}:{HERE}').decode(), base
    except subprocess.CalledProcessError:
        text, source = (Path(root) / HERE).read_text(), 'tree'
    items = tomllib.loads(text).get('item', [])
    for item in items:
        for key in ('paths', 'added', 'removed', 'skip', 'seen'):
            item.setdefault(key, [])
        item.setdefault('run', None)
        item.setdefault('anywhere', False)
    return items, source


def parse(diff):
    """{path: {'added': [lines], 'removed': [lines], 'at': [line numbers of the added]}}
    from a unified diff's text."""
    out = {}
    path = None
    number = 0
    for row in diff.splitlines():
        if row.startswith('diff --git '):
            parts = row.split(' b/', 1)
            path = parts[1] if len(parts) == 2 else None
            if path is not None:
                out.setdefault(path, {'added': [], 'removed': [], 'at': []})
            continue
        if path is None or row.startswith(('+++ ', '--- ')):
            continue
        if row.startswith('@@'):
            hunk = re.match(r'@@ -\d+(?:,\d+)? \+(\d+)', row)
            number = int(hunk.group(1)) if hunk else 0
        elif row.startswith('+'):
            out[path]['added'].append(row[1:])
            out[path]['at'].append(number)
            number += 1
        elif row.startswith('-'):
            out[path]['removed'].append(row[1:])
        elif row.startswith(' '):
            number += 1
    return out


def changes(root, base='HEAD'):
    """What the working tree changes against `base`: tracked files' diff, and every
    new file not ignored, whole, as added lines. A file named like a key's or the
    PIN's (secret()) is there by its name alone: its name is looked at first, it is
    never opened here, and git is asked for none of its lines (git may look at a
    tracked one, or read it, to tell whether it changed). A new link's line is the name
    it points at, as git has it."""
    hidden = _secret_names(_git(root, 'diff', base, '--name-only', '--no-renames', '-z'))
    diff = _git(root, 'diff', base, '--no-color', '--no-ext-diff', '-U0', *_left_out(hidden))
    out = _by_name(parse(diff.decode('utf-8', 'replace')), hidden)
    for path in _names(_git(root, 'ls-files', '--others', '--exclude-standard', '-z')):
        if secret(path):
            _by_name(out, [path])
            continue
        lines = _new_lines(Path(root) / path)
        out[path] = {'added': lines, 'removed': [], 'at': list(range(1, len(lines) + 1))}
    return out


def changes_of_commit(root, sha):
    """What the commit changed, as changes() says it: a file named like a key's or the
    PIN's by its name alone."""
    hidden = _secret_names(_git(root, 'show', '--format=', '--name-only', '--no-renames', '-z', sha))
    diff = _git(root, 'show', '--format=', '--no-color', '--no-ext-diff', '-U0', sha, *_left_out(hidden))
    return _by_name(parse(diff.decode('utf-8', 'replace')), hidden)


def _matches(path, globs):
    return any(fnmatch.fnmatchcase(path, glob) for glob in globs)


def _named(path, globs):
    """Whether a changed file matches an item's paths under any name it has had or came to have."""
    return any(_matches(name, globs) for name in app_files.names(path))


def fire(items, change, passed=()):
    """The items a change fires, each with `because`: the files that fired it. `passed` are
    the change's files that git keeps out of a release (kept_out): only an item that says
    `anywhere` is fired by one of those."""
    fired = []
    for item in items:
        files = [p for p in change if not _matches(p, NEVER) and not _named(p, item['skip'])
                 and (item.get('anywhere') or p not in passed)]
        if item['paths']:
            files = [p for p in files if _named(p, item['paths'])]
        if not files:
            continue
        because = files
        if item['added'] or item['removed']:
            added = [re.compile(x) for x in item['added']]
            removed = [re.compile(x) for x in item['removed']]
            because = [p for p in files
                       if any(rx.search(line) for rx in added for line in change[p]['added'])
                       or any(rx.search(line) for rx in removed for line in change[p]['removed'])]
            if not because:
                continue
        fired.append({**item, 'because': because})
    return fired


def matching(root, base='HEAD'):
    items, _ = load(root, base)
    change = changes(root, base)
    return [{'id': i['id'], 'check': i['check'], 'why': i['why'], 'run': i['run'], 'because': i['because']}
            for i in fire(items, change, kept_out(root, change))]


def run(item, root, timeout=900):
    if not item.get('run'):
        return {'ok': True, 'output': ''}
    try:
        done = subprocess.run(item['run'], shell=True, cwd=root, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'output': f'timed out after {timeout} s'}
    return {'ok': done.returncode == 0, 'output': (done.stdout + done.stderr)[-4000:]}


def main(argv):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--commit', help='what this commit had to answer')
    parser.add_argument('--run', action='store_true', help="run the items' commands")
    args = parser.parse_args(argv)
    root = Path(_git(Path.cwd(), 'rev-parse', '--show-toplevel').decode().strip())
    items, source = load(root, f'{args.commit}^' if args.commit else 'HEAD')
    change = changes_of_commit(root, args.commit) if args.commit else changes(root)
    fired = fire(items, change, kept_out(root, change, args.commit))     # a commit by the marks it has
    print(f'{len(fired)} of {len(items)} items fire (the list as {source} has it):')
    failed = 0
    for item in fired:
        files = ', '.join(item['because'][:3]) + (' ...' if len(item['because']) > 3 else '')
        print(f"\n- {item['id']} ({files})\n  {item['check']}\n  why: {item['why']}")
        if args.run and item['run']:
            result = run(item, root)
            failed += not result['ok']
            print(f"  run: {item['run']} -> {'holds' if result['ok'] else 'FAILED'}")
            if not result['ok']:
                print('  ' + result['output'].strip().replace('\n', '\n  '))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

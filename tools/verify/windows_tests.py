#!/usr/bin/env python3
"""The Python tests that are known to hold on Windows, run the way a Windows PC runs them.

    python tools/verify/windows_tests.py            run them; exit 0 only when every one passed
    python tools/verify/windows_tests.py --list     say what would run and what is left out, and run nothing

check.py runs on Linux: its sandbox is Linux's, and its tests say so. A Windows
PC runs `python -m unittest discover -s tests` instead, in one Python, with no
Node.js, and much of that fails there for want of things only Linux has
(docs/windows/setup.md, docs/windows/keeper.md). This runs the same way, every
tests/test_*.py but the files windows.toml leaves out, each with its reason there: the
files the last whole run on Windows found a fault in, the one that fails there now and
then, and each file added since, which nobody has run on Windows.

So a run of this is green when what was seen to pass on Windows still passes, and a file
that is new to the tests runs here from its first day unless it is put on the list with
a reason. The test files are found afresh each time; a file on the list that is no
longer there stops the run, so the list cannot go stale unseen. As in that run, a test
that asks for Node.js finds none: a folder that holds one is taken off the path first.

The node tests (tests/test_*.mjs) are not run: nobody has run one on Windows."""
import os
from pathlib import Path
import sys
import tomllib
import unittest

HERE = Path(__file__).resolve().parent
LIST = 'tools/verify/windows.toml'
KINDS = {'fails': 'found a fault in on Windows', 'now-and-then': 'fails there now and then',
         'not-run': 'added since, run by nobody on Windows'}


class Stale(Exception):
    """The list does not fit the tests as they are."""


def left_out(root):
    """{file: (kind, why)} from windows.toml, and the day of the run it is taken from. Stale
    when an entry is not whole or names a file that is not there."""
    with open(Path(root) / LIST, 'rb') as text:
        told = tomllib.load(text)
    out = {}
    for entry in told.get('left_out', []):
        file, kind, why = entry.get('file', ''), entry.get('kind', ''), entry.get('why', '').strip()
        if kind not in KINDS or not why:
            raise Stale(f'{LIST}: the entry for {file or "a file with no name"} needs a kind ({", ".join(KINDS)}) and a why')
        if file in out:
            raise Stale(f'{LIST}: {file} is there twice')
        if not (Path(root) / file).is_file() or not Path(file).match('tests/test_*.py'):
            raise Stale(f'{LIST}: {file} is not a test file of this tree any more: take its entry out')
        out[file] = (kind, why)
    return out, told.get('seen', '')


def chosen(root):
    """(the test files to run, {file: (kind, why)} left out, the day), found afresh."""
    out, seen = left_out(root)
    every = sorted(f'tests/{path.name}' for path in (Path(root) / 'tests').glob('test_*.py'))
    return [file for file in every if file not in out], out, seen


def without_node(path):
    """The path with every folder that holds a Node.js taken off it."""
    return os.pathsep.join(folder for folder in path.split(os.pathsep)
                           if not any(os.path.isfile(os.path.join(folder, name)) for name in ('node', 'node.exe')))


def tell(run, out, seen, say=print):
    say(f'{len(run)} test files run; {len(out)} are left out ({LIST}, from the run on Windows of {seen}):')
    for kind, words in KINDS.items():
        files = [file for file, (its, _) in out.items() if its == kind]
        if files:
            say(f'  {len(files)} {words}:')
            for file in files:
                say(f'    {file}: {out[file][1]}')
    say('  and every node test (tests/test_*.mjs): nobody has run one on Windows')


def main(argv=None, root=None):
    argv = sys.argv[1:] if argv is None else argv
    root = Path(root) if root else HERE.parents[1]
    try:
        run, out, seen = chosen(root)
    except (Stale, OSError, tomllib.TOMLDecodeError) as why:
        print(f'Nothing was run: {why}', file=sys.stderr)
        return 2
    if '--list' in argv:
        tell(run, out, seen)
        for file in run:
            print(file)
        return 0
    # as `python -m unittest discover -s tests` loads them: tests/ first on the path, the checkout
    # next, the checkout as the working folder, each file a module by its own name
    os.chdir(root)
    sys.path[:0] = [str(root / 'tests'), str(root)]
    os.environ['PATH'] = without_node(os.environ.get('PATH', ''))
    loader = unittest.TestLoader()
    suite = unittest.TestSuite(loader.loadTestsFromName(Path(file).stem) for file in run)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print()
    tell(run, out, seen)
    if result.testsRun == 0:
        print('No test ran: that is never a pass.', file=sys.stderr)
        return 1
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())

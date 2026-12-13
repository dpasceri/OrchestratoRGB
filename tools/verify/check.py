#!/usr/bin/env python3
"""The one command for the cheap checks, run before every commit.

    python3 tools/verify/check.py [--jobs N] [--json PATH] [--no-stamp] [--here] [--root PATH]
                                  [--pc-tests DIR | --no-pc-tests]

In order, cheapest first:

1. What changed against HEAD: modified, added (staged or not), deleted, and new
   files that git does not ignore.
2. Every changed .py compiles; every changed .js, .mjs and .cjs parses (the
   viewer's .js files as the ES modules they are). Nothing is written.
3. The project's rules on the added lines (rules.py), every path, command and test a
   changed doc names (docclaims.py), and the checklist items the change fires
   (checklist.py): an item with a command is run, the others are questions for
   whoever commits. A module that is not there yet is skipped, saying so. A changed
   file git keeps out of a release (released.py) is passed over by all three, but for
   what must never be in git at all (a name like a key's or the PIN's, a private key
   block), and the summary says how many were.
4. The whole test suite, every time: each tests/test_*.py in a Python of its own
   and each tests/test_*.mjs under node --test, many at once, every one in the
   sandbox (tools/verify/sandbox: a PC of its own, so no test touches the real one).
   A file in which no test ran is broken, never a pass. A node file with no test() and
   no describe() in it is a script, which node:test runs whole as one test.
   Beside them, the PC's own tests: what is true of one PC is tested on that PC and never
   kept in the repository (AGENTS.md, "What goes in the repository, and what stays on the PC"). They are the test files in `tests` in
   the PC's own folder (sandbox.own_tests(): ~/.local/state/rgb/tests on Linux), or in
   --pc-tests DIR; they run in the same sandbox, in a checkout of their own
   (sandbox.Run.mirror_of), and are counted apart. A PC with none runs the repository's
   alone, and so does --no-pc-tests.
5. A plain summary (and --json PATH, the same for a machine), then a stamp of
   exactly what it saw (stamp.py), unless --no-stamp. Exit 0 only when all passed.

The checks cannot grade themselves: unless --here, this file runs HEAD's own copy
of tools/verify (git archive HEAD tools/verify, into a temporary folder) against
the working tree, so a change to the checks is judged by the checks as HEAD has
them. While HEAD has no tools/verify/check.py, the working tree's copy runs and
the summary says so. The summary always says which judge ran.

--jobs is how many test files run at once (half this PC's processors unless given).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import warnings

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import sandbox  # noqa: E402

UNIT = HERE / 'sandbox' / 'unit.py'
REPORT = HERE / 'sandbox' / 'report.mjs'
TIMEOUT_S = 900                 # a test file still running after this is stopped and counted as failed
SPLIT_S = 20.0                  # a Python test file slower than this last time runs in parts ...
PART_S = 12.0                   # ... of about this many seconds each,
CLASS_S = 30.0                  # its classes whole, but for one that alone takes longer than this
TIMINGS = 'timings.json'        # in the caches: what the last runs measured, for the plan
SLOWEST = 10
OWN = "the PC's own "            # how a PC's own test file is named in the summary, before its path


def git(root, *args, check=True):
    done = subprocess.run(['git', '-C', str(root), *args], capture_output=True)
    if check and done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def say(text=''):
    print(text, flush=True)


# -- 1. what changed ---------------------------------------------------------------

def changes(root):
    """{'modified': [...], 'added': [...], 'deleted': [...], 'untracked': [...]}: the
    working tree against HEAD, new files that git ignores left out."""
    out = {'modified': [], 'added': [], 'deleted': [], 'untracked': []}
    raw = git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--no-renames')
    for entry in raw.split(b'\0'):
        if len(entry) < 4:
            continue
        x, y, path = chr(entry[0]), chr(entry[1]), entry[3:].decode('utf-8', 'surrogateescape')
        if x == '?' and y == '?':
            out['untracked'].append(path)
        elif x == 'A' and y == 'D':
            continue                        # added and taken away again: not in HEAD, not in the tree
        elif x == 'A':
            out['added'].append(path)
        elif 'D' in (x, y):
            out['deleted'].append(path)
        else:
            out['modified'].append(path)
    for paths in out.values():
        paths.sort()
    return out


def present(change):
    return sorted(change['modified'] + change['added'] + change['untracked'])


# -- 2. it parses ------------------------------------------------------------------

def parse_python(root, path):
    """[problem]: SyntaxError and the like; SyntaxWarnings come back as notes."""
    try:
        source = (root / path).read_bytes()
    except OSError as error:
        return [f'{path}: cannot be read: {error}'], []
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        try:
            compile(source, str(path), 'exec', dont_inherit=True)
        except SyntaxError as error:
            return [f'{path}:{error.lineno}: {error.msg}'], []
        except (ValueError, TypeError) as error:
            return [f'{path}: {error}'], []
    notes = [f'{path}:{w.lineno}: {w.category.__name__}: {w.message}' for w in caught
             if issubclass(w.category, SyntaxWarning)]
    return [], notes


def parse_js(root, path):
    """node's own syntax check. A .js here is an ES module (the viewer loads every one
    with type="module"), so it is read as one: plain `node --check` would read it as an
    old-style script and let pass what a module forbids (with, 010, and more)."""
    node = shutil.which('node')
    if node is None:
        return [f'{path}: no node on this machine to check it with']
    env = {'PATH': os.environ.get('PATH', os.defpath)}
    try:
        if path.endswith('.js'):
            with open(root / path, 'rb') as source:
                done = subprocess.run([node, '--input-type=module', '--check'], stdin=source,
                                      capture_output=True, env=env, timeout=60)
        else:
            done = subprocess.run([node, '--check', str(root / path)], capture_output=True, env=env, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        return [f'{path}: {error}']
    if done.returncode == 0:
        return []
    text = done.stderr.decode(errors='replace')
    found = re.search(r'^(\w*Error: .*)$', text, re.M)
    line = re.search(r'^(?:\[stdin\]|[^\n]*?):(\d+)\s*$', text, re.M)
    where = f'{path}:{line.group(1)}' if line else path
    return [f"{where}: {found.group(1) if found else (text.strip().splitlines() or ['it does not parse'])[-1]}"]


def parse_all(root, paths, jobs):
    python = [p for p in paths if p.endswith('.py')]
    scripts = [p for p in paths if p.endswith(('.js', '.mjs', '.cjs'))]
    problems, notes = [], []
    for path in python:
        bad, said = parse_python(root, path)
        problems += bad
        notes += said
    with ThreadPoolExecutor(max_workers=max(1, min(jobs, 8))) as pool:
        for bad in pool.map(lambda p: parse_js(root, p), scripts):
            problems += bad
    return {'python': len(python), 'scripts': len(scripts), 'problems': problems, 'notes': notes}


# -- 3. the rules, the docs' claims and the checklist ---------------------------------

def load(name):
    """The module tools/verify/<name>.py of this copy of the checks, or None when it
    is not there yet. One that is there and does not load is an error, not a skip."""
    if not (HERE / f'{name}.py').is_file():
        return None
    return importlib.import_module(name)


def passed_over(root, change, out):
    """The changed files git keeps out of a release (released.py), which the docs' claims
    pass over and the rules and the checklist read for a key alone: said in the summary, so
    that no check is quiet about what it did not judge."""
    module = load('checklist')
    paths = sorted(set(present(change)) | set(change['deleted']))
    if module is None or not paths:
        return []
    passed = sorted(module.kept_out(root, paths))           # never one named like a key's: that name stops the change
    if passed:
        shown = ', '.join(passed[:3]) + (' ...' if len(passed) > 3 else '')
        out['notes'].append(f'{len(passed)} changed file(s) are kept out of a release by git (export-ignore): they were '
                            f"read for a key alone, and the docs' claims passed them over ({shown}). A push or a clone "
                            'still carries them')
    return passed


def run_rules(root, change, out):
    module = load('rules')
    if module is None:
        out['notes'].append('rules.py is not there yet: the owner\'s rules were not checked')
        return []
    paths = sorted(set(present(change)) | set(change['deleted']))
    found = module.check(root, paths) if paths else []
    return found


def run_docclaims(root, change, out):
    module = load('docclaims')
    docs = [p for p in present(change) if p.endswith('.md')]
    if module is None:
        out['notes'].append('docclaims.py is not there yet: what the docs name was not checked')
        return []
    if not docs:
        return []
    return module.check(root, docs)


def run_checklist(root, out):
    module = load('checklist')
    if module is None:
        out['notes'].append('checklist.py is not there yet: no checklist items were asked')
        return [], []
    ran, questions = [], []
    for item in module.matching(root):
        if item.get('run'):
            began = time.monotonic()
            result = module.run(item, root)
            ran.append({**item, 'ok': bool(result.get('ok')), 'output': result.get('output', ''),
                        'seconds': round(time.monotonic() - began, 1)})
        else:
            questions.append(item)
    return ran, questions


# -- 4. the suite --------------------------------------------------------------------

class Job:
    """One test process: a test file, or one part of a slow one."""

    def __init__(self, path, part=(0, 1), only=None, without=None, expect=0.0, own=None):
        self.path = path                                    # 'tests/test_x.py'
        self.own = own                                      # a PC's own test: the checkout it runs in (mirror_of)
        self.kind = 'python' if path.endswith('.py') else 'node'
        self.name = Path(path).stem
        self.part, self.only, self.without, self.expect = part, only, without, expect
        self.seconds = 0.0
        self.tests = []                                     # [{'id', 'outcome', 'seconds', 'details'}]
        self.classes = {}                                   # {class id: seconds}, from a Python file
        self.stops = []
        self.crash = None
        self.output = ''

    @property
    def key(self):
        """How the file is known in the summary and in the times kept: a PC's own is said so."""
        return OWN + self.path if self.own else self.path

    @property
    def label(self):
        return self.key if self.part[1] == 1 else f'{self.key} (part {self.part[0] + 1} of {self.part[1]})'


def discover(root):
    """Every test file, found afresh each time: no list is kept by hand. A file of tests is
    named test_*; the others in tests/ (props.mjs, build_work.mjs) are what the tests use."""
    tests = root / 'tests'
    return sorted(str(p.relative_to(root)) for p in tests.glob('test_*.py')) + \
        sorted(str(p.relative_to(root)) for p in tests.glob('test_*.mjs'))


def discover_own(folder):
    """A PC's own test files, as they will lie in the checkout they run in (tests/...): found
    in the PC's folder itself, for the checkout made for them links every test of the
    repository's beside them."""
    folder = Path(folder)
    return sorted(f'tests/{p.name}' for p in folder.glob('test_*.py')) + \
        sorted(f'tests/{p.name}' for p in folder.glob('test_*.mjs'))


def timings(run):
    """What the last runs measured, by test file: its seconds, each class's (from the end
    of the test before it to the end of its last) and each test's."""
    try:
        known = json.loads((run.caches / TIMINGS).read_text())
    except (OSError, ValueError):
        known = {}
    if known.get('version') != 2 or not all(isinstance(known.get(k), dict) for k in ('files', 'classes', 'tests')):
        known = {'version': 2, 'files': {}, 'classes': {}, 'tests': {}}
    return known


def class_of(test_id):
    return test_id.rsplit('.', 1)[0]


def pieces(classes, tests):
    """What a file can be split into, as (seconds, [test ids]): each class whole, for its
    tests may share what the first of them makes (a fixture, a cache) and would each make
    it again apart; but a class that alone takes more than CLASS_S cut into runs of its
    tests, in the order they run (the loader's: by name), of about PART_S each."""
    owned = {}
    for test_id in sorted(tests):
        owned.setdefault(class_of(test_id), []).append(test_id)
    out = []
    for owner, ids in owned.items():
        seconds = classes.get(owner)
        if not isinstance(seconds, (int, float)):
            seconds = sum(tests[t] for t in ids)
        if seconds <= CLASS_S or len(ids) == 1:
            out.append((seconds, ids))
            continue
        piece, spent = [], 0.0
        for test_id in ids:
            if piece and spent + tests[test_id] > PART_S:
                out.append((spent, piece))
                piece, spent = [], 0.0
            piece.append(test_id)
            spent += tests[test_id]
        out.append((spent, piece))
    return out


def plan(run, root, paths, jobs, own=None):
    """The test processes, slowest first. A Python file whose tests took more than
    SPLIT_S last time runs in parts of about PART_S each, as many as run at once, its
    pieces (pieces()) balanced on those times: the processor's work is about the same,
    the wait is not. The first part runs every test the others do not name, so a test
    new since the last run is never left out."""
    known = timings(run)
    out = []
    for path in paths:
        key = OWN + path if own else path
        tests = {t: s for t, s in (known['tests'].get(key) or {}).items() if isinstance(s, (int, float))}
        classes = known['classes'].get(key) or {}
        units = pieces(classes, tests) if path.endswith('.py') else []
        total = sum(seconds for seconds, _ in units)
        count = min(jobs, len(units), math.ceil(total / PART_S)) if total > SPLIT_S else 1
        if count > 1:
            parts, loads = [[] for _ in range(count)], [0.0] * count
            for seconds, ids in sorted(units, key=lambda unit: (-unit[0], unit[1][0])):
                least = loads.index(min(loads))
                parts[least] += ids
                loads[least] += seconds
            out.append(Job(path, (0, count), without=sorted(t for part in parts[1:] for t in part), expect=loads[0],
                           own=own))
            out += [Job(path, (k, count), only=sorted(parts[k]), expect=loads[k], own=own) for k in range(1, count)]
            continue
        guess = known['files'].get(key)
        if not isinstance(guess, (int, float)):
            try:
                guess = ((own or root) / path).stat().st_size / 20000.0
            except OSError:
                guess = 0.0
        out.append(Job(path, expect=guess, own=own))
    return sorted(out, key=lambda job: (-job.expect, job.path, job.part))


def remember(run, files):
    """Keep this run's times for the next one's plan (outside the tree, in the caches)."""
    known = timings(run)
    for path, parts in files.items():
        known['files'][path] = round(sum(job.seconds for job in parts), 2)
        if path.endswith('.py'):
            known['tests'][path] = {t['id']: t['seconds'] for job in parts for t in job.tests}
            classes = {}
            for job in parts:
                for owner, seconds in job.classes.items():
                    classes[owner] = round(classes.get(owner, 0.0) + seconds, 3)
            known['classes'][path] = classes
    try:
        temporary = run.caches / (TIMINGS + '.part')
        temporary.write_text(json.dumps(known, sort_keys=True))
        os.replace(temporary, run.caches / TIMINGS)
    except OSError:
        pass


FULL = ('No space left on device', 'Disk quota exceeded')


def _full(text):
    """Why a test process could not write, when the temporary folder is full."""
    for words in FULL:
        if words in text:
            return (f' (the temporary folder {tempfile.gettempdir()} is full: "{words}"; free some of it, '
                    'or give the check another with TMPDIR)')
    return ''


def run_job(job, root, run, timeout, stopping):
    root = job.own or root                  # a PC's own test runs in the checkout made for it
    try:
        folder = run.folders(job.name)
        # node's guard knows the test file by this name: a PC's own lies outside the checkout
        env = run.environment(folder, {'RGB_SANDBOX_NAME': str(root / job.path) if job.own else job.path})
        result_file = folder / 'result.json'
        report_file = folder / 'report.jsonl'
        if job.kind == 'python':
            argv = [sys.executable, str(UNIT), str(root), job.name, str(result_file), '--hang', str(max(30, timeout - 20))]
            if job.only is not None or job.without is not None:
                listed = folder / 'tests.json'
                listed.write_text(json.dumps(job.only if job.only is not None else job.without))
                argv += ['--only' if job.only is not None else '--without', str(listed)]
        else:
            argv = ['node', '--test', f'--test-reporter={REPORT.as_uri()}', f'--test-reporter-destination={report_file}',
                    str(root / job.path)]
    except OSError as error:
        job.crash = f'its folders could not be made: {error}' + _full(str(error))
        return job
    began = time.monotonic()
    output = folder / 'output.txt'
    try:
        with open(output, 'wb') as sink:
            process = subprocess.Popen(run.command(argv, folder), cwd=root, env=env, stdin=subprocess.DEVNULL,
                                       stdout=sink, stderr=subprocess.STDOUT, start_new_session=True)
            stopping.add(process)
            try:
                code = process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                _kill(process)
                code = None
            finally:
                stopping.discard(process)
            # what the file started and left running is stopped before its log is read: it is
            # counted now or never (its folder, the log among it, goes next)
            left = code is not None and sandbox.left_running(process)
        job.seconds = round(time.monotonic() - began, 2)
        job.output = output.read_text(errors='replace')
        job.stops = run.stops(folder)
        if job.kind == 'python':
            try:
                report = json.loads(result_file.read_text())
                job.tests, job.classes = report['tests'], report.get('classes') or {}
            except (OSError, ValueError, KeyError):
                job.tests = []
        else:
            job.tests = sandbox.node_rows(report_file) or []
        if code is None:
            job.crash = f'still running after {timeout} s: stopped (the stacks of its threads are in its output)'
        elif code == sandbox.PRIVATE_FAILED:
            job.crash = 'the sandbox could not be made for it: ' + job.output.strip()[-300:]
        elif job.kind == 'python' and not result_file.exists():
            job.crash = f'it ended (exit code {code}) before its tests were counted' + _full(job.output)
        elif code != 0 and not any(t['outcome'] in ('fail', 'error', 'xpass') for t in job.tests):
            job.crash = f'it ended with exit code {code} and no test failure to show for it' + _full(job.output)
        if left and job.crash is None:
            job.crash = sandbox.LEFT_RUNNING
        if job.part[1] == 1 and ran_nothing([job]):
            job.crash = sandbox.NO_TESTS
    except OSError as error:
        job.crash = f'it could not be run: {error}' + _full(str(error))
    finally:
        run.done(folder)
    return job


def _kill(process):
    sandbox.stop_group(process)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass


class Stopping(set):
    """The test processes running now, to be stopped whole if the check is."""

    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()
        self.closed = False

    def add(self, item):
        with self.lock:
            super().add(item)
            if self.closed:                     # started just as the check was stopped
                sandbox.stop_group(item)

    def discard(self, item):
        with self.lock:
            super().discard(item)

    def stop_all(self):
        with self.lock:
            self.closed = True
            for process in list(self):
                sandbox.stop_group(process)


def run_suite(root, run, jobs, timeout, progress=True, own=None, own_folder=None):
    """{path: [its jobs]} and the seconds the whole took. With `own` (the checkout a PC's own
    tests run in, Run.mirror_of) and `own_folder` (where they lie), the PC's own tests run in
    the same pool, each known as OWN + its path."""
    planned = plan(run, root, discover(root), jobs)
    if own is not None:
        planned = sorted(planned + plan(run, root, discover_own(own_folder), jobs, own=own),
                         key=lambda job: (-job.expect, job.key, job.part))
    stopping = Stopping()
    began = time.monotonic()
    count = [0]
    lock = threading.Lock()

    def one(job):
        run_job(job, root, run, timeout, stopping)
        with lock:
            count[0] += 1
            bad = failed(job)
            if progress and (bad or count[0] % 10 == 0 or count[0] == len(planned)):
                say(f"  [{count[0]:3d}/{len(planned)}] {'FAILED ' if bad else ''}{job.label} ({job.seconds:.1f} s)")
        return job

    pool = ThreadPoolExecutor(max_workers=jobs)
    try:
        done = list(pool.map(one, planned))
    except BaseException:                       # Ctrl-C: the waiting files never start, the running ones are stopped
        pool.shutdown(wait=False, cancel_futures=True)
        stopping.stop_all()
        raise
    pool.shutdown()
    seconds = time.monotonic() - began
    files = {}
    for job in sorted(done, key=lambda j: (j.key, j.part)):
        files.setdefault(job.key, []).append(job)
    no_test_ran(files)
    remember(run, files)
    return files, seconds


def failed(job):
    return bool(job.crash or job.stops or any(t['outcome'] in ('fail', 'error', 'xpass') for t in job.tests))


def ran_nothing(parts):
    """True when no test ran in a file (all its parts), and nothing else went wrong in it to
    say so first. Such a file shows nothing: a class that is not a unittest.TestCase is a
    pass with nothing tested. In node it is a file whose describe()
    groups hold no test: one with neither is a script, one test (sandbox.node_rows)."""
    return not any(job.tests or job.crash or job.stops for job in parts)


def no_test_ran(files):
    """Each file of {path: [its jobs]} in which no test ran is broken. run_job says so of a
    file run whole; this of one run in parts, where a part alone may hold none of its tests
    (the tests the last run timed may have gone since)."""
    for parts in files.values():
        if ran_nothing(parts):
            parts[0].crash = sandbox.NO_TESTS
    return files


# -- 5. the summary --------------------------------------------------------------------

MARKS = {'skip': 'skip', 'todo': 'todo', 'xfail': 'expected to fail'}      # a test's outcome: how it is named


def counts(files, kind):
    """What the tests of one language did: passed, failed, skipped (todos with them) and
    expected to fail. A test that did not run, or is known to fail, never counts as passed."""
    tests = [t for path, parts in files.items() for job in parts if job.kind == kind for t in job.tests]
    bad = sum(1 for t in tests if t['outcome'] in ('fail', 'error', 'xpass'))
    skipped = sum(1 for t in tests if t['outcome'] in ('skip', 'todo'))
    expected = sum(1 for t in tests if t['outcome'] == 'xfail')
    return {'files': sum(1 for parts in files.values() if parts[0].kind == kind), 'tests': len(tests), 'failed': bad,
            'skipped': skipped, 'expected': expected, 'passed': len(tests) - bad - skipped - expected}


def short(detail, path):
    """The test file's line where it failed and the first lines of what was raised."""
    text = detail.get('text') or ''
    lines = text.rstrip().splitlines()
    where = None
    base = os.path.basename(path)
    for k, row in enumerate(lines):
        frame = re.match(r'\s*File "([^"]+)", line (\d+), in (.+)', row)
        if frame and os.path.basename(frame.group(1)) == base:
            code = lines[k + 1].strip() if k + 1 < len(lines) and not lines[k + 1].lstrip().startswith('File ') else ''
            where = f'{path}:{frame.group(2)}' + (f': {code}' if code else '')
        js = re.search(r'\(?(file://)?(/[^\s()]+?/' + re.escape(base) + r'):(\d+):\d+\)?', row)
        if js and where is None:
            where = f'{path}:{js.group(3)}'
    raised = []
    if 'Traceback (most recent call last)' in text:
        tail = []
        for row in reversed(lines):
            if row.startswith(('  File ', '    ')) or row.startswith('Traceback'):
                break
            tail.append(row)
        raised = list(reversed(tail))
    else:
        raised = [row for row in lines if not re.match(r'\s+at ', row)]
    raised = [r for r in raised if r.strip()][:8]
    return where, raised


def fmt(n):
    return f'{n:,}'


def summarise(result):
    """The plain summary, as lines."""
    out = []
    add = out.append
    add(f"judge: {result['judge']}")
    add(f"sandbox: {result['sandbox']}; {result['jobs']} test files at once")
    ch = result['changes']
    add(f"changed against HEAD: {len(ch['modified'])} modified, {len(ch['added'])} added, "
        f"{len(ch['deleted'])} deleted, {len(ch['untracked'])} new and not ignored")
    for label, key in (('M', 'modified'), ('A', 'added'), ('D', 'deleted'), ('?', 'untracked')):
        for path in ch[key][:40]:
            add(f'  {label} {path}')
    parsed = result['parse']
    if parsed['python'] or parsed['scripts']:
        verdict = 'all parse' if not parsed['problems'] else f"{len(parsed['problems'])} do not"
        add(f"parse: {parsed['python']} .py and {parsed['scripts']} .js/.mjs/.cjs changed: {verdict}")
        for problem in parsed['problems']:
            add(f'  {problem}')
        for note in parsed['notes'][:10]:
            add(f'  note: {note}')
    stops = [f for f in result['rules'] if f.get('level', 'stop') == 'stop']
    asks = [f for f in result['rules'] if f.get('level', 'stop') != 'stop']
    add(f"rules: {len(stops)} to fix, {len(asks)} to answer")
    for f in stops:
        where = f"{f['path']}:{f['line']}" if f.get('line') else f['path']
        add(f"  STOP {f['rule']}: {where}: {f['message']}\n       why: {f['why']}")
    if result['docclaims']:
        add(f"docs: {len(result['docclaims'])} things a changed doc names are not there")
        for f in result['docclaims']:
            add(f"  {f['doc']}:{f.get('line')}: {f['claim']}: {f['problem']}")
    for item in result['checklist_runs']:
        add(f"checklist: {item['id']}: `{item['run']}` {'holds' if item['ok'] else 'FAILED'} ({item['seconds']} s)")
        if not item['ok']:
            for row in item['output'].strip().splitlines()[-12:]:
                add(f'    {row}')
    suite = result['suite']
    py, js = suite['python'], suite['node']
    told = [f"{fmt(py['passed'] + js['passed'])} passed"]
    if py['failed'] + js['failed']:
        told.append(f"{fmt(py['failed'] + js['failed'])} failed")
    if py['skipped'] + js['skipped']:
        told.append(f"{fmt(py['skipped'] + js['skipped'])} skipped")
    if py['expected'] + js['expected']:
        told.append(f"{fmt(py['expected'] + js['expected'])} expected to fail")
    if suite['broken']:
        told.append(f"{len(suite['broken'])} files broke")
    add(f"suite: {fmt(py['tests'])} Python tests in {py['files']} files and {fmt(js['tests'])} node tests in "
        f"{js['files']} files, in {suite['seconds']:.0f} s: " + ', '.join(told))
    own = result.get('own_suite')
    if own is not None:
        opy, ojs = own['python'], own['node']
        mine = [f"{fmt(opy['passed'] + ojs['passed'])} passed"]
        for words, n in (('failed', opy['failed'] + ojs['failed']), ('skipped', opy['skipped'] + ojs['skipped']),
                         ('expected to fail', opy['expected'] + ojs['expected'])):
            if n:
                mine.append(f'{fmt(n)} {words}')
        if own['broken']:
            mine.append(f"{len(own['broken'])} files broke")
        add(f"the PC's own tests ({result['own_folder']}): {fmt(opy['tests'])} Python tests in {opy['files']} files "
            f"and {fmt(ojs['tests'])} node tests in {ojs['files']} files, run with them: " + ', '.join(mine))
    elif result.get('own_folder'):
        add(f"the PC's own tests: none ({result['own_folder']} holds no test file)")
    suite = dict(suite)
    if own is not None:                     # the PC's own failures stand with the rest, each said to be the PC's own
        for name in ('marked', 'failures', 'broken', 'stops'):
            suite[name] = suite[name] + own[name]
    if suite['marked']:
        add(f"  not run, or known to fail ({len(suite['marked'])}):")
        for m in suite['marked']:
            add(f"    {m['kind']}: {m['file']}  {m['test']}: {m['reason'][:120]}")
    if suite['failures']:
        add('')
        add(f"failures ({len(suite['failures'])}):")
        for f in suite['failures']:
            add(f"  {f['file']}  {f['test']}" + (f"  [{f['label']}]" if f.get('label') else ''))
            if f.get('where'):
                add(f"      {f['where']}")
            for row in f.get('raised', []):
                add(f'      {row}')
    if suite['broken']:
        add('')
        add('broken test files:')
        for b in suite['broken']:
            add(f"  {b['file']}: {b['why']}")
            for row in b.get('tail', []):
                add(f'      {row}')
    touched = [s for s in suite['stops'] if s['kind'] != 'exit']
    ended = [s for s in suite['stops'] if s['kind'] == 'exit']
    if touched:
        add('')
        add(f"the sandbox stopped {len(touched)} attempt(s) to touch the real PC:")
        for s in touched:
            add(f"  {s['file']}: {s['kind']}: {s['what']}" + (f"  (in {s['where']})" if s.get('where') else ''))
    if ended:
        add('')
        add(f"{len(ended)} test file(s) ended their own process, so their tests were not all counted:")
        for s in ended:
            add(f"  {s['file']}: {s['what']}")
    if suite['failures'] or suite['broken'] or suite['stops']:
        add('  one file again, in the same sandbox: python3 tools/verify/sandbox/run.py tests/<file>')
        if own is not None:
            add(f"  one of the PC's own: python3 tools/verify/sandbox/run.py {result['own_folder']}/<file>")
    add('')
    add('slowest test files (seconds of work; a file run in parts waits only for its longest part):')
    for row in suite['slowest']:
        split = f"  (in {row['parts']} parts, the longest {row['longest']:.1f} s)" if row['parts'] > 1 else ''
        add(f"  {row['seconds']:6.1f} s  {row['file']}{split}")
    questions = result['checklist_questions'] + [{'id': f['rule'], 'check': f"{f['path']}"
                                                  + (f":{f['line']}" if f.get('line') else '') + f": {f['message']}",
                                                  'why': f['why'], 'because': [f['path']]} for f in asks]
    if questions:
        add('')
        add(f'questions for whoever commits ({len(questions)}):')
        for q in questions:
            because = ', '.join(q.get('because', [])[:3]) + (' ...' if len(q.get('because', [])) > 3 else '')
            add(f"  - [{q['id']}] {q['check']}" + (f'  (because of {because})' if because else ''))
            add(f"      why: {q['why']}")
    for note in result['notes']:
        add(f'note: {note}')
    add('')
    add(('PASSED' if result['ok'] else 'FAILED') + f" in {result['seconds']:.0f} s: {result['line']}")
    return out


def stamp_line(result):
    suite = result['suite']
    py, js = suite['python'], suite['node']
    bad = py['failed'] + js['failed']
    if bad or suite['broken']:
        tests = f"{bad} of {fmt(py['tests'] + js['tests'])} tests failed"
        if suite['broken']:
            tests += f", {len(suite['broken'])} test files broke"
    else:
        tests = f"{fmt(py['passed'])} Python + {fmt(js['passed'])} node tests passed"
    parts = [tests]
    skipped, expected = py['skipped'] + js['skipped'], py['expected'] + js['expected']
    if skipped:
        parts.append(f'{fmt(skipped)} skipped')
    if expected:
        parts.append(f'{fmt(expected)} expected to fail')
    if result['parse']['problems']:
        parts.append(f"{len(result['parse']['problems'])} files do not parse")
    touched = [s for s in suite['stops'] if s.get('kind') != 'exit']
    if touched:
        parts.append(f'{len(touched)} sandbox stops')
    ended = len(suite['stops']) - len(touched)
    if ended:
        parts.append(f'{ended} test files ended their own process')
    own = result.get('own_suite')
    if own is not None:
        mine = own['python']['failed'] + own['node']['failed']
        if mine or own['broken'] or own['stops']:
            parts.append(f"the PC's own tests: {mine} failed, {len(own['broken'])} files broke, "
                         f"{len(own['stops'])} sandbox stops")
    rules = result['rules']
    parts.append(f"{sum(1 for f in rules if f.get('level', 'stop') == 'stop')} rule findings")
    if result['docclaims']:
        parts.append(f"{len(result['docclaims'])} doc problems")
    failed_runs = sum(1 for i in result['checklist_runs'] if not i['ok'])
    if failed_runs:
        parts.append(f'{failed_runs} checklist runs failed')
    asks = sum(1 for f in rules if f.get('level', 'stop') != 'stop')
    parts.append(f"{len(result['checklist_questions']) + asks} checklist questions")
    return ', '.join(parts)


def suite_result(files, seconds):
    failures, broken, stops, marked = [], [], [], []
    for path, parts in files.items():
        seen = set()
        for job in parts:
            for test in job.tests:
                if test['outcome'] in ('fail', 'error', 'xpass'):
                    if (test['id'], test['outcome']) in seen:
                        continue                # a class's fixture that failed in two parts is one failure
                    seen.add((test['id'], test['outcome']))
                    for detail in test['details'] or [{'text': test['outcome']}]:
                        where, raised = short(detail, path)
                        failures.append({'file': path, 'test': test['id'], 'outcome': test['outcome'],
                                         'label': detail.get('label'), 'where': where, 'raised': raised,
                                         'text': detail.get('text', '')})
                elif test['outcome'] in MARKS:             # every one named, a reason or none
                    marked.append({'file': path, 'test': test['id'], 'kind': MARKS[test['outcome']],
                                   'reason': (test.get('reason') or '').strip() or 'no reason given'})
            if job.crash:
                broken.append({'file': job.label, 'why': job.crash,
                               'tail': [r for r in job.output.strip().splitlines()[-15:]]})
            for kind, what, where in job.stops:
                stops.append({'file': job.label, 'kind': kind, 'what': what, 'where': where})
    rows = [{'file': path, 'seconds': round(sum(j.seconds for j in parts), 1), 'parts': len(parts),
             'longest': max(j.seconds for j in parts), 'tests': sum(len(j.tests) for j in parts),
             'failed': any(failed(j) for j in parts)} for path, parts in files.items()]
    return {'python': counts(files, 'python'), 'node': counts(files, 'node'), 'seconds': round(seconds, 1),
            'failures': failures, 'broken': broken, 'stops': stops,
            'marked': sorted(marked, key=lambda m: (m['kind'], m['file'], m['test'])),
            'slowest': sorted(rows, key=lambda r: -r['seconds'])[:SLOWEST], 'files': rows}


# -- the run ---------------------------------------------------------------------------

def check(root, args, judge):
    began = time.monotonic()
    stamp = None
    view = None
    notes = []
    if not args.no_stamp:
        stamp = load('stamp')
        if stamp is None:
            notes.append('stamp.py is not there yet: no stamp was written')
        else:
            view = stamp.begin(root)             # the content the check is about to see, before it reads any
    head = git(root, 'rev-parse', '--short', 'HEAD', check=False).decode().strip() or '(none)'
    jobs = args.jobs or max(1, (os.cpu_count() or 2) // 2)
    result = {'root': str(root), 'head': head, 'judge': judge, 'jobs': jobs, 'notes': notes}
    say(f'check: {root} at {head}; judge: {judge}')
    change = changes(root)
    result['changes'] = change
    result['parse'] = parse_all(root, present(change), jobs)
    result['passed_over'] = passed_over(root, change, result)
    result['rules'] = run_rules(root, change, result)
    result['docclaims'] = run_docclaims(root, change, result)
    runs, questions = run_checklist(root, result)
    result['checklist_runs'] = [{k: v for k, v in i.items() if k != 'output'} | {'output': i['output'][-4000:]}
                                for i in runs]
    result['checklist_questions'] = questions
    try:
        run = sandbox.Run(root)
    except OSError as error:                    # no test can run: said as a broken suite, never a pass
        result['sandbox'] = f'none: its folders could not be made ({error}){_full(str(error))}'
        result['suite'] = suite_result({}, 0.0)
        result['suite']['broken'].append({'file': 'tests/', 'why': result['sandbox'], 'tail': []})
    else:
        result['sandbox'] = run.describe()
        folder = None if args.no_pc_tests else Path(args.pc_tests).resolve() if args.pc_tests else sandbox.own_tests()
        own, own_broken = None, None
        if folder is not None and folder.is_dir():
            result['own_folder'] = str(folder)
            if discover_own(folder):
                try:
                    own = run.mirror_of(folder)
                except OSError as error:            # said as a broken file of the PC's own, never a pass
                    own_broken = {'file': OWN + 'tests', 'why': f'they could not be run: {error}', 'tail': []}
        elif args.pc_tests:
            own_broken = {'file': OWN + 'tests', 'why': f'{folder} is no folder', 'tail': []}
            result['own_folder'] = str(folder)
        say(f'suite: {jobs} at once, in {run.describe()}' + (f"; the PC's own tests too, from {folder}" if own else ''))
        try:
            files, seconds = run_suite(root, run, jobs, args.timeout, own=own, own_folder=folder)
        finally:
            run.close()
        result['suite'] = suite_result({k: v for k, v in files.items() if not k.startswith(OWN)}, seconds)
        if own is not None or own_broken is not None:
            result['own_suite'] = suite_result({k: v for k, v in files.items() if k.startswith(OWN)}, seconds)
            if own_broken is not None:
                result['own_suite']['broken'].append(own_broken)
    own = result.get('own_suite') or {'failures': [], 'broken': [], 'stops': []}
    result['ok'] = not (result['parse']['problems']
                        or any(f.get('level', 'stop') == 'stop' for f in result['rules'])
                        or result['docclaims']
                        or any(not i['ok'] for i in result['checklist_runs'])
                        or result['suite']['failures'] or result['suite']['broken'] or result['suite']['stops']
                        or own['failures'] or own['broken'] or own['stops'])
    result['line'] = stamp_line(result)
    result['seconds'] = round(time.monotonic() - began, 1)
    if stamp is not None:
        try:
            where = stamp.record(root, 'check', result['ok'], result['line'], view=view,
                                 judge='HEAD' if judge.startswith('HEAD') else 'tree')
            result['stamp'] = str(where)
        except Exception as error:                # the check's own verdict stands
            result['notes'].append(f'the stamp could not be written: {error}')
    say('')
    for row in summarise(result):
        say(row)
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1, default=str))
    return 0 if result['ok'] else 1


def heads_judge(root, argv):
    """Run HEAD's own tools/verify/check.py against the working tree."""
    sha = git(root, 'rev-parse', '--verify', '-q', 'HEAD', check=False).decode().strip()
    has = sha and subprocess.run(['git', '-C', str(root), 'cat-file', '-e', 'HEAD:tools/verify/check.py'],
                                 capture_output=True).returncode == 0
    if not has:
        return None
    folder = Path(tempfile.mkdtemp(prefix='rgb-verify-judge-'))
    try:
        data = git(root, 'archive', '--format=tar', 'HEAD', 'tools/verify')
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(folder, filter='data')
        forwarded = [a for a in argv if a != '--here']
        command = [sys.executable, str(folder / 'tools' / 'verify' / 'check.py'), '--here', '--root', str(root),
                   *forwarded]
        env = dict(os.environ, RGB_VERIFY_JUDGE=f"HEAD's tools/verify ({sha[:7]})")
        return subprocess.call(command, env=env)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--here', action='store_true',
                        help='run this copy of the checks, not HEAD\'s (the judge then is the working tree)')
    parser.add_argument('--root', help='the checkout to check (default: the one this file is in)')
    parser.add_argument('--jobs', type=int, help='test files at once (default: half the processors)')
    parser.add_argument('--json', help='also write the summary as JSON to this file')
    parser.add_argument('--no-stamp', action='store_true', help='write no stamp')
    parser.add_argument('--timeout', type=int, default=TIMEOUT_S, help=f'seconds a test file may take (default {TIMEOUT_S})')
    pc = parser.add_mutually_exclusive_group()
    pc.add_argument('--pc-tests', metavar='DIR',
                    help="the PC's own tests are in DIR (default: tests in the PC's own folder, where there is one)")
    pc.add_argument('--no-pc-tests', action='store_true', help="run the repository's tests alone")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else HERE.parents[1]
    if not args.here:
        rest = [a for k, a in enumerate(argv) if a != '--root' and (k == 0 or argv[k - 1] != '--root')
                and not a.startswith('--root=')]
        code = heads_judge(root, rest)
        if code is not None:
            return code
        say("HEAD has no tools/verify/check.py yet: the working tree's checks run, judging themselves")
        return check(root, args, judge="the working tree's tools/verify (HEAD has none yet)")
    judge = os.environ.get('RGB_VERIFY_JUDGE') or "the working tree's tools/verify (--here)"
    return check(root, args, judge)


if __name__ == '__main__':
    sys.exit(main())

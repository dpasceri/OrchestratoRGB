"""tools/verify/check.py, the one command for the cheap checks: what it takes for a
change, how it reads the viewer's JavaScript, that the checks it runs are HEAD's, that a
slow file run in parts still runs every test once, which files are test files and that
one in which no test runs is broken, the line it stamps, and its last word, run whole. In
repositories made for each test (never this one)."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import check  # noqa: E402

_spec = importlib.util.spec_from_file_location('rgb_verify_unit', ROOT / 'tools' / 'verify' / 'sandbox' / 'unit.py')
unit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(unit)

ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
# A node test file in script form, as tests/test_case_live.mjs is: its assertions at its top
# level, an await among them, no test() and no describe(); and one whose assertion fails.
SCRIPT = ("import assert from 'node:assert/strict';\n"
          "const later = await Promise.resolve(2);\nassert.equal(1 + 1, later, 'one and one');\n"
          "console.log('the script ran to its end');\n")
SCRIPT_FAILS = SCRIPT.replace('1 + 1', '1 + 2')


class Repo(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='check-test-'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.git('init', '-q', '-b', 'main')

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True, env=ENV, check=True)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, *paths):
        self.git('add', '-A', *paths)
        self.git('commit', '-qm', 'base')


class Changes(Repo):
    def test_it_sees_what_the_tree_changes_against_head_and_not_what_git_ignores(self):
        for name in ('a.py', 'b.py', 'c.py', 'docs/n.md'):
            self.write(name, 'x = 1\n')
        self.write('.gitignore', 'ignored.txt\n')
        self.commit()
        self.write('a.py', 'x = 2\n')                       # modified, not staged
        self.write('new.py', 'y = 1\n')
        self.git('add', 'new.py')                           # added, staged
        (self.root / 'b.py').unlink()                       # deleted, not staged
        self.git('rm', '-q', 'c.py')                        # deleted, staged
        self.write('loose.py', 'z = 1\n')                   # new and not ignored
        self.write('ignored.txt', 'left out\n')
        self.write('gone.py', 'w = 1\n')
        self.git('add', 'gone.py')
        (self.root / 'gone.py').unlink()                    # added and taken away again: no change at all
        self.assertEqual(check.changes(self.root), {'modified': ['a.py'], 'added': ['new.py'],
                                                    'deleted': ['b.py', 'c.py'], 'untracked': ['loose.py']})

    def test_a_clean_tree_changes_nothing(self):
        self.write('a.py', 'x = 1\n')
        self.commit()
        self.assertEqual(check.changes(self.root), {'modified': [], 'added': [], 'deleted': [], 'untracked': []})


class Parsing(Repo):
    def test_python_that_does_not_compile_is_named_with_its_line(self):
        self.write('good.py', 'x = 1\n')
        self.write('bad.py', 'x = 1\ndef (:\n')
        self.write('warned.py', 'x = "\\d"\n')
        found = check.parse_all(self.root, ['good.py', 'bad.py', 'warned.py'], 2)
        self.assertEqual(found['python'], 3)
        self.assertEqual(len(found['problems']), 1)
        self.assertTrue(found['problems'][0].startswith('bad.py:2: '), found['problems'])
        self.assertEqual(len(found['notes']), 1)
        self.assertIn('warned.py:1: SyntaxWarning', found['notes'][0])
        self.assertEqual(list(self.root.rglob('__pycache__')), [])     # nothing is written

    @unittest.skipUnless(shutil.which('node'), 'no node here')
    def test_the_viewers_js_is_read_as_the_module_it_is(self):
        self.write('ledlab/mod.js', "import {x} from './other.js';\nexport const y = x;\n")
        self.write('ledlab/loose.js', 'var a = 010;\n')    # fine in an old-style script, refused in a module
        self.write('tests/t.mjs', 'export const = 1;\n')
        self.write('tests/ok.mjs', "import test from 'node:test';\n")
        found = check.parse_all(self.root, ['ledlab/mod.js', 'ledlab/loose.js', 'tests/t.mjs', 'tests/ok.mjs'], 2)
        self.assertEqual(found['scripts'], 4)
        self.assertEqual(sorted(p.split(':')[0] for p in found['problems']), ['ledlab/loose.js', 'tests/t.mjs'])
        self.assertTrue(any('ledlab/loose.js:1' in p and 'strict mode' in p for p in found['problems']), found['problems'])


class Judge(Repo):
    STUB = ('import json, os, sys\n'
            'with open(os.environ["CHECK_TEST_MARK"], "w") as out:\n'
            '    json.dump({"argv": sys.argv[1:], "judge": os.environ.get("RGB_VERIFY_JUDGE"), "me": __file__}, out)\n'
            'sys.exit(7)\n')

    def test_heads_own_checks_judge_the_tree(self):
        self.write('tools/verify/check.py', self.STUB)
        self.commit()
        self.write('tools/verify/check.py', 'raise SystemExit("the tree\'s own checks ran")\n')     # the change judges nothing
        mark = self.root.parent / f'{self.root.name}-mark.json'
        self.addCleanup(lambda: mark.unlink(missing_ok=True))
        os.environ['CHECK_TEST_MARK'] = str(mark)
        self.addCleanup(os.environ.pop, 'CHECK_TEST_MARK', None)
        self.assertEqual(check.heads_judge(self.root, ['--jobs', '3']), 7)
        said = json.loads(mark.read_text())
        self.assertEqual(said['argv'], ['--here', '--root', str(self.root), '--jobs', '3'])
        head = self.git('rev-parse', '--short=7', 'HEAD').stdout.strip()
        self.assertEqual(said['judge'], f"HEAD's tools/verify ({head})")
        self.assertFalse(said['me'].startswith(str(self.root)))          # a copy of HEAD's, outside the tree
        self.assertFalse(Path(said['me']).exists())                      # and gone after

    def test_without_checks_at_head_the_tree_says_so_and_runs_its_own(self):
        self.write('a.py', 'x = 1\n')
        self.commit()
        self.assertIsNone(check.heads_judge(self.root, []))


class Parts(unittest.TestCase):
    """A slow file runs in parts: its classes whole, a big one cut in runs; every test
    runs once, a test new since the last run in the first part."""

    def setUp(self):
        folder = Path(tempfile.mkdtemp(prefix='check-parts-'))
        self.addCleanup(shutil.rmtree, folder, True)
        self.run_ = type('Run', (), {'caches': folder})()
        self.big = {f'test_x.Big.test_{k:02d}': float(k % 7 + 1) for k in range(40)}             # 160 s, one class
        # four tests that share what the first makes: each took 13 s when the last run had them
        # apart, the class 15 s when it ran whole
        self.shared = {f'test_x.Shared.test_{k}': 13.0 for k in 'abcd'}
        tests = {**self.big, **self.shared}
        (folder / check.TIMINGS).write_text(json.dumps({
            'version': 2, 'files': {'tests/test_x.py': 175.0, 'tests/test_q.py': 3.0},
            'classes': {'tests/test_x.py': {'test_x.Big': 160.0, 'test_x.Shared': 15.0}},
            'tests': {'tests/test_x.py': tests, 'tests/test_q.py': {'test_q.T.test_a': 3.0}}}))

    def parts(self, jobs):
        return [j for j in check.plan(self.run_, ROOT, ['tests/test_x.py', 'tests/test_q.py', 'tests/test_y.mjs'], jobs)
                if j.path == 'tests/test_x.py']

    def test_a_slow_file_is_split_and_every_test_is_in_exactly_one_part(self):
        parts = self.parts(8)
        self.assertEqual(len(parts), 8)                             # 175 s in parts of PART_S, as many as run at once
        first = next(j for j in parts if j.part[0] == 0)
        named = [t for j in parts if j.part[0] for t in j.only]
        self.assertEqual(sorted(first.without), sorted(named))      # the first runs all that the others do not name
        everyone = set(self.big) | set(self.shared) | {'test_x.Big.test_new'}     # one the last run did not see
        ran = [t for t in everyone if t not in first.without] + named
        self.assertEqual(sorted(ran), sorted(everyone))

    def test_a_class_is_kept_whole_and_only_a_big_one_is_cut_in_runs_of_its_order(self):
        pieces = check.pieces({'test_x.Big': 160.0, 'test_x.Shared': 15.0}, {**self.big, **self.shared})
        self.assertIn((15.0, sorted(self.shared)), pieces)          # the four together: what they share is made once
        order = sorted(self.big)
        cut = [ids for _, ids in pieces if ids[0] in self.big]
        self.assertEqual([t for ids in cut for t in ids], order)    # runs of the big class, one after another
        self.assertTrue(all(sum(self.big[t] for t in ids) <= check.PART_S for ids in cut if len(ids) > 1))
        running = {}                                                # and the plan keeps each piece in one part
        for job in self.parts(8):
            for t in (job.only if job.part[0] else [t for t in self.big | self.shared if t not in job.without]):
                running[t] = job.part[0]
        self.assertEqual(len({running[t] for t in self.shared}), 1)
        for ids in cut:
            self.assertEqual(len({running[t] for t in ids}), 1, ids)

    def test_never_more_parts_than_run_at_once(self):
        self.assertEqual(len(self.parts(3)), 3)
        self.assertEqual([j.part for j in check.plan(self.run_, ROOT, ['tests/test_q.py', 'tests/test_y.mjs'], 8)],
                         [(0, 1), (0, 1)])

    def test_the_chosen_tests_keep_their_order_and_their_classes(self):
        class A(unittest.TestCase):
            def test_1(self): pass
            def test_2(self): pass

        class B(unittest.TestCase):
            def test_1(self): pass
        suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(k) for k in (A, B)])
        kept = unit.chosen(suite, lambda test_id: not test_id.endswith('A.test_1'))
        self.assertEqual([[(type(t).__name__, t._testMethodName) for t in group] for group in kept],
                         [[('A', 'test_2')], [('B', 'test_1')]])        # each class still in a group of its own


class Summary(unittest.TestCase):
    def result(self, **more):
        result = {'parse': {'problems': []}, 'rules': [], 'docclaims': [], 'checklist_runs': [],
                  'checklist_questions': [{}, {}, {}],
                  'suite': {'python': {'tests': 1623, 'failed': 0, 'skipped': 0, 'expected': 0, 'passed': 1623},
                            'node': {'tests': 304, 'failed': 0, 'skipped': 0, 'expected': 0, 'passed': 304},
                            'broken': [], 'stops': []}}
        result.update(more)
        return result

    def test_the_stamped_line_is_one_plain_line(self):
        self.assertEqual(check.stamp_line(self.result()),
                         '1,623 Python + 304 node tests passed, 0 rule findings, 3 checklist questions')

    def test_what_did_not_run_or_is_known_to_fail_is_never_stamped_as_passed(self):
        line = check.stamp_line(self.result(suite={
            'python': {'tests': 1630, 'failed': 0, 'skipped': 6, 'expected': 1, 'passed': 1623},
            'node': {'tests': 305, 'failed': 0, 'skipped': 1, 'expected': 0, 'passed': 304}, 'broken': [], 'stops': []}))
        self.assertEqual(line, '1,623 Python + 304 node tests passed, 7 skipped, 1 expected to fail, '
                               '0 rule findings, 3 checklist questions')

    def test_failures_and_stops_are_counted_in_it(self):
        line = check.stamp_line(self.result(
            suite={'python': {'tests': 1623, 'failed': 2, 'skipped': 0, 'expected': 0, 'passed': 1621},
                   'node': {'tests': 304, 'failed': 1, 'skipped': 0, 'expected': 0, 'passed': 303}, 'broken': [],
                   'stops': [{'kind': 'file', 'what': 'x'}, {'kind': 'exit', 'what': 'y'}]},
            rules=[{'level': 'stop'}, {'level': 'ask'}]))
        self.assertEqual(line, '3 of 1,927 tests failed, 1 sandbox stops, 1 test files ended their own process, '
                               '1 rule findings, 4 checklist questions')

    def test_a_failure_is_shown_by_its_line_and_what_was_raised(self):
        text = ('Traceback (most recent call last):\n'
                '  File "/x/tests/test_x.py", line 12, in test_it\n'
                '    self.assertEqual(1, 2)\n'
                '    ~~~~~~~~~~~~~~~~^^^^^^\n'
                'AssertionError: 1 != 2\n')
        self.assertEqual(check.short({'text': text}, 'tests/test_x.py'),
                         ('tests/test_x.py:12: self.assertEqual(1, 2)', ['AssertionError: 1 != 2']))

    def test_node_reports_are_read_test_by_test(self):
        folder = Path(tempfile.mkdtemp(prefix='check-node-'))
        self.addCleanup(shutil.rmtree, folder, True)
        rows = [{'passed': True, 'name': 'ok', 'suite': False, 'skip': False, 'todo': False, 'ms': 5},
                {'passed': True, 'name': 'a group', 'suite': True, 'skip': False, 'todo': False, 'ms': 9},
                {'passed': True, 'name': 'skipped', 'suite': False, 'skip': True, 'todo': False, 'ms': 0},
                {'passed': False, 'name': 'bad', 'suite': False, 'skip': False, 'todo': False, 'ms': 1,
                 'error': {'message': 'Expected values to be strictly equal', 'stack': '    at f (file:///t.mjs:3:9)'}}]
        (folder / 'r.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        got = check.sandbox.node_rows(folder / 'r.jsonl')
        self.assertEqual([(r['id'], r['outcome']) for r in got], [('ok', 'ok'), ('skipped', 'skip'), ('bad', 'fail')])
        self.assertIn('strictly equal', got[2]['details'][0]['text'])

    def test_a_node_script_is_one_test_of_its_own(self):
        """A node file with no test() and no describe() in it is a script, its assertions at
        its top level (tests/test_case_live.mjs and tests/test_case_parent.mjs are such files):
        node:test runs it whole as one test named by its path, which passes or fails as the
        script does. It is a test like any other (left out, such a file is taken for one in
        which no test ran, and a clean tree fails the check)."""
        folder = Path(tempfile.mkdtemp(prefix='check-node-'))
        self.addCleanup(shutil.rmtree, folder, True)
        path = '/x/tests/test_y.mjs'
        itself = {'name': path, 'file': path, 'nesting': 0, 'line': 1, 'suite': False, 'skip': False, 'todo': False}
        (folder / 'passed.jsonl').write_text(json.dumps({**itself, 'passed': True}) + '\n')
        (folder / 'failed.jsonl').write_text(json.dumps({**itself, 'passed': False, 'error': {'message': 'boom'}}) + '\n')
        self.assertEqual([(r['id'], r['outcome']) for r in check.sandbox.node_rows(folder / 'passed.jsonl')],
                         [(path, 'ok')])
        self.assertEqual([(r['id'], r['outcome']) for r in check.sandbox.node_rows(folder / 'failed.jsonl')],
                         [(path, 'fail')])


class Discovery(unittest.TestCase):
    def test_only_files_named_test_are_test_files(self):
        """tests/ also holds what the tests use (props.mjs, build_work.mjs, warp_check.py):
        run as test files, each would be a passing test of its own in the count."""
        root = Path(tempfile.mkdtemp(prefix='check-found-'))
        self.addCleanup(shutil.rmtree, root, True)
        for name in ('test_a.py', 'test_b.mjs', 'props.py', 'props.mjs', 'build_work.mjs', 'warp_check.py'):
            (root / 'tests').mkdir(exist_ok=True)
            (root / 'tests' / name).write_text('\n')
        self.assertEqual(check.discover(root), ['tests/test_a.py', 'tests/test_b.mjs'])


def job_with(path, part, tests=(), crash=None):
    job = check.Job(path, part)
    job.tests, job.crash = list(tests), crash
    return job


class NothingTested(unittest.TestCase):
    """A test file in which no test runs is broken: it tested nothing and showed nothing,
    and passed (a class that forgot unittest.TestCase, for one). A node file with no
    test() and no describe() is a script, which node:test runs whole as one test."""

    def test_a_file_run_in_parts_is_broken_when_none_of_its_parts_ran_a_test(self):
        one = {'id': 'test_x.T.test_a', 'outcome': 'ok', 'seconds': 0.1, 'details': []}
        some = {'tests/test_x.py': [job_with('tests/test_x.py', (0, 2), [one]), job_with('tests/test_x.py', (1, 2))]}
        none = {'tests/test_y.py': [job_with('tests/test_y.py', (0, 2)), job_with('tests/test_y.py', (1, 2))]}
        broke = {'tests/test_z.py': [job_with('tests/test_z.py', (0, 2), crash='it ended (exit code 1)'),
                                     job_with('tests/test_z.py', (1, 2))]}
        check.no_test_ran({**some, **none, **broke})
        self.assertEqual([j.crash for j in some['tests/test_x.py']], [None, None])     # a part may hold none of them
        self.assertEqual(check.suite_result(none, 1.0)['broken'][0]['why'], check.sandbox.NO_TESTS)
        self.assertEqual(broke['tests/test_z.py'][0].crash, 'it ended (exit code 1)')   # said once, by what it was

    @unittest.skipUnless(sys.platform.startswith('linux'), "the sandbox is this PC's own: check.py runs on Linux")
    def test_a_file_in_which_no_test_runs_is_broken(self):
        root = Path(tempfile.mkdtemp(prefix='check-none-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tests').mkdir()
        files = {'tests/test_none.py': ('import unittest\n\n\nclass T:                       # not a unittest.TestCase: nothing runs\n'
                                        '    def test_it(self):\n        assert False\n'),
                 'tests/test_skipped.py': ("import unittest\n\n\n@unittest.skip('not on this machine')\n"
                                           'class T(unittest.TestCase):\n    def test_it(self):\n        pass\n')}
        if shutil.which('node'):
            files.update({'tests/test_none.mjs': ("import { describe } from 'node:test';\n"
                                                  "describe('a group with no test in it', () => {});\n"),
                          'tests/test_script.mjs': SCRIPT, 'tests/test_script_fails.mjs': SCRIPT_FAILS})
        for path, text in files.items():
            (root / path).write_text(text)
        run = check.sandbox.Run(root)
        self.addCleanup(run.close)
        jobs = {path: check.run_job(check.Job(path), root, run, 120, check.Stopping()) for path in files}
        for path in ('tests/test_none.py', 'tests/test_none.mjs'):
            if path in jobs:
                with self.subTest(path=path):
                    self.assertTrue(check.failed(jobs[path]))
                    self.assertEqual(jobs[path].crash, check.sandbox.NO_TESTS, jobs[path].output[-400:])
                    self.assertEqual(jobs[path].tests, [])
        skipped = jobs['tests/test_skipped.py']                 # a test skipped is a test that ran, named so
        self.assertFalse(check.failed(skipped), (skipped.crash, skipped.output[-400:]))
        self.assertEqual([t['outcome'] for t in skipped.tests], ['skip'])
        if 'tests/test_script.mjs' in jobs:                     # a script is one test, which passes or fails
            for path, outcome in (('tests/test_script.mjs', 'ok'), ('tests/test_script_fails.mjs', 'fail')):
                with self.subTest(path=path):
                    job = jobs[path]
                    self.assertEqual([(t['id'], t['outcome']) for t in job.tests], [(str(root / path), outcome)],
                                     (job.crash, job.output[-400:]))
                    self.assertIsNone(job.crash)
                    self.assertEqual(check.failed(job), outcome == 'fail')

    @unittest.skipUnless(sys.platform.startswith('linux'), "the sandbox is this PC's own: check.py runs on Linux")
    def test_a_file_run_in_parts_in_which_no_part_ran_a_test_is_broken(self):
        """A slow file runs in parts, and no part alone is judged for holding no test: the
        whole file is (with that call taken out, a file of two classes that forgot
        unittest.TestCase would pass in two parts)."""
        root = Path(tempfile.mkdtemp(prefix='check-parts-none-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tests').mkdir()
        (root / 'tests' / 'test_none.py').write_text(
            'import unittest\n\n\nclass A:\n    def test_a(self):\n        pass\n\n\n'
            'class B:\n    def test_b(self):\n        pass\n')
        caches = Path(tempfile.mkdtemp(prefix='check-parts-caches-'))
        self.addCleanup(shutil.rmtree, caches, True)
        with mock.patch.object(tempfile, 'gettempdir', return_value=str(caches)):    # the times it keeps: this test's
            run = check.sandbox.Run(root)
        self.addCleanup(run.close)
        # the last run had both classes as tests of 15 s each: 30 s, so it runs in two parts
        (run.caches / check.TIMINGS).write_text(json.dumps({
            'version': 2, 'files': {'tests/test_none.py': 30.0},
            'classes': {'tests/test_none.py': {'test_none.A': 15.0, 'test_none.B': 15.0}},
            'tests': {'tests/test_none.py': {'test_none.A.test_a': 15.0, 'test_none.B.test_b': 15.0}}}))
        files, _ = check.run_suite(root, run, 2, 120, progress=False)
        parts = files['tests/test_none.py']
        self.assertEqual([job.part for job in parts], [(0, 2), (1, 2)])
        self.assertEqual([job.tests for job in parts], [[], []])
        self.assertEqual([b['why'] for b in check.suite_result(files, 1.0)['broken']], [check.sandbox.NO_TESTS])


@unittest.skipUnless(sys.platform.startswith('linux'), "the sandbox is this PC's own: check.py runs on Linux")
class Marked(unittest.TestCase):
    """Every test that is skipped, still to do or expected to fail is counted as such and
    named with its reason, from Python and from node alike, run as check.py runs them."""

    PY = ('import unittest\n\n\nclass T(unittest.TestCase):\n'
          '    def test_passes(self):\n        pass\n\n'
          "    @unittest.skip('the reason it was skipped')\n    def test_skipped(self):\n        pass\n\n"
          "    def test_skipped_without_a_word(self):\n        self.skipTest('')\n\n"
          '    @unittest.expectedFailure\n    def test_known_to_fail(self):\n        self.fail("a known bug")\n')
    NODE = ("import test, { describe } from 'node:test';\n"
            "test('passes', () => {});\n"
            "test('skipped', { skip: 'the reason it was skipped' }, () => {});\n"
            "test('a todo that fails', { todo: 'not written yet' }, () => { throw new Error('x'); });\n"
            "describe.skip('a group', () => { test('inside', () => {}); });\n")

    def test_skips_todos_and_expected_failures_are_counted_and_named(self):
        if not shutil.which('node'):
            self.skipTest('no node here')
        root = Path(tempfile.mkdtemp(prefix='check-marked-'))
        self.addCleanup(shutil.rmtree, root, True)
        (root / 'tests').mkdir()
        (root / 'tests' / 'test_m.py').write_text(self.PY)
        (root / 'tests' / 'test_m.mjs').write_text(self.NODE)
        run = check.sandbox.Run(root)
        self.addCleanup(run.close)
        files = {path: [check.run_job(check.Job(path), root, run, 120, check.Stopping())]
                 for path in ('tests/test_m.py', 'tests/test_m.mjs')}
        suite = check.suite_result(files, 1.0)
        self.assertEqual({k: suite['python'][k] for k in ('passed', 'skipped', 'expected', 'failed')},
                         {'passed': 1, 'skipped': 2, 'expected': 1, 'failed': 0})
        self.assertEqual({k: suite['node'][k] for k in ('passed', 'skipped', 'expected', 'failed')},
                         {'passed': 1, 'skipped': 3, 'expected': 0, 'failed': 0})
        marked = {(m['kind'], m['test'].rsplit('.', 1)[-1], m['reason']) for m in suite['marked']}
        self.assertEqual(marked, {('skip', 'test_skipped', 'the reason it was skipped'),
                                  ('skip', 'test_skipped_without_a_word', 'no reason given'),
                                  ('expected to fail', 'test_known_to_fail', 'AssertionError: a known bug'),
                                  ('skip', 'skipped', 'the reason it was skipped'),
                                  ('todo', 'a todo that fails', 'not written yet'),
                                  ('skip', 'a group', 'no reason given')})
        result = {'parse': {'problems': []}, 'rules': [], 'docclaims': [], 'checklist_runs': [],
                  'checklist_questions': [], 'suite': suite}
        self.assertEqual(check.stamp_line(result), '1 Python + 1 node tests passed, 5 skipped, 1 expected to fail, '
                                                   '0 rule findings, 0 checklist questions')



@unittest.skipUnless(sys.platform.startswith('linux'), "the sandbox is this PC's own: check.py runs on Linux")
class Verdict(Repo):
    """check.py run whole on a made-up repository, as git's hook and a person meet it: its
    exit code and its last line, failed by each of the seven terms of its verdict alone
    (the sandbox's stops, files that do not parse, rule findings, doc claims, checklist
    runs, failing tests, broken test files) and passed by a clean tree. Each of the parts
    above can be right while the verdict is not (without these, any one of its terms could be
    taken out of it, or the line made always true, with every other test here passing)."""

    CHECK = ROOT / 'tools' / 'verify' / 'check.py'
    OK = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        self.assertEqual(1 + 1, 2)\n'
    BAD = ('import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n'
           "        self.assertEqual(1 + 1, 3, 'a planted failure')\n")
    # the checklist, as HEAD has it: one item, fired by a note, whose command fails
    CHECKLIST = ('[[item]]\nid = "a-note-runs-a-check"\npaths = ["notes/*"]\n'
                 'check = "A made-up item: a note runs a command, which fails."\nwhy = "made up for this test"\n'
                 'run = "exit 3"\n')
    # a test that catches what the guard raised, and so passes: only the guard's log tells
    CAUGHT = ('import subprocess, unittest\n\n\nclass T(unittest.TestCase):\n'
              '    def test_it_catches_the_guard(self):\n'
              '        try:\n'
              "            subprocess.run(['systemctl', '--version'], capture_output=True)\n"
              '        except BaseException:\n'
              '            pass\n')

    def setUp(self):
        super().setUp()
        self.node = bool(shutil.which('node'))
        self.write('tools/verify/checklist.toml', self.CHECKLIST)
        self.write('tests/test_ok.py', self.OK)
        if self.node:
            self.write('tests/test_ok.mjs', "import test from 'node:test';\ntest('passes', () => {});\n")
            self.write('tests/test_script.mjs', SCRIPT)                     # a test in script form
            self.write('tests/helper.mjs', 'export const used = 1;\n')       # what a test uses: not a test
        self.commit()

    def checked(self):
        """check.py's exit code, its last line and its summary as JSON. Its temporary folder
        is one of this test's, so its caches and the times it keeps are this test's too."""
        folder = Path(tempfile.mkdtemp(prefix='check-verdict-'))
        self.addCleanup(shutil.rmtree, folder, True)
        out = folder / 'check.json'
        done = subprocess.run([sys.executable, str(self.CHECK), '--here', '--root', str(self.root), '--no-stamp',
                               '--jobs', '2', '--json', str(out)], capture_output=True, text=True, timeout=600,
                              env=dict(os.environ, TMPDIR=str(folder)))
        lines = done.stdout.strip().splitlines()
        return done.returncode, lines[-1] if lines else done.stderr[-400:], json.loads(out.read_text())

    @staticmethod
    def terms(said):
        """The terms of the verdict that the summary holds something for."""
        held = {'stops': said['suite']['stops'], 'parse': said['parse']['problems'],
                'rules': [f for f in said['rules'] if f.get('level', 'stop') == 'stop'],
                'docs': said['docclaims'], 'checklist': [i for i in said['checklist_runs'] if not i['ok']],
                'failures': said['suite']['failures'], 'broken': said['suite']['broken']}
        return {term for term, found in held.items() if found}

    def failed_by(self, term):
        """check.py's summary, after checking that it failed, and by that term alone."""
        code, last, said = self.checked()
        self.assertEqual(self.terms(said), {term}, last)
        self.assertEqual(code, 1, last)
        self.assertTrue(last.startswith('FAILED'), last)
        self.assertFalse(said['ok'])
        return said

    def test_a_clean_tree_passes_the_check(self):
        code, last, said = self.checked()
        self.assertEqual(self.terms(said), set(), last)
        self.assertEqual(code, 0, last)
        self.assertTrue(last.startswith('PASSED'), last)
        self.assertTrue(said['ok'])
        self.assertEqual((said['suite']['python']['passed'], said['suite']['node']['passed']),
                         (1, 2 if self.node else 0))             # a script is one test, a helper none

    def test_a_stop_the_test_caught_fails_the_check(self):
        self.write('tests/test_caught.py', self.CAUGHT)
        said = self.failed_by('stops')
        self.assertEqual([(s['file'], s['kind']) for s in said['suite']['stops']], [('tests/test_caught.py', 'program')])
        self.assertIn('systemctl', said['suite']['stops'][0]['what'])

    def test_a_file_that_does_not_parse_fails_the_check(self):
        self.write('tools/broken.py', 'def (:\n')
        said = self.failed_by('parse')
        self.assertTrue(said['parse']['problems'][0].startswith('tools/broken.py:1: '), said['parse']['problems'])

    def test_a_rule_broken_fails_the_check(self):
        self.write('ledlab/where.py', "PLAYER = '" + '.'.join(('10', '20', '30', '40')) + "'\n")
        said = self.failed_by('rules')
        self.assertEqual([(f['rule'], f['path']) for f in said['rules']], [('no-addresses', 'ledlab/where.py')])

    def test_a_doc_that_names_what_is_not_there_fails_the_check(self):
        self.write('docs/n.md', 'The plan is in [the plan](nowhere.md).\n')
        said = self.failed_by('docs')
        self.assertEqual([(f['doc'], f['claim']) for f in said['docclaims']], [('docs/n.md', 'nowhere.md')])

    def test_a_checklist_run_that_fails_fails_the_check(self):
        self.write('notes/n.txt', 'a note\n')
        said = self.failed_by('checklist')
        self.assertEqual([(i['id'], i['ok']) for i in said['checklist_runs']], [('a-note-runs-a-check', False)])

    def test_a_failing_test_fails_the_check(self):
        self.write('tests/test_bad.py', self.BAD)
        said = self.failed_by('failures')
        self.assertEqual([f['test'] for f in said['suite']['failures']], ['test_bad.T.test_it'])

    def test_a_file_in_which_no_test_runs_fails_the_check(self):
        self.write('tests/test_none.py', self.OK.replace('(unittest.TestCase)', ''))
        said = self.failed_by('broken')
        self.assertEqual([(b['file'], b['why']) for b in said['suite']['broken']],
                         [('tests/test_none.py', check.sandbox.NO_TESTS)])


if __name__ == '__main__':
    unittest.main()

"""tools/verify/windows_tests.py and its list, tools/verify/windows.toml: the list fits the
tests as they are, and the program runs every test file but those it leaves out, in a
made-up tree and a Python of its own."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import windows_tests  # noqa: E402

PASSES = ('import shutil\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n'
          '        self.assertIsNone(shutil.which("node"))\n')
FAILS = 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n        self.fail("as on Windows")\n'
RUN = 'import sys; sys.path.insert(0, sys.argv[1]); import windows_tests; sys.exit(windows_tests.main(sys.argv[3:], root=sys.argv[2]))'


class TheList(unittest.TestCase):
    def test_it_fits_the_tests_as_they_are(self):
        run, out, seen = windows_tests.chosen(ROOT)
        every = sorted(f'tests/{path.name}' for path in (ROOT / 'tests').glob('test_*.py'))
        self.assertEqual(sorted(run + list(out)), every)
        self.assertFalse(set(run) & set(out))
        self.assertRegex(seen, r'^20\d\d-\d\d-\d\d$')
        self.assertGreater(len(run), len(out))
        self.assertIn('tests/test_windows_tests.py', out)       # this file too: nobody has run it on Windows

    def test_every_entry_says_why_in_the_notes_terms(self):
        out, _ = windows_tests.left_out(ROOT)
        for file, (kind, why) in out.items():
            with self.subTest(file=file):
                if kind == 'fails':
                    self.assertRegex(why, r'^\d+', 'how many failed or ended in an error in that run')
                elif kind == 'not-run':
                    self.assertRegex(why, r'^added 20\d\d-\d\d-\d\d')
                self.assertGreater(len(why), 10)

    def test_the_counts_are_the_runs_own(self):
        """A run on Windows: 45 failures and 94 errors, in 25 files."""
        out, _ = windows_tests.left_out(ROOT)
        counts = [int(re.match(r'\d+', why).group(0)) for kind, why in out.values() if kind == 'fails']
        self.assertEqual((len(counts), sum(counts)), (25, 45 + 94))


class TheProgram(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='windows-tests-'))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        (self.root / 'tests').mkdir()
        (self.root / 'tools' / 'verify').mkdir(parents=True)
        (self.root / 'node-here').mkdir()
        (self.root / 'node-here' / 'node').write_text('#!/bin/sh\n')
        (self.root / 'node-here' / 'node').chmod(0o755)
        self.write('tests/test_a.py', PASSES)
        self.write('tests/test_b.py', FAILS)
        self.write('tests/helper.py', 'raise SystemExit("not a test file: never loaded")\n')
        self.listed([('tests/test_b.py', 'fails', '1: a thing only Linux has')])

    def write(self, path, text):
        (self.root / path).write_text(text)

    def listed(self, entries, seen='2026-11-17'):
        self.write('tools/verify/windows.toml', f'seen = "{seen}"\n' + ''.join(
            f'\n[[left_out]]\nfile = "{file}"\nkind = "{kind}"\nwhy = "{why}"\n' for file, kind, why in entries))

    def run_it(self, *argv):
        env = dict(os.environ, PATH=os.pathsep.join([str(self.root / 'node-here'), os.environ.get('PATH', '')]))
        return subprocess.run([sys.executable, '-c', RUN, str(ROOT / 'tools' / 'verify'), str(self.root), *argv],
                              capture_output=True, text=True, env=env, cwd=self.root)

    def test_every_test_file_runs_but_those_left_out_and_no_node_is_found(self):
        done = self.run_it()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn('Ran 1 test', done.stderr)
        self.assertIn('1 test files run; 1 are left out', done.stdout)
        self.assertIn('tests/test_b.py: 1: a thing only Linux has', done.stdout)
        self.assertIn('every node test', done.stdout)

    def test_a_test_that_fails_fails_the_run_and_a_new_file_runs_from_its_first_day(self):
        self.write('tests/test_c.py', FAILS)
        done = self.run_it()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn('Ran 2 tests', done.stderr)
        self.assertIn('FAIL: test_it (test_c.T.test_it)', done.stderr)

    def test_a_file_that_does_not_load_fails_the_run(self):
        self.write('tests/test_c.py', 'import fcntl_as_only_linux_has_it\n')
        done = self.run_it()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn('fcntl_as_only_linux_has_it', done.stderr)

    def test_a_list_that_names_a_file_that_is_gone_or_gives_no_reason_stops_the_run(self):
        for entries, words in (([('tests/test_gone.py', 'fails', '1: x')], 'is not a test file of this tree any more'),
                               ([('tests/helper.py', 'fails', '1: x')], 'is not a test file of this tree any more'),
                               ([('tests/test_b.py', 'fails', ' ')], 'needs a kind'),
                               ([('tests/test_b.py', 'sometimes', 'now and then')], 'needs a kind'),
                               ([('tests/test_b.py', 'fails', '1: x')] * 2, 'is there twice')):
            with self.subTest(words=words):
                self.listed(entries)
                done = self.run_it()
                self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
                self.assertIn('Nothing was run', done.stderr)
                self.assertIn(words, done.stderr)
                self.assertNotIn('Ran ', done.stderr)

    def test_with_every_file_left_out_nothing_ran_and_that_is_no_pass(self):
        self.listed([('tests/test_a.py', 'not-run', 'added 2026-12-02'), ('tests/test_b.py', 'fails', '1: x')])
        done = self.run_it()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn('No test ran', done.stderr)

    def test_list_says_what_would_run_and_runs_nothing(self):
        done = self.run_it('--list')
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(done.stdout.splitlines()[-1], 'tests/test_a.py')
        self.assertIn('found a fault in on Windows', done.stdout)
        self.assertNotIn('Ran ', done.stderr)

    def test_a_folder_that_holds_a_node_is_taken_off_the_path(self):
        here, plain = str(self.root / 'node-here'), str(self.root / 'tests')
        self.assertEqual(windows_tests.without_node(os.pathsep.join([plain, here, plain])), os.pathsep.join([plain, plain]))
        self.assertEqual(windows_tests.without_node(''), '')


if __name__ == '__main__':
    unittest.main()

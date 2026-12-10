"""tools/verify/windows_tests.py and its list, tools/verify/windows.toml: the list fits the
tests as they are, naming only test files that are there, and every other test file runs."""
from pathlib import Path
import sys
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


if __name__ == '__main__':
    unittest.main()

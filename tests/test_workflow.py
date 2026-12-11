"""The workflows under .github/workflows, read as text: each reads the repository and runs
its tests and no more. Every action is named by the commit it is, the one permission is
to read the files, there is no secret and no step that sends or publishes, and what a
step runs is there. Whether a workflow runs on GitHub this cannot say."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / '.github' / 'workflows'
USES = re.compile(r'^\s*(?:-\s*)?uses:\s*(\S+)(.*)$')
PINNED = re.compile(r'^actions/[a-z-]+@[0-9a-f]{40}$')
RAN = re.compile(r'\bpython3? ((?:tools|tests|deploy|orchestratorgb)/[\w/.-]+\.py)')
# what a workflow that only tests has no word for
NEVER = ('secrets.', 'pull_request_target', 'id-token', 'packages:', 'deployments:', 'gh release', 'git push',
         'twine', 'npm publish', 'docker push', 'upload-artifact', 'curl ', 'wget ', 'scp ', 'ssh ')


def lines(path):
    """The workflow's own lines, its comments left off."""
    return [row.split('  # ')[0].rstrip() if not row.lstrip().startswith('#') else '' for row in path.read_text(encoding='utf-8').splitlines()]


class Workflows(unittest.TestCase):
    def setUp(self):
        self.files = sorted(FOLDER.glob('*.yml')) + sorted(FOLDER.glob('*.yaml'))

    def test_there_is_one_that_runs_the_tests_on_linux_and_on_windows(self):
        self.assertEqual([path.name for path in self.files], ['tests.yml'])
        text = '\n'.join(lines(self.files[0]))
        self.assertRegex(text, r'runs-on: ubuntu-')
        self.assertRegex(text, r'runs-on: windows-')
        self.assertIn('python tools/verify/check.py --no-stamp', text)
        self.assertIn('python tools/verify/windows_tests.py', text)
        for trigger in ('push:', 'pull_request:'):
            self.assertIn(f'\n  {trigger}', text)

    def test_every_action_is_named_by_its_commit_with_its_version_beside_it(self):
        for path in self.files:
            used = [USES.match(row) for row in path.read_text(encoding='utf-8').splitlines()]
            used = [(m.group(1), m.group(2)) for m in used if m]
            self.assertTrue(used, path.name)
            for action, rest in used:
                with self.subTest(file=path.name, action=action):
                    self.assertRegex(action, PINNED)
                    self.assertRegex(rest, r'#\s*v\d+\.\d+\.\d+\s*$')

    def test_its_one_permission_is_to_read_the_files(self):
        for path in self.files:
            rows = lines(path)
            at = [k for k, row in enumerate(rows) if row.startswith('permissions:')]
            self.assertEqual(len(at), 1, f'{path.name}: one permissions block, at the top')
            block = []
            for row in rows[at[0] + 1:]:
                if row and not row.startswith(' '):
                    break
                if row.strip():
                    block.append(row.strip())
            self.assertEqual(block, ['contents: read'])
            self.assertFalse([row for row in rows if re.match(r'\s+permissions:', row)], 'no job widens it')
            self.assertEqual(len([row for row in rows if 'persist-credentials: false' in row]),
                             len([row for row in rows if 'actions/checkout@' in row]), 'no checkout keeps its token')

    def test_it_holds_no_secret_and_sends_nothing(self):
        for path in self.files:
            text = '\n'.join(lines(path))
            for word in NEVER:
                with self.subTest(file=path.name, word=word):
                    self.assertNotIn(word, text)

    def test_what_a_step_runs_is_there(self):
        for path in self.files:
            ran = sorted(set(RAN.findall('\n'.join(lines(path)))))
            self.assertTrue(ran, path.name)
            for file in ran:
                with self.subTest(file=file):
                    self.assertTrue((ROOT / file).is_file())


if __name__ == '__main__':
    unittest.main()

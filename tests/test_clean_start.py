"""tools/clean_start.py: a new repository of one commit from a checkout's HEAD carries
nothing of the history, and leaves the checkout as it was, with no remote added and
nothing pushed; tried on made-up checkouts in a temporary folder. The name and the address
are made up too, the address from a name kept for examples. Nothing here touches this
checkout or a remote."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import clean_start  # noqa: E402

OLD = {**os.environ, 'GIT_AUTHOR_NAME': 'An Earlier Hand', 'GIT_AUTHOR_EMAIL': 'earlier@example.net',
       'GIT_COMMITTER_NAME': 'An Earlier Hand', 'GIT_COMMITTER_EMAIL': 'earlier@example.net',
       'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
NAME, ADDRESS = 'A Person', 'person@example.org'
NOBODY = {'user': '', 'home': '', 'host': ''}
AT_HOME = '.'.join(('192', '168', '7', '20'))          # in parts: this file holds no such address itself


def git(folder, *args, env=OLD):
    return subprocess.run(['git', '-C', str(folder), *args], env=env, check=True, capture_output=True, text=True).stdout.strip()


@unittest.skipUnless(os.name == 'posix', 'a file\'s "may be run" mark is kept only where the system keeps one')
class CleanStart(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='clean-start-'))
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.root = self.folder / 'checkout'
        self.root.mkdir()
        git(self.root, 'init', '-q', '-b', 'main')
        self.write('orchestratorgb/net.py', 'HOST = "127.0.0.1"\nSERIAL = "TAKENOUTLATER"\n')
        self.write('deploy/install.sh', '#!/bin/sh\necho hello\n')
        (self.root / 'deploy' / 'install.sh').chmod(0o755)
        self.write('.gitignore', 'build/\n')
        self.commit('the first of the old commits')
        self.write('orchestratorgb/net.py', 'HOST = "127.0.0.1"\n')
        self.write('README.md', '# The project\n')
        self.commit('the serial is taken out')
        self.write('build/made.bin', 'not tracked\n')           # ignored: it does not go along
        self.dest = self.folder / 'public'
        self.lines = []

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, message):
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', message)

    def make(self, **how):
        return clean_start.make(self.root, how.pop('dest', self.dest), how.pop('name', NAME), how.pop('address', ADDRESS),
                                out=self.lines.append, names=how.pop('names', NOBODY), **how)

    def test_one_commit_holds_heads_files_and_nothing_of_the_history(self):
        before = (git(self.root, 'rev-parse', 'HEAD'), git(self.root, 'status', '--porcelain'))
        self.assertEqual(self.make(), self.dest)
        new = clean_start.clean_env()
        self.assertEqual(git(self.dest, 'rev-parse', 'HEAD^{tree}', env=new), git(self.root, 'rev-parse', 'HEAD^{tree}'))
        self.assertEqual(git(self.dest, 'rev-list', '--all', '--count', env=new), '1')
        self.assertEqual(git(self.dest, 'log', '--format=%an|%ae|%cn|%ce|%s', env=new),
                         f'{NAME}|{ADDRESS}|{NAME}|{ADDRESS}|{clean_start.MESSAGE}')
        self.assertEqual(git(self.dest, 'branch', '--show-current', env=new), 'main')
        self.assertEqual(git(self.dest, 'status', '--porcelain', '--untracked-files=all', env=new), '')
        self.assertEqual(git(self.dest, 'ls-files', '-s', 'deploy/install.sh', env=new)[:6], '100755')
        self.assertFalse((self.dest / 'build').exists())
        # nothing of the old commits is in the new repository: not a commit, not a file as it once was
        objects = git(self.dest, 'cat-file', '--batch-all-objects', '--batch-check=%(objecttype)', env=new).split()
        self.assertEqual(objects.count('commit'), 1)
        everything = subprocess.run(['git', '-C', str(self.dest), 'cat-file', '--batch-all-objects', '--batch'],
                                    env=new, capture_output=True, check=True).stdout
        for gone in (b'TAKENOUTLATER', b'earlier@example.net', b'An Earlier Hand', b'the serial is taken out'):
            self.assertNotIn(gone, everything)
        self.assertEqual((git(self.root, 'rev-parse', 'HEAD'), git(self.root, 'status', '--porcelain')), before)

    def test_it_adds_no_remote_and_says_what_the_person_does_next(self):
        self.make()
        new = clean_start.clean_env()
        self.assertEqual(git(self.dest, 'remote', env=new), '')
        config = (self.dest / '.git' / 'config').read_text()
        for word in ('remote', 'url', 'user', 'email', NAME, ADDRESS):
            self.assertNotIn(word, config)
        said = '\n'.join(self.lines)
        self.assertIn(f'Made: {self.dest}', said)
        self.assertIn('no remote, nothing pushed', said)
        self.assertIn('What you do next yourself', said)
        self.assertIn(f'git -C {self.dest} remote add origin <its address>', said)
        self.assertIn(f'git -C {self.dest} push -u origin main', said)
        self.assertNotIn('Note: the address you gave', said)


if __name__ == '__main__':
    unittest.main()

"""tools/clean_start.py: a new repository of one commit from a checkout's HEAD, tried on
made-up checkouts in a temporary folder. The name and the address are made up too, the
address from a name kept for examples. Nothing here touches this checkout or a remote."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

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
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\nSERIAL = "TAKENOUTLATER"\n')
        self.write('deploy/install.sh', '#!/bin/sh\necho hello\n')
        (self.root / 'deploy' / 'install.sh').chmod(0o755)
        self.write('.gitignore', 'build/\n')
        self.commit('the first of the old commits')
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\n')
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

    def refused(self, words, **how):
        with self.assertRaisesRegex(clean_start.Refused, words):
            self.make(**how)
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), sorted({'checkout', *self.there}))

    there = ()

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

    def test_the_commits_time_is_in_utc_wherever_it_is_made(self):
        with mock.patch.dict(os.environ, {'TZ': 'Pacific/Auckland'}):
            self.make()
        self.assertEqual(git(self.dest, 'log', '--format=%ad|%cd', '--date=format:%z', env=clean_start.clean_env()), '+0000|+0000')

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

    def test_nothing_of_this_pcs_git_settings_gets_in(self):
        hooks = self.folder / 'template' / 'hooks'
        hooks.mkdir(parents=True)
        (hooks / 'pre-commit').write_text('#!/bin/sh\nexit 1\n')
        (hooks / 'pre-commit').chmod(0o755)
        settings = self.folder / 'gitconfig'
        settings.write_text('[user]\n\tname = The Wrong One\n\temail = wrong@example.net\n'
                            f'[init]\n\ttemplateDir = {hooks.parent}\n\tdefaultBranch = trunk\n'
                            '[commit]\n\tgpgsign = true\n[core]\n\tautocrlf = true\n')
        self.there = ('template', 'gitconfig')
        with mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(settings), 'GIT_AUTHOR_NAME': 'The Wrong One',
                                          'GIT_COMMITTER_EMAIL': 'wrong@example.net', 'GIT_AUTHOR_DATE': '2001-01-01T00:00:00+13:00'}):
            self.make()
        new = clean_start.clean_env()
        self.assertEqual(git(self.dest, 'log', '--format=%an|%ae|%cn|%ce|%G?', env=new), f'{NAME}|{ADDRESS}|{NAME}|{ADDRESS}|N')
        self.assertEqual(git(self.dest, 'branch', '--show-current', env=new), 'main')
        self.assertFalse((self.dest / '.git' / 'hooks' / 'pre-commit').exists())
        self.assertNotIn('2001', git(self.dest, 'log', '--format=%ad', env=new))

    def test_a_name_and_an_address_are_asked_for_and_never_guessed(self):
        for argv in (['x'], ['x', '--name', NAME], ['x', '--address', ADDRESS]):
            with self.subTest(argv=argv), mock.patch.object(sys, 'stderr'), self.assertRaises(SystemExit) as stopped:
                clean_start.main(argv)
            self.assertEqual(stopped.exception.code, 2)
        self.refused('the name is empty', name=' ')
        self.refused('the address is empty, or holds a sign', address='a@example.org>\nAuthor: x <y')

    def test_a_folder_that_is_there_or_lies_in_the_checkout_is_refused(self):
        self.dest.mkdir()
        (self.dest / 'kept.txt').write_text('mine\n')
        self.there = ('public',)
        self.refused('is already there')
        self.assertEqual((self.dest / 'kept.txt').read_text(), 'mine\n')
        self.refused('lies inside this checkout', dest=self.root / 'public')
        self.refused('lies inside this checkout', dest=self.root / 'build' / 'public')
        self.refused('is not there', dest=self.folder / 'no' / 'such' / 'public')
        self.assertFalse((self.root / 'public').exists())

    def test_a_checkout_that_is_not_clean_is_refused(self):
        self.write('ledlab/net.py', 'HOST = "127.0.0.2"\n')
        self.refused('this checkout is not clean.*ledlab/net.py')
        git(self.root, 'checkout', '--', 'ledlab/net.py')
        self.write('notes.txt', 'new, not ignored\n')
        self.refused('this checkout is not clean.*notes.txt')
        (self.root / 'notes.txt').unlink()
        self.make()

    def test_a_tree_that_breaks_a_rule_or_fails_the_sweep_makes_no_repository(self):
        self.write('ledlab/net.py', 'HOST = "198.18.0.20"\n')              # the rules: an address in code
        self.commit('an address goes in')
        self.refused('1 thing\\(s\\) in the tree to fix first')
        self.assertIn('STOP no-addresses: ledlab/net.py:1', '\n'.join(self.lines))
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\n')
        self.write('tests/test_x.py', f'FAKE = "{AT_HOME}"\n')            # the sweep: a home network's address in a test
        (self.root / 'photo.jpg').write_bytes(b'\xff\xd8\xff\xe1\x00\x0aExif\0\0\0\0\xff\xda\x00\x02\x00\xff\xd9')
        self.commit('a test address and a photo go in')
        self.lines.clear()
        self.refused('2 thing\\(s\\) in the tree to fix first')
        said = '\n'.join(self.lines)
        self.assertIn('STOP picture-notes: photo.jpg', said)
        self.assertIn('STOP real-address: tests/test_x.py:1', said)

    def test_the_pcs_own_names_are_looked_for_and_what_is_only_asked_does_not_stop_it(self):
        version = '.'.join(('9', '9', '9', '1'))            # a version number that reads as an address; in parts, as above
        self.write('docs/x.md', f'Drivers {version} are installed. The Tower stands on the desk.\n')
        self.commit('a doc')
        names = {'user': 'alexandra', 'home': '/srv/people/alexandra', 'host': 'tower'}
        self.make(names=names)
        said = '\n'.join(self.lines)
        self.assertIn('ASK  this-pc: 1 place(s)', said)
        self.assertIn('0 to fix, 2 to answer', said)        # the version, asked once though the rules and the sweep both ask, and the name
        shutil.rmtree(self.dest)
        self.write('docs/x.md', 'It runs from /srv/people/alexandra/RGB.\n')
        self.commit('the home folder, written out')
        self.refused('1 thing\\(s\\) in the tree to fix first', names=names)

    def test_an_address_the_old_commits_carry_is_pointed_out(self):
        self.make(address='Earlier@Example.net')
        said = '\n'.join(self.lines)
        self.assertIn('Note: the address you gave is one the old commits of this repository carry', said)
        self.assertNotIn('earlier@example.net', said)        # as the old commits write it: looked for, never listed
        self.assertNotIn('An Earlier Hand', said)

    def test_the_command_says_why_nothing_was_made(self):
        self.dest.mkdir()
        with mock.patch.object(clean_start, 'HERE', self.root / 'tools'), mock.patch.object(sys, 'stderr') as said, \
                mock.patch.dict(os.environ):                # main() takes git's own variables out of its environment
            self.assertEqual(clean_start.main([str(self.dest), '--name', NAME, '--address', ADDRESS]), 1)
        self.assertIn('Nothing was made', ''.join(call.args[0] for call in said.write.call_args_list))


if __name__ == '__main__':
    unittest.main()

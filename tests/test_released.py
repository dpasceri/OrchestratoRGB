"""tools/verify/released.py, and the checks that ask it: what git keeps out of a release
(marked export-ignore) is no part of what the checks judge. In a repository made for each
test: what it says is out is what git's own archive leaves out; a marked folder full of
what the checks stop on passes, the same folder unmarked stops; and a key stops in a marked
folder too, by its file's name, by its block, as a token and as the checklist's question.

Every sample the checks must catch is put together from parts, so that this file holds
none and passes the checks it tests."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import checklist  # noqa: E402
import docclaims  # noqa: E402
import released  # noqa: E402
import rules  # noqa: E402
import sweep  # noqa: E402

ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
MARK = '* export-ignore\n'                              # in a folder's own .gitattributes: all it holds
AT_HOME = '.'.join(('192', '168', '7', '20'))           # the kind of address a home router hands out
SOMEONE = 'someone' + '@' + 'mail.somewhere.org'
THEIR_HOME = '/' + 'home' + '/' + 'someone'
KEY_BLOCK = '-----BEGIN OPENSSH PRIV' 'ATE KEY-----'    # the first line of a key block
TOKEN = 'gh' + 'p_' + 'a1B2' * 9                        # the shape of a token a web service hands out
ITEMS = ('[[item]]\nid = "asks-of-the-folder"\npaths = ["tools/kept/*"]\n'
         'check = "A made-up item: any file of the folder asks it."\nwhy = "made up for this test"\n\n'
         '[[item]]\nid = "asks-about-keys"\nanywhere = true\nadded = ["PIN"]\n'
         'check = "A made-up item about what must never be in git: asked of any file."\nwhy = "made up for this test"\n')


def chunk(kind, body=b''):
    return struct.pack('>I', len(body)) + kind + body + bytes(4)


PICTURE_WITH_NOTES = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', bytes(13)) + chunk(b'tEXt', b'Comment\0made here') + chunk(b'IEND')


class MadeUp(unittest.TestCase):
    """A git repository made for each test, with one commit."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='released-test-'))
        self.addCleanup(shutil.rmtree, self.root, True)
        self.git('init', '-q', '-b', 'main')
        self.write('orchestratorgb/__init__.py', '"""The app."""\n')
        self.write('tools/verify/checklist.toml', ITEMS)
        self.commit()

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], env=ENV, check=True, capture_output=True).stdout

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            target.write_bytes(text)
        else:
            target.write_text(text)

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-qm', 'a commit')

    def tracked(self):
        return [name for name in self.git('ls-files', '-z').decode().split('\0') if name]

    def archived(self):
        """The files git's own archive of HEAD holds."""
        listing = subprocess.run(['tar', '-t'], input=self.git('archive', 'HEAD'), capture_output=True, check=True).stdout
        return {name for name in listing.decode().splitlines() if not name.endswith('/')}


class KeptOut(MadeUp):
    def test_what_it_says_is_out_is_what_gits_archive_leaves_out(self):
        """Every way a file is marked or not: by its folder's own mark, deep inside it, taken
        back out by name, in a folder marked whole from above, alone in a folder nothing else
        marks, and with a space in its name."""
        for path in ('kept/a.txt', 'kept/deep/er/b.txt', 'kept/keep.txt', 'kept/two words.txt', 'whole/x/y.txt',
                     'beside/c.txt', 'beside/one.txt'):
            self.write(path, 'x\n')
        self.write('kept/.gitattributes', MARK + 'keep.txt -export-ignore\n')
        self.write('.gitattributes', 'whole export-ignore\nbeside/one.txt export-ignore\n')
        self.commit()
        out = {'kept/a.txt', 'kept/deep/er/b.txt', 'kept/two words.txt', 'kept/.gitattributes', 'whole/x/y.txt', 'beside/one.txt'}
        self.assertEqual(released.kept_out(self.root, self.tracked()), out)
        self.assertEqual(released.kept_out(self.root, self.tracked(), source='HEAD'), out)
        self.assertEqual(self.archived(), set(self.tracked()) - out)
        self.assertIn('kept/keep.txt', self.archived())             # taken back out of the mark: a release holds it
        alone = self.git('check-attr', 'export-ignore', 'whole/x/y.txt').decode()
        self.assertIn('unspecified', alone)                         # git says nothing marks it, asked alone: its folder does

    def test_a_new_file_is_asked_of_the_working_tree(self):
        self.write('kept/.gitattributes', MARK)
        self.commit()
        self.write('kept/not in git yet.txt', 'x\n')
        self.write('beside/new.txt', 'x\n')
        self.assertEqual(released.kept_out(self.root, ['kept/not in git yet.txt', 'kept/never written.txt', 'beside/new.txt']),
                         {'kept/not in git yet.txt', 'kept/never written.txt'})

    def test_a_mark_counts_for_a_file_in_git_once_the_mark_is_staged(self):
        """A release reads the commit's marks, and the commit to come is the index: a mark
        that is only on the disk keeps no file of git's out yet."""
        self.write('kept/a.txt', 'x\n')
        self.commit()
        self.write('kept/.gitattributes', MARK)
        self.assertEqual(released.kept_out(self.root, ['kept/a.txt']), set())
        self.git('add', 'kept/.gitattributes')
        self.assertEqual(released.kept_out(self.root, ['kept/a.txt']), {'kept/a.txt'})

    def test_a_mark_git_ignores_keeps_nothing_out_once_its_files_are_in_git(self):
        """A .gitattributes that git ignores is in no commit, so no release reads it."""
        self.write('.gitignore', '.gitattributes\n')
        self.write('kept/.gitattributes', MARK)
        self.write('kept/a.txt', 'x\n')
        self.commit()
        self.assertEqual(released.kept_out(self.root, ['kept/a.txt']), set())
        self.assertIn('kept/a.txt', self.archived())

    def test_a_commit_is_asked_by_the_marks_it_has(self):
        self.write('kept/a.txt', 'x\n')
        self.commit()
        before = self.git('rev-parse', 'HEAD').decode().strip()
        self.write('kept/.gitattributes', MARK)
        self.commit()
        self.assertEqual(released.kept_out(self.root, ['kept/a.txt'], source=before), set())
        self.assertEqual(released.kept_out(self.root, ['kept/a.txt'], source='HEAD'), {'kept/a.txt'})

    def test_nothing_asked_is_nothing_out_and_a_tree_without_git_cannot_be_asked(self):
        bare = Path(tempfile.mkdtemp(prefix='released-no-git-'))
        self.addCleanup(shutil.rmtree, bare, True)
        (bare / '.gitattributes').write_text(MARK)
        with mock.patch.dict(os.environ, {'GIT_CEILING_DIRECTORIES': str(bare.parent)}):     # no repository above counts
            self.assertEqual(released.kept_out(bare, []), set())
            with self.assertRaises(subprocess.CalledProcessError):
                released.kept_out(bare, ['a.txt'])


class TheChecks(MadeUp):
    """The folder tools/kept/, in the code's own place so that every rule would speak, full of
    what the checks stop on: an address in code, somebody's e-mail and home folder, a picture
    with notes, a doc that names a file nobody wrote."""

    def fill(self, marked):
        self.write('tools/kept/own.py', f'HOST = "{AT_HOME}"\n')
        self.write('tools/kept/page.md', f'Sent by {SOMEONE}, kept in {THEIR_HOME}/notes.\n\n'
                                         'Run `tools/kept/never_written.py` first.\n')
        self.write('tools/kept/shot.png', PICTURE_WITH_NOTES)
        if marked:
            self.write('tools/kept/.gitattributes', MARK)

    def stops(self):
        """What each check stops on, or asks: the rules and the sweep as (rule, file), the docs'
        claims by the claim, the checklist by its item."""
        return {'rules': sorted({(f['rule'], f['path']) for f in rules.check(self.root) if f['level'] == 'stop'}),
                'sweep': sorted({(f['rule'], f['path']) for f in sweep.check(self.root) if f['level'] == 'stop'}),
                'docs': sorted({f['claim'] for f in docclaims.check(self.root, ['tools/kept/page.md'])}),
                'checklist': [item['id'] for item in checklist.matching(self.root)]}

    def test_a_marked_folder_full_of_what_the_checks_stop_on_passes(self):
        self.fill(marked=True)
        self.assertEqual(self.stops(), {'rules': [], 'sweep': [], 'docs': [], 'checklist': []})
        self.commit()                                       # and the same once it is in git, the whole tree read
        self.assertEqual([f for f in rules.whole(self.root) if f['level'] == 'stop'], [])
        self.assertEqual(sweep.check(self.root), [])
        self.assertEqual(docclaims.check(self.root), [])
        change = checklist.changes_of_commit(self.root, 'HEAD')
        self.assertEqual(checklist.kept_out(self.root, change, 'HEAD'), set(change))
        self.assertEqual(self.archived(), {'orchestratorgb/__init__.py', 'tools/verify/checklist.toml'})

    def test_the_same_folder_unmarked_stops(self):
        self.fill(marked=False)
        self.assertEqual(self.stops(), {
            'rules': [('no-addresses', 'tools/kept/own.py')],
            'sweep': [('home-folder', 'tools/kept/page.md'), ('mail-address', 'tools/kept/page.md'),
                      ('picture-notes', 'tools/kept/shot.png'), ('real-address', 'tools/kept/own.py')],
            'docs': ['tools/kept/never_written.py'],
            'checklist': ['asks-of-the-folder']})
        self.commit()
        change = checklist.changes_of_commit(self.root, 'HEAD')
        self.assertEqual(sorted(change), ['tools/kept/own.py', 'tools/kept/page.md', 'tools/kept/shot.png'])
        self.assertEqual(checklist.kept_out(self.root, change, 'HEAD'), set())

    def test_a_key_stops_in_a_marked_folder_too(self):
        """No key is ever put in a commit, in a release or not: a file named like a key's, a
        private key block and a token are looked for in a marked file as in any other."""
        self.fill(marked=True)
        self.write('tools/kept/beat.key', 'x\n')
        self.write('tools/kept/players/one.key', 'x\n')
        self.write('tools/kept/keys.md', f'It began:\n\n    {KEY_BLOCK}\n')
        self.write('tools/kept/said.txt', f'the service answered {TOKEN} that day\n')
        found = self.stops()
        self.assertEqual(found['rules'], [('no-keys-in-git', 'tools/kept/beat.key'), ('no-keys-in-git', 'tools/kept/keys.md'),
                                          ('no-keys-in-git', 'tools/kept/players/one.key')])
        self.assertEqual(found['sweep'], [('token', 'tools/kept/said.txt')])
        self.assertEqual(found['docs'], [])
        # a file named like a key's is never said to be out of a release: nothing passes it over
        self.assertEqual(checklist.kept_out(self.root, ['tools/kept/beat.key', 'tools/kept/players/one.key', 'tools/kept/own.py']),
                         {'tools/kept/own.py'})

    def test_the_question_about_keys_is_asked_of_a_marked_file_too(self):
        """An item that says `anywhere` guards what must never be in git, so a marked file
        fires it; an item about what a release holds is not fired by one."""
        self.fill(marked=True)
        self.write('tools/kept/said.md', 'The PIN the other PC typed began with a four.\n')
        self.assertEqual(self.stops()['checklist'], ['asks-about-keys'])
        (self.root / 'tools/kept/.gitattributes').unlink()
        self.assertEqual(self.stops()['checklist'], ['asks-of-the-folder', 'asks-about-keys'])

    def test_a_commit_is_asked_its_questions_by_the_marks_it_had(self):
        """checklist.py --commit reads the marks of the commit it is asked about, whatever
        the working tree marks now."""
        self.fill(marked=True)
        self.commit()
        self.git('rm', '-q', 'tools/kept/.gitattributes')
        self.commit()

        def fired(commit):
            said = subprocess.run([sys.executable, str(ROOT / 'tools' / 'verify' / 'checklist.py'), '--commit', commit],
                                  cwd=self.root, env=ENV, capture_output=True, text=True, timeout=120)
            return said.stdout.splitlines()[0]

        self.assertTrue(fired('HEAD~1').startswith('0 of 2 items fire'), fired('HEAD~1'))     # marked then: passed over
        self.assertTrue(fired('HEAD').startswith('1 of 2 items fire'), fired('HEAD'))         # the mark's own removal

    def test_a_marked_link_is_never_read_through_and_what_cannot_be_read_is_said(self):
        self.fill(marked=True)
        outside = Path(tempfile.mkdtemp(prefix='released-outside-'))
        self.addCleanup(shutil.rmtree, outside, True)
        (outside / 'said.txt').write_text(f'{TOKEN}\n')
        os.symlink(outside / 'said.txt', self.root / 'tools/kept/link.txt')
        self.assertEqual(sweep.check(self.root), [])
        self.write('tools/kept/blob.dat', b'\xff\xfe' + TOKEN.encode())
        self.assertEqual([(f['rule'], f['level'], f['path']) for f in sweep.check(self.root)],
                         [('not-read', 'ask', 'tools/kept/blob.dat')])

    def test_a_file_too_big_for_git_is_asked_about_in_a_marked_folder_too(self):
        self.fill(marked=True)
        self.write('tools/kept/log.txt', 'a line of a log\n' * 70000)
        self.assertEqual([(f['rule'], f['level'], f['path']) for f in rules.check(self.root)],
                         [('big-file', 'ask', 'tools/kept/log.txt')])

    def test_no_doc_leans_on_a_file_no_release_holds(self):
        self.fill(marked=True)
        self.write('docs/page.md', 'The address is set in `tools/kept/own.py`.\n')
        leaning = [f['claim'] for f in docclaims.check(self.root, ['docs/page.md'])]
        self.assertEqual(leaning, ['tools/kept/own.py'])
        (self.root / 'tools/kept/.gitattributes').unlink()
        self.assertEqual(docclaims.check(self.root, ['docs/page.md']), [])

    def test_a_marked_doc_is_none_of_the_trees_docs(self):
        self.fill(marked=True)
        self.write('docs/page.md', 'A page.\n')
        self.commit()
        self.assertEqual(docclaims.Tree(self.root).docs, ['docs/page.md'])
        self.git('rm', '-q', 'tools/kept/.gitattributes')
        self.assertEqual(docclaims.Tree(self.root).docs, ['docs/page.md', 'tools/kept/page.md'])

    def test_a_tree_walked_without_git_is_taken_whole(self):
        """A copy with no git in it cannot be asked what a release leaves out: all it holds
        is the tree's, the marked folder too."""
        self.fill(marked=True)
        copy = Path(tempfile.mkdtemp(prefix='released-copy-')) / 'tree'
        self.addCleanup(shutil.rmtree, copy.parent, True)
        shutil.copytree(self.root, copy, ignore=shutil.ignore_patterns('.git'))
        self.assertIn('tools/kept/own.py', docclaims.Tree(copy).files)
        self.assertNotIn('tools/kept/own.py', docclaims.Tree(self.root).files)

    def test_a_copy_without_git_is_not_asked_of_the_repository_it_lies_in(self):
        """A tree with no git of its own, lying inside a marked folder of another repository:
        that repository's marks are not its own, and its doc is read."""
        self.fill(marked=True)
        self.write('tools/kept/copy/orchestratorgb/__init__.py', '"""The app."""\n')
        self.write('tools/kept/copy/docs/page.md', 'A page.\n')
        self.assertEqual(docclaims.scan(self.root / 'tools/kept/copy', ['docs/page.md']).docs, 1)
        self.assertEqual(docclaims.scan(self.root, ['tools/kept/copy/docs/page.md']).docs, 0)


class TheSummary(MadeUp):
    """check.py run whole: a change in a marked folder that the rules would stop passes, and
    the summary says what was passed over; unmarked, the same change fails the check."""

    def checked(self):
        folder = Path(tempfile.mkdtemp(prefix='released-check-'))
        self.addCleanup(shutil.rmtree, folder, True)
        out = folder / 'check.json'
        done = subprocess.run([sys.executable, str(ROOT / 'tools' / 'verify' / 'check.py'), '--here', '--root', str(self.root),
                               '--no-stamp', '--no-pc-tests', '--jobs', '2', '--json', str(out)], capture_output=True, text=True,
                              timeout=600, env=dict(os.environ, TMPDIR=str(folder)))
        return done.returncode, done.stdout, json.loads(out.read_text())

    def test_the_check_passes_over_a_marked_change_and_says_so(self):
        self.write('tests/test_ok.py', 'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n'
                                       '        self.assertEqual(1 + 1, 2)\n')
        self.commit()
        self.write('tools/kept/own.py', f'HOST = "{AT_HOME}"\n')
        code, said, result = self.checked()
        self.assertEqual((code, result['ok'], result['passed_over']), (1, False, []), said[-600:])
        self.assertEqual([(f['rule'], f['path']) for f in result['rules'] if f['level'] == 'stop'],
                         [('no-addresses', 'tools/kept/own.py')])
        self.write('tools/kept/.gitattributes', MARK)
        code, said, result = self.checked()
        self.assertEqual((code, result['ok']), (0, True), said[-600:])
        self.assertEqual(result['passed_over'], ['tools/kept/.gitattributes', 'tools/kept/own.py'])
        self.assertIn('note: 2 changed file(s) are kept out of a release by git (export-ignore)', said)
        self.assertEqual(result['checklist_questions'], [])


if __name__ == '__main__':
    unittest.main()

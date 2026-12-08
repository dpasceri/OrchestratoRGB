"""tools/verify/stamp.py: the commit's Verified line and the check gate, in a
repository of their own made for each test (never this one)."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import stamp  # noqa: E402

ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}


class Repo:
    def __init__(self, folder):
        self.root = Path(folder)
        self.git('init', '-q', '-b', 'main')
        self.write('ledlab/a.py', 'A = 1\n')
        self.write('ledlab/b.py', 'B = 1\n')
        self.write('docs/n.md', 'note\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')

    def git(self, *args, check=True, input=None):
        return subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, text=True,
                              env=ENV, check=check, input=input)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit_tree(self):
        return self.git('write-tree').stdout.strip()


class Stamps(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix='stamp-test-')
        self.repo = Repo(self.folder)
        os.environ.update({k: ENV[k] for k in ('GIT_CONFIG_GLOBAL', 'GIT_CONFIG_NOSYSTEM')})

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def check(self, ok=True, view=None):
        return stamp.record(self.repo.root, 'check', ok, '12 tests', view=view)

    def test_nothing_checked_says_none(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.git('add', 'ledlab/a.py')
        value, facts = stamp.line(self.repo.root)
        self.assertEqual(value, 'none')
        self.assertTrue(stamp.reasons_to_stop(value, facts))

    def test_checked_content_says_passed(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.check()
        self.repo.git('add', 'ledlab/a.py')
        value, facts = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed '), value)
        self.assertIn('(12 tests)', value)
        self.assertEqual(stamp.reasons_to_stop(value, facts), [])

    def test_a_failed_check_is_said_and_stops(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.check(ok=False)
        self.repo.git('add', 'ledlab/a.py')
        value, facts = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check FAILED'), value)
        self.assertTrue(any('failed' in why for why in stamp.reasons_to_stop(value, facts)))

    def test_the_newest_check_of_the_same_content_wins(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.check(ok=False)
        self.check(ok=True)
        self.repo.git('add', 'ledlab/a.py')
        self.assertTrue(stamp.line(self.repo.root)[0].startswith('check passed'))

    def test_a_file_changed_after_the_check_makes_it_partial(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('ledlab/b.py', 'B = 2\n')
        self.check()
        self.repo.write('ledlab/b.py', 'B = 3\n')
        self.repo.git('add', '-A')
        value, facts = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check partial'), value)
        self.assertIn('ledlab/b.py', value)
        self.assertEqual(facts['partial'], ['ledlab/b.py'])
        self.assertTrue(stamp.reasons_to_stop(value, facts))

    def test_a_commit_of_some_files_is_covered_and_says_what_stood_beside(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('ledlab/b.py', 'B = 2\n')
        self.check()
        self.repo.git('add', 'ledlab/a.py')          # b.py stays uncommitted
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed'), value)
        self.assertIn('beside 1 uncommitted change', value)

    def test_a_new_file_and_a_deleted_one_are_matched_too(self):
        self.repo.write('tests/new.py', 'x = 1\n')
        (self.repo.root / 'docs/n.md').unlink()
        self.check()
        self.repo.git('add', '-A')
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed'), value)

    def test_content_that_changed_while_the_check_ran_is_not_covered(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        view = stamp.begin(self.repo.root)
        self.repo.write('ledlab/a.py', 'A = 3\n')       # edited by someone mid-run
        self.check(view=view)
        self.repo.git('add', 'ledlab/a.py')
        self.assertFalse(stamp.line(self.repo.root)[0].startswith('check passed'))
        self.repo.write('ledlab/a.py', 'A = 2\n')       # neither the start's nor the end's content counts
        self.repo.git('add', 'ledlab/a.py')
        self.assertFalse(stamp.line(self.repo.root)[0].startswith('check passed'))

    def test_a_commit_made_after_another_session_committed_is_still_matched(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('docs/n.md', 'theirs\n')
        self.check()
        self.repo.git('commit', '-qm', 'theirs', '--', 'docs/n.md')     # HEAD moves on
        self.repo.git('add', 'ledlab/a.py')
        self.assertTrue(stamp.line(self.repo.root)[0].startswith('check passed'))

    def test_a_check_that_ran_on_another_head_says_so(self):
        # A commit made after another session's commit landed does not say plain "check
        # passed": the check never ran on the commit it stands on.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.check()
        self.repo.git('add', 'ledlab/a.py')
        self.assertNotIn('HEAD', stamp.line(self.repo.root)[0])           # on its own HEAD: nothing to say
        self.repo.write('docs/n.md', 'theirs\n')
        self.repo.git('commit', '-qm', 'theirs', '--', 'docs/n.md')     # another session's commit lands after the check
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed'), value)        # it saw all this commit carries
        self.assertIn('[on an older HEAD]', value)
        # A HEAD that is not even under this commit's parent, as after a reset:
        self.repo.write('docs/n.md', 'mine\n')
        self.repo.git('commit', '-qm', 'mine', '--', 'docs/n.md')
        self.check()                                                     # on 'mine'
        self.repo.git('reset', '-q', 'HEAD~1')
        self.repo.git('add', 'ledlab/a.py')
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed'), value)
        self.assertIn('[on another HEAD]', value)

    def test_one_checks_own_commits_in_parts_are_not_on_an_older_head(self):
        # One check, then the session's own two commits of what it saw (as whenever
        # tools/verify goes in a commit of its own): the second does not say "[on an older
        # HEAD]", as if another session's had landed.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('ledlab/b.py', 'B = 2\n')
        self.repo.write('docs/n.md', 'theirs\n')                         # another session's edit, in the check's sight
        self.check()
        self.repo.git('commit', '-qm', 'first part', '--', 'ledlab/a.py')
        self.repo.git('commit', '-qm', 'theirs', '--', 'docs/n.md')      # lands as the check saw it
        self.repo.git('add', 'ledlab/b.py')
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed'), value)
        self.assertNotIn('HEAD', value)                                  # the check saw all this commit stands on
        self.repo.git('reset', '-q')
        # A commit of content the check never saw lands between: now it is said.
        self.repo.write('docs/n.md', 'theirs, later\n')
        self.repo.git('commit', '-qm', 'theirs again', '--', 'docs/n.md')
        self.repo.git('add', 'ledlab/b.py')
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check passed'), value)
        self.assertIn('; on an older HEAD]', value)                     # beside the doc it saw, now another

    def test_a_check_of_part_of_the_tree_is_matched_on_that_part_and_names_it(self):
        # A check that sees part of the tree (the live services
        # load ledlab/) vouches for that part, and a commit of its files with a test or a
        # doc beside them still gets its line, which names the part.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('ledlab/b.py', 'B = 2\n')
        self.repo.write('docs/n.md', 'note 2\n')
        self.repo.write('tests/test_a.py', 'T = 2\n')
        held = json.loads(stamp.record(self.repo.root, 'live', True, '95 fps', scope=('ledlab/', ['ledlab/'])).read_text())
        self.assertEqual(held['scope'], {'name': 'ledlab/', 'paths': ['ledlab/']})
        # Outside the part nothing is taken as seen, by a reader that knows no parts either.
        self.assertEqual((held['changed']['docs/n.md'], held['changed']['tests/test_a.py']), ('unseen', 'unseen'))
        when = time.strftime('%H:%M', time.localtime(held['when']))

        def say(*paths):
            self.repo.git('add', '--', *paths)
            try:
                return stamp.line(self.repo.root)
            finally:
                self.repo.git('reset', '-q')
        value, facts = say('ledlab/a.py', 'ledlab/b.py', 'docs/n.md', 'tests/test_a.py')
        # what is outside its part no check saw, and the line says so (else a page file and
        # the viewer's Python would read "page passed", and the gate stop nothing)
        self.assertEqual(value, f'live passed {when} (ledlab/: 95 fps); not seen: docs/n.md, tests/test_a.py')
        self.assertEqual((facts['stages'], facts['failed'], facts['unseen']), ({'live': True}, [], ['docs/n.md', 'tests/test_a.py']))
        self.assertTrue(any('no check saw docs/n.md, tests/test_a.py' in why for why in stamp.reasons_to_stop(value, facts)))
        self.assertEqual(say('ledlab/a.py', 'ledlab/b.py')[0], f'live passed {when} (ledlab/: 95 fps)')
        self.assertEqual(stamp.reasons_to_stop(*say('ledlab/a.py', 'ledlab/b.py')), [])
        self.assertEqual(say('docs/n.md', 'tests/test_a.py')[0], 'none')       # nothing of its part: no word
        # Beside: only what stood in its part counts (ledlab/b.py, not the doc or the test).
        self.assertEqual(say('ledlab/a.py', 'docs/n.md')[0],
                         f'live passed {when} (ledlab/: 95 fps) [beside 1 uncommitted change]; not seen: docs/n.md')
        # A file of its part changed since: no line for it, as before.
        self.repo.write('ledlab/b.py', 'B = 3\n')
        self.assertEqual(say('ledlab/a.py', 'ledlab/b.py')[0], 'none')
        # Files outside every part are the whole-tree checks' to judge.
        self.check()
        value, _ = say('ledlab/a.py', 'tests/test_a.py')
        self.assertTrue(value.startswith('check passed'), value)
        self.assertIn(f'; live passed {when} (ledlab/: 95 fps) [beside 1 uncommitted change]', value)

    def test_a_live_or_page_stamp_from_before_parts_vouches_for_its_part_alone(self):
        # A live stamp written before stamps had parts vouches for its part alone: matched on
        # the whole tree, it would have a commit of a doc and a test read "live passed".
        self.repo.write('docs/n.md', 'note 2\n')
        self.repo.write('tests/test_a.py', 'T = 2\n')
        self.repo.write('ledlab/a.py', 'A = 2\n')
        for stage in ('live', 'page'):
            path = stamp.record(self.repo.root, stage, True, 'as an old tool wrote it')
            held = json.loads(path.read_text())
            held.pop('scope', None)                                    # as one written before parts
            held['changed'] = {name: blob for name, blob in stamp.begin(self.repo.root)['changed'].items()}     # all as seen
            path.write_text(json.dumps(held))
        self.repo.git('add', 'docs/n.md', 'tests/test_a.py')
        self.assertEqual(stamp.line(self.repo.root)[0], 'none')
        self.repo.git('add', 'ledlab/a.py')
        value, _ = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('live passed '), value)
        self.assertIn('(ledlab/: as an old tool wrote it)', value)
        self.assertNotIn('page', value)                                  # an old page stamp: for no file it can name
        self.assertTrue(value.endswith('; not seen: docs/n.md, tests/test_a.py'), value)

    def test_a_commit_between_is_judged_on_the_checks_own_part_alone(self):
        # Two parts of the rule for "[on an older HEAD]" (without this test either could be
        # taken out with every other test passing): a commit landing between
        # that changes only what is outside a check's part says nothing of its HEAD, and a
        # file this commit carries itself is never one the check had to see as it was.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        stamp.record(self.repo.root, 'live', True, '95 fps', scope=('ledlab/', ['ledlab/']))
        self.repo.write('docs/n.md', 'theirs\n')
        self.repo.git('commit', '-qm', 'another session: a doc', '--', 'docs/n.md')
        self.repo.git('add', 'ledlab/a.py')
        value, _ = stamp.line(self.repo.root)
        self.assertRegex(value, r'^live passed \d\d:\d\d \(ledlab/: 95 fps\)$')
        self.repo.git('reset', '-q')
        # commit, edit, check again, amend: the check stood on the commit being replaced
        self.repo.write('ledlab/b.py', 'B = 2\n')
        self.repo.git('commit', '-qm', 'first', '--', 'ledlab/a.py', 'ledlab/b.py')
        first = self.repo.git('rev-parse', 'HEAD').stdout.strip()
        self.repo.write('ledlab/a.py', 'A = 3\n')
        self.check()
        self.repo.git('add', 'ledlab/a.py')
        parent, replaces = stamp.standing(self.repo.root, 'commit', first)
        value, _ = stamp.line(self.repo.root, parent=parent, replaces=replaces)
        self.assertRegex(value, r'^check passed \d\d:\d\d \(12 tests\)')
        self.assertNotIn('HEAD]', value)

    def test_a_failed_check_then_an_edit_says_it_failed(self):
        # Not "check partial: 1 of 2 files as checked" with no word that the check had failed.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('ledlab/b.py', 'B = 2\n')
        self.check(ok=False)
        self.repo.write('ledlab/b.py', 'B = 3\n')
        self.repo.git('add', '-A')
        value, facts = stamp.line(self.repo.root)
        self.assertTrue(value.startswith('check partial'), value)
        self.assertIn('1 of 2 files as checked, and it FAILED (12 tests; not: ledlab/b.py)', value)
        self.assertEqual((facts['failed'], facts['partial']), (['check'], ['ledlab/b.py']))
        self.assertTrue(any('failed' in why for why in stamp.reasons_to_stop(value, facts)))
        # One that passed says nothing of the kind.
        self.check(ok=True)
        self.repo.write('ledlab/b.py', 'B = 4\n')
        self.repo.git('add', '-A')
        value, facts = stamp.line(self.repo.root)
        self.assertNotIn('FAILED', value)
        self.assertEqual(facts['failed'], [])

    def test_changing_the_checks_with_the_app_is_stopped(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('tools/verify/rules.py', 'RULES = []\n')
        self.check()
        self.repo.git('add', '-A')
        value, facts = stamp.line(self.repo.root)
        self.assertTrue(facts['judge_and_app'])
        self.assertTrue(any('commit of its own' in why for why in stamp.reasons_to_stop(value, facts)))
        self.assertIn('by checks changed in the tree', value)

    def test_a_stamp_from_heads_checks_is_not_marked(self):
        self.repo.write('tools/verify/rules.py', 'RULES = []\n')
        stamp.record(self.repo.root, 'check', True, 'ok', judge='HEAD')
        self.repo.git('add', '-A')
        value, facts = stamp.line(self.repo.root)
        self.assertNotIn('changed in the tree', value)
        self.assertFalse(facts['judge_and_app'])

    def test_stages_are_said_in_order(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        stamp.record(self.repo.root, 'live', True, '95 fps')
        self.check()
        self.repo.git('add', 'ledlab/a.py')
        value, _ = stamp.line(self.repo.root)
        self.assertLess(value.index('check passed'), value.index('live passed'))

    def test_old_stamps_are_dropped(self):
        folder = stamp._folder(self.repo.root) / 'stamps'
        for _ in range(stamp.KEEP + 5):
            self.check()
        self.assertEqual(len(list(folder.glob('*.json'))), stamp.KEEP)


class Hooks(unittest.TestCase):
    """The launchers in .git/hooks, run by git itself, with stamp.py as the made-up
    repository's HEAD has it."""

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix='stamp-hooks-')
        self.repo = Repo(self.folder)
        self.repo.write('tools/verify/stamp.py', (ROOT / 'tools/verify/stamp.py').read_text())
        self.repo.write('tools/verify/gate.txt', 'observe\n')
        self.repo.git('add', '-A')
        self.repo.git('commit', '-qm', 'the checks', '--no-verify')
        stamp.install(self.repo.root)

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def message(self):
        return self.repo.git('log', '-1', '--format=%B').stdout

    def mode(self, word):
        self.repo.write('tools/verify/gate.txt', word + '\n')
        self.repo.git('commit', '-qm', 'gate ' + word, '--', 'tools/verify/gate.txt')

    def log(self):
        path = stamp._folder(self.repo.root) / 'gate.log'
        return [json.loads(row) for row in path.read_text().splitlines()] if path.exists() else []

    def test_every_commit_gets_its_line_beside_other_trailers(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        stamp.record(self.repo.root, 'check', True, '3 tests')
        self.repo.git('commit', '-q', '-F', '-', '--', 'ledlab/a.py',
                      input='A is two\n\nBody.\n\nCo-Authored-By: someone <s@x>\n')
        text = self.message()
        self.assertIn('Verified: check passed', text)
        self.assertIn('Co-Authored-By: someone <s@x>', text)
        trailers = self.repo.git('interpret-trailers', '--parse', input=text).stdout
        self.assertIn('Verified:', trailers)          # one trailer block, not a stray line

    def test_an_unchecked_commit_says_none_and_observe_lets_it_go(self):
        self.repo.write('ledlab/a.py', 'A = 2\n')
        done = self.repo.git('commit', '-qm', 'unchecked', '--', 'ledlab/a.py', check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('Verified: none', self.message())
        self.assertEqual(self.log()[-1]['outcome'], 'would stop')

    def test_the_committers_own_line_is_kept(self):
        self.repo.write('docs/n.md', 'note 2\n')
        self.repo.git('commit', '-q', '-m', 'notes', '-m', 'Verified: none (notes only)', '--', 'docs/n.md')
        text = self.message()
        self.assertIn('Verified: none (notes only)', text)
        self.assertEqual(text.count('Verified:'), 1)
        self.assertEqual(self.log()[-1]['outcome'], 'passed')

    def test_the_committers_own_line_in_its_own_paragraph_becomes_the_trailer(self):
        self.repo.write('docs/n.md', 'note 3\n')
        self.repo.git('commit', '-q', '-F', '-', '--', 'docs/n.md',
                      input='Notes\n\nBody.\n\nVerified: none (notes only)\n\nCo-Authored-By: someone <s@x>\n')
        text = self.message()
        trailers = self.repo.git('interpret-trailers', '--parse', input=text).stdout
        self.assertIn('Verified: none (notes only)', trailers)
        self.assertIn('Co-Authored-By: someone <s@x>', trailers)
        self.assertEqual(text.count('Verified:'), 1)

    def test_an_amend_with_new_content_gets_a_line_of_its_own(self):
        # `git commit --amend` after an edit does not keep the old "check passed" on content
        # no check has seen.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        stamp.record(self.repo.root, 'check', True, '3 tests')
        self.repo.git('commit', '-qm', 'A is two', '--', 'ledlab/a.py')
        self.assertIn('Verified: check passed', self.message())
        self.repo.git('commit', '-q', '--amend', '--no-edit')             # the same content again: its line holds
        self.assertIn('Verified: check passed', self.message())
        self.assertEqual(self.log()[-1]['outcome'], 'passed')
        self.repo.write('ledlab/b.py', 'B = 2\n')                        # an edit no check saw, amended in
        self.repo.git('commit', '-q', '--amend', '--no-edit', '--', 'ledlab/b.py')
        text = self.message()
        self.assertNotIn('check passed', text)
        # The amended commit is judged whole, against the commit under it: a.py as checked, b.py not.
        self.assertIn('Verified: check partial', text)
        self.assertIn('1 of 2 files as checked (not: ledlab/b.py)', text)
        self.assertEqual(text.count('Verified:'), 1)
        self.assertEqual(self.log()[-1]['outcome'], 'would stop')
        self.assertIn('changed after the check: ledlab/b.py', self.log()[-1]['why'])

    def test_a_new_commit_with_heads_message_is_judged_on_what_it_changes(self):
        # `git commit -C HEAD` is told to the hooks just as an amend is, and judged as an amend
        # alone, a file it put back as HEAD's parent had it would not be counted. A check, then
        # a.py put back with no check after:
        self.repo.write('ledlab/a.py', 'A = 2\n')
        self.repo.write('ledlab/b.py', 'B = 2\n')
        stamp.record(self.repo.root, 'check', True, '3 tests')
        self.repo.git('commit', '-qam', 'A and B are two')
        self.repo.write('docs/n.md', 'note 2\n')
        stamp.record(self.repo.root, 'check', True, '4 tests')
        self.repo.write('ledlab/a.py', 'A = 1\n')                        # after the check
        self.repo.git('commit', '-q', '-C', 'HEAD', '-a')
        self.assertEqual(self.repo.git('rev-list', '--count', 'HEAD').stdout.strip(), '4')     # a new commit, not an amend
        text = self.message()
        self.assertNotIn('check passed', text)                          # it said so
        self.assertIn('not: ledlab/a.py', text)
        self.assertEqual(self.log()[-1]['outcome'], 'would stop')
        self.assertIn('changed after the check: ledlab/a.py', self.log()[-1]['why'])

    def test_a_new_commit_with_heads_message_that_undoes_it_is_not_nothing(self):
        # The same: a commit with -C HEAD that put back HEAD's one change read "none
        # (nothing changed)" and passed the gate.
        self.repo.write('ledlab/a.py', 'A = 2\n')
        stamp.record(self.repo.root, 'check', True, '3 tests')
        self.repo.git('commit', '-qm', 'A is two', '--', 'ledlab/a.py')
        self.repo.write('ledlab/a.py', 'A = 1\n')
        self.repo.git('commit', '-q', '-C', 'HEAD', '-a')
        self.assertIn('Verified: none\n', self.message())
        self.assertEqual(self.log()[-1]['outcome'], 'would stop')
        # An amend of the same commit is told alike, and still holds when nothing changed.
        self.repo.git('commit', '-q', '--amend', '--no-edit')
        self.assertIn('Verified: none\n', self.message())

    def test_enforce_stops_twice_then_lets_through(self):
        self.mode('enforce')
        self.repo.write('ledlab/a.py', 'A = 2\n')
        for _ in range(2):
            done = self.repo.git('commit', '-qm', 'unchecked', '--', 'ledlab/a.py', check=False)
            self.assertNotEqual(done.returncode, 0)
            self.assertIn('stopped by the check gate', done.stderr)
        done = self.repo.git('commit', '-qm', 'unchecked', '--', 'ledlab/a.py', check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('let through after two stops', self.message())

    def test_enforce_lets_checked_content_through_at_once(self):
        self.mode('enforce')
        self.repo.write('ledlab/a.py', 'A = 2\n')
        stamp.record(self.repo.root, 'check', True, '3 tests')
        done = self.repo.git('commit', '-qm', 'checked', '--', 'ledlab/a.py', check=False)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_the_gate_reads_heads_mode_not_the_trees(self):
        self.mode('enforce')
        self.repo.write('tools/verify/gate.txt', 'off\n')        # edited, not committed
        self.repo.write('ledlab/a.py', 'A = 2\n')
        done = self.repo.git('commit', '-qm', 'unchecked', '--', 'ledlab/a.py', check=False)
        self.assertNotEqual(done.returncode, 0)

    def test_a_broken_stamp_in_head_never_holds_up_a_commit(self):
        self.repo.write('tools/verify/stamp.py', 'raise SystemExit(5)\n')
        self.repo.git('commit', '-qm', 'broken', '--no-verify', '--', 'tools/verify/stamp.py')
        self.repo.write('ledlab/a.py', 'A = 2\n')
        done = self.repo.git('commit', '-qm', 'after', '--', 'ledlab/a.py', check=False)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_somebody_elses_hook_is_not_replaced(self):
        hook = Path(self.repo.git('rev-parse', '--git-path', 'hooks').stdout.strip())
        hook = (self.repo.root / hook / 'commit-msg')
        hook.write_text('#!/bin/sh\nexit 0\n')
        with self.assertRaises(SystemExit):
            stamp.install(self.repo.root)


if __name__ == '__main__':
    unittest.main()

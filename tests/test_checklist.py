"""tools/verify/checklist.toml and checklist.py: every item is whole, its trigger is
read from a diff the way it says, each item fires on the commits where its incident
was seen (when this is a clone with the project's history) and on planted changes
it is there for, a file named like a key or the PIN is never opened here and
git is asked for none of its lines, and the command reads the list as HEAD has it and
fails a run whose item fails, on repositories made for the tests."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import checklist  # noqa: E402
import rules  # noqa: E402

ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}

DIFF = """diff --git a/tests/test_x.py b/tests/test_x.py
--- a/tests/test_x.py
+++ b/tests/test_x.py
@@ -1,2 +1,3 @@
 import unittest
-old = 1
+controls.handle(('key', 4, True))
+t0 = time.monotonic()
diff --git a/ledlab/galleon.py b/ledlab/galleon.py
--- a/ledlab/galleon.py
+++ b/ledlab/galleon.py
@@ -9 +9 @@
-FRAME = 440
+FRAME = 438
diff --git a/docs/gone.md b/docs/gone.md
deleted file mode 100644
--- a/docs/gone.md
+++ /dev/null
@@ -1 +0,0 @@
-OpenRGB drove the strip
"""


def item(**fields):
    base = {'id': 'x', 'check': 'c', 'why': 'w', 'paths': [], 'added': [], 'removed': [], 'skip': [], 'seen': [],
            'run': None}
    return {**base, **fields}


def in_history(sha):
    return subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', f'{sha}^{{commit}}'],
                          capture_output=True).returncode == 0


class TheList(unittest.TestCase):
    def setUp(self):
        self.items = tomllib.loads((ROOT / checklist.HERE).read_text())['item']

    def test_every_item_is_whole(self):
        ids = [i['id'] for i in self.items]
        self.assertEqual(len(ids), len(set(ids)), 'ids are unique')
        allowed = {'id', 'paths', 'added', 'removed', 'skip', 'check', 'why', 'run', 'seen'}
        for i in self.items:
            self.assertLessEqual(set(i), allowed, i['id'])
            self.assertTrue(i.get('check', '').strip() and i.get('why', '').strip(), i['id'])
            self.assertTrue(i.get('paths') or i.get('added') or i.get('removed'), f"{i['id']} has no trigger")
            for key in ('paths', 'added', 'removed', 'skip', 'seen'):
                self.assertIsInstance(i.get(key, []), list, f"{i['id']}.{key}")
            for pattern in i.get('added', []) + i.get('removed', []):
                re.compile(pattern)
            self.assertRegex(i['why'], r'20\d\d-\d\d|AGENTS\.md|docs/|verification rules|owner',
                             f"{i['id']}: say when or where it came from")

    def test_each_item_fires_where_its_incident_was_seen(self):
        found = 0
        for i in self.items:
            for sha in i.get('seen', []):
                if not in_history(sha):
                    continue
                found += 1
                fired = [f['id'] for f in checklist.fire([item(**i)], checklist.changes_of_commit(ROOT, sha))]
                self.assertEqual(fired, [i['id']], f"{i['id']} does not fire on {sha}, where it was seen")
        if not found:
            self.skipTest("not a clone with the project's history")

    def test_a_typical_small_change_fires_few_items(self):
        if not in_history('5386af2'):
            self.skipTest("not a clone with the project's history")
        fired = checklist.fire(checklist.load(ROOT)[0], checklist.changes_of_commit(ROOT, '5386af2'))
        self.assertLessEqual(len(fired), 8, [f['id'] for f in fired])


class Reading(unittest.TestCase):
    def test_parse_takes_added_and_removed_lines_by_file(self):
        change = checklist.parse(DIFF)
        self.assertEqual(change['tests/test_x.py']['added'], ["controls.handle(('key', 4, True))", 't0 = time.monotonic()'])
        self.assertEqual(change['tests/test_x.py']['removed'], ['old = 1'])
        self.assertEqual(change['ledlab/galleon.py']['added'], ['FRAME = 438'])
        self.assertEqual(change['docs/gone.md']['removed'], ['OpenRGB drove the strip'])

    def test_paths_alone_fire_on_any_change_there(self):
        change = checklist.parse(DIFF)
        self.assertEqual([f['because'] for f in checklist.fire([item(paths=['ledlab/*'])], change)], [['ledlab/galleon.py']])
        self.assertEqual(checklist.fire([item(paths=['deploy/*'])], change), [])

    def test_added_lines_must_match_in_the_paths_named(self):
        change = checklist.parse(DIFF)
        self.assertTrue(checklist.fire([item(paths=['tests/*'], added=[r"\(\s*'key'\s*,\s*[345]\b"])], change))
        self.assertFalse(checklist.fire([item(paths=['ledlab/*'], added=[r"\(\s*'key'"])], change))
        self.assertTrue(checklist.fire([item(added=['438'])], change))          # no paths: any file

    def test_removed_lines_fire_too(self):
        change = checklist.parse(DIFF)
        self.assertTrue(checklist.fire([item(removed=['OpenRGB'])], change))
        self.assertFalse(checklist.fire([item(added=['OpenRGB'])], change))

    def test_skip_and_the_never_list(self):
        change = checklist.parse(DIFF)
        self.assertFalse(checklist.fire([item(paths=['ledlab/*'], skip=['ledlab/galleon.py'])], change))
        change[checklist.HERE] = {'added': ['upstream stock official'], 'removed': []}
        self.assertFalse(checklist.fire([item(added=['upstream'])], {checklist.HERE: change[checklist.HERE]}))

    def test_the_list_is_read_from_head(self):
        items, source = checklist.load(ROOT)
        self.assertIn(source, ('HEAD', 'tree'))
        self.assertTrue(items)


def diff_of(path, removed, added):
    """A unified diff of one file, as `git diff -U0` gives it: `removed` lines out, `added` in."""
    return (f'diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n'
            f'@@ -10,{len(removed)} +10,{len(added)} @@\n'
            + ''.join(f'-{line}\n' for line in removed) + ''.join(f'+{line}\n' for line in added))


# Planted changes, each one the very thing an item is there for, on which the item must
# not stay silent: polling slowed by a wait, a deadline or a poll; the keyboard's
# padding line taken out (a 438-byte frame); the hub's status check rewritten without its
# word. (item, file, the lines taken out, the lines put in)
MISSES = (
    ('no-quality-or-rate-cuts', 'ledlab/telemetry.py', ['        stop.wait(1)'], ['        stop.wait(5)']),
    ('no-quality-or-rate-cuts', 'ledlab/telemetry.py', ['        state.changed.wait(1)'], ['        state.changed.wait(5)']),
    ('no-quality-or-rate-cuts', 'ledlab/psu.py', ['                stop.wait(0.1)'], ['                stop.wait(5)']),
    ('no-quality-or-rate-cuts', 'ledlab/psu.py', ['                next_publish = now + 1'],
     ['                next_publish = now + 5']),
    ('no-quality-or-rate-cuts', 'ledlab/psu.py', ['                    if poller.poll(100):'],
     ['                    if poller.poll(1000):']),
    ('no-quality-or-rate-cuts', 'ledlab/deck.py', ['PING_S = 0.5'], ['PING_S = 2.0']),
    ('no-quality-or-rate-cuts', 'ledlab/engine.py', ['        d.ping()'], []),
    ('keyboard-whole-frame', 'ledlab/galleon.py', ['        data = bytes(data) + bytes(MAX_DATA - len(data))'], []),
    ('keyboard-whole-frame', 'ledlab/galleon.py', ['        if len(data) > MAX_DATA:'], ['        if False:']),
    ('fans-and-the-hub', 'ledlab/linkhub.py', ["        if reply.status != 0:"],     # a refused write taken for a yes
     ["        if reply is None:"]),
    ('fans-and-the-hub', 'ledlab/linkhub.py', ['        for ch in STRAND_ORDER:'],      # the power supply's 25 a fan
     ['        for ch in sorted(map(int, available)):']),
)


class Misses(unittest.TestCase):
    def test_each_item_fires_on_planted_changes_it_is_there_for(self):
        items = {i['id']: i for i in tomllib.loads((ROOT / checklist.HERE).read_text())['item']}
        for name, path, removed, added in MISSES:
            with self.subTest(item=name, removed=removed, added=added):
                change = checklist.parse(diff_of(path, removed, added))
                fired = checklist.fire([item(**items[name])], change)
                self.assertEqual([f['id'] for f in fired], [name])


class MadeUp(unittest.TestCase):
    """A git repository made for each test."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='checklist-test-'))
        self.git('init', '-q', '-b', 'main')
        self.write('ledlab/a.py', 'A = 1\n')

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], env=ENV, check=True, capture_output=True).stdout

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self, message='a commit'):
        self.git('add', '-A')
        self.git('commit', '-qm', message)

    def listing(self, *items):
        """A checklist of items (id, run or None), each fired by any change under ledlab/."""
        return ''.join(f'[[item]]\nid = "{name}"\npaths = ["ledlab/*"]\n'
                       + (f'run = "{run}"\n' if run else '')
                       + f'check = "{name} holds"\nwhy = "made up for a test, 2026-11-17"\n\n'
                       for name, run in items)

    def command(self, *args):
        """checklist.py, as this checkout has it, run in the made-up repository."""
        return subprocess.run([sys.executable, str(ROOT / 'tools' / 'verify' / 'checklist.py'), *args],
                              cwd=self.root, env=ENV, capture_output=True, text=True, timeout=120)


class SecretNames(MadeUp):
    """A file named like the one a key, the PIN or the pairing is kept in is in a change by
    its name alone: checklist.py never opens it and asks git for none of its lines, and
    rules.py still stops the change by that name. git itself may still look at a tracked or a
    staged one, or read it, to tell whether it changed; it hands back the name alone."""
    NAMES = ('state/beat.key', 'beat-pin', 'state/players/192.0.2.7.key', 'state/beat-pairing.json', 'role.json')

    def opened_while(self, call):
        """What call() returns, and every file this process opened meanwhile (an audit hook,
        which sees open() and os.open alike; it stays, quiet, once the call is over)."""
        opened, armed = [], [True]

        def hook(event, args):
            if armed[0] and event == 'open' and args and isinstance(args[0], (str, bytes, os.PathLike)):
                opened.append(os.path.abspath(os.fsdecode(args[0])))
        sys.addaudithook(hook)
        try:
            return call(), opened
        finally:
            armed[0] = False

    def asked_of_git(self, call):
        """What call() returns, and each (arguments, what came back) of the git commands
        checklist.py ran meanwhile."""
        asked, real = [], checklist._git

        def recording(root, *args):
            out = real(root, *args)
            asked.append((args, out))
            return out
        with mock.patch.object(checklist, '_git', recording):
            return call(), asked

    def assert_left_out_of_git(self, asked, names):
        """Each git command asked for lines (a diff or a commit, not only its names) named every one
        of `names` as left out, and nothing git handed back holds a line of one."""
        for_lines = [args for args, _ in asked if args[0] in ('diff', 'show') and '--name-only' not in args]
        self.assertTrue(for_lines, [args for args, _ in asked])
        for args in for_lines:
            paths = args[args.index('--') + 1:] if '--' in args else ()
            for name in names:
                self.assertIn(f':(exclude,literal){name}', paths, args)
        for args, out in asked:
            self.assertNotIn(b'MADE-UP-SECRET', out, args)

    def test_git_is_asked_for_none_of_their_lines(self):
        """A file of such a name that git knows (tracked and changed, or staged), and a commit that
        holds one: git is asked for every other line and hands back none of theirs. The change
        alone cannot show it, since their lines would be taken out of it again even if git handed
        them over (a check that had git asked for every line passed the other tests)."""
        self.write('tracked/beat.key', 'MADE-UP-SECRET as it was\n')
        self.commit('base, with a file named like a key in it')
        self.write('tracked/beat.key', 'MADE-UP-SECRET as it is now\n')
        self.write('staged/beat.key', 'MADE-UP-SECRET staged\n')
        self.git('add', 'staged/beat.key')
        self.write('ledlab/a.py', 'A = 2\n')
        both = ('staged/beat.key', 'tracked/beat.key')
        change, asked = self.asked_of_git(lambda: checklist.changes(self.root))
        self.assert_left_out_of_git(asked, both)
        self.assertEqual([change[name] for name in both], [{'added': [], 'removed': [], 'at': []}] * 2)
        self.assertEqual(change['ledlab/a.py']['added'], ['A = 2'])
        self.commit('one changed, one added')
        change, asked = self.asked_of_git(lambda: checklist.changes_of_commit(self.root, 'HEAD'))
        self.assert_left_out_of_git(asked, both)
        self.assertEqual([change[name] for name in both], [{'added': [], 'removed': [], 'at': []}] * 2)
        self.assertEqual((change['ledlab/a.py']['removed'], change['ledlab/a.py']['added']), (['A = 1'], ['A = 2']))

    def test_checklist_never_opens_a_file_named_like_a_key_or_the_pin(self):
        self.commit('base')
        for name in self.NAMES:
            self.write(name, f'MADE-UP-SECRET of {name}\n')
        self.write('ledlab/new.py', 'NEW = 2\n')               # a new file of another name: read whole
        self.write('staged/beat.key', 'MADE-UP-SECRET staged\n')
        self.git('add', 'staged/beat.key')                     # one that git itself would show in its diff
        change, opened = self.opened_while(lambda: checklist.changes(self.root))
        for name in self.NAMES + ('staged/beat.key',):
            with self.subTest(name=name):
                self.assertNotIn(str(self.root / name), opened)
                self.assertEqual(change[name], {'added': [], 'removed': [], 'at': []})
        self.assertIn(str(self.root / 'ledlab' / 'new.py'), opened)
        self.assertEqual(change['ledlab/new.py']['added'], ['NEW = 2'])
        self.assertNotIn('MADE-UP-SECRET', repr(change))
        found = {f['path'] for f in rules.check(self.root) if f['rule'] == 'no-keys-in-git'}
        self.assertEqual(found, set(self.NAMES) | {'staged/beat.key'})

    def test_a_link_of_another_name_is_taken_as_git_takes_it_never_read_through(self):
        """A new link named notes.txt that points at a key's file: its one line is the name it
        points at, as git shows a link, and the key's file is never opened (a check once had
        its lines in the change)."""
        self.commit('base')
        self.write('state/beat.key', 'MADE-UP-SECRET behind a link\n')
        os.symlink('state/beat.key', self.root / 'notes.txt')
        change, opened = self.opened_while(lambda: checklist.changes(self.root))
        self.assertEqual(change['notes.txt'], {'added': ['state/beat.key'], 'removed': [], 'at': [1]})
        self.assertEqual(change['state/beat.key'], {'added': [], 'removed': [], 'at': []})
        for name in ('notes.txt', 'state/beat.key'):
            self.assertNotIn(str(self.root / name), opened)
        self.assertNotIn('MADE-UP-SECRET', repr(change))

    def test_a_name_that_is_not_utf8_is_left_out_by_its_own_bytes(self):
        """A key's file named players/<the byte ff>.key, tracked and changed: git is told to
        leave out that very name, not one with a stand-in character (which names no file and
        leaves nothing out), and a new file of such a name is read."""
        key = os.fsdecode(b'state/players/\xff.key')
        self.write(key, 'MADE-UP-SECRET as it was\n')
        self.commit('base, with a key named in bytes that are not UTF-8')
        self.write(key, 'MADE-UP-SECRET as it is now\n')
        other = os.fsdecode(b'docs/caf\xe9.md')
        self.write(other, 'a new note\n')
        change, asked = self.asked_of_git(lambda: checklist.changes(self.root))
        self.assert_left_out_of_git(asked, (key,))
        self.assertEqual(change[key], {'added': [], 'removed': [], 'at': []})
        self.assertEqual(change[other]['added'], ['a new note'])
        self.assertNotIn('MADE-UP-SECRET', repr(change))
        self.commit('the key changed')
        change, asked = self.asked_of_git(lambda: checklist.changes_of_commit(self.root, 'HEAD'))
        self.assert_left_out_of_git(asked, (key,))
        self.assertNotIn('MADE-UP-SECRET', repr(change))

    def test_a_commit_that_holds_one_says_its_name_and_none_of_its_lines(self):
        self.commit('base')
        self.write('state/players/192.0.2.7.key', 'MADE-UP-SECRET\n')
        self.write('ledlab/a.py', 'A = 2\n')
        self.commit('a key in a commit')
        change = checklist.changes_of_commit(self.root, 'HEAD')
        self.assertEqual(change['state/players/192.0.2.7.key'], {'added': [], 'removed': [], 'at': []})
        self.assertEqual((change['ledlab/a.py']['removed'], change['ledlab/a.py']['added']), (['A = 1'], ['A = 2']))
        self.assertNotIn('MADE-UP-SECRET', repr(change))

    def test_names_that_only_look_alike_are_read(self):
        for name in ('ledlab/beat.py', 'docs/players/readme.md', 'ledlab/keys.py', 'beat-pin.md'):
            self.assertFalse(checklist.secret(name), name)
        for name in self.NAMES:
            self.assertTrue(checklist.secret(name), name)


class TheCommand(MadeUp):
    """checklist.py end to end: the list it judges by and the run's verdict."""

    def test_the_list_is_read_as_head_has_it_never_as_the_change_has_it(self):
        self.write(checklist.HERE, self.listing(('in-head', None)))
        self.commit('the list')
        self.write(checklist.HERE, self.listing(('only-in-the-tree', None)))     # the change quiets its own item
        self.write('ledlab/a.py', 'A = 2\n')
        items, source = checklist.load(self.root)
        self.assertEqual(([i['id'] for i in items], source), (['in-head'], 'HEAD'))
        self.assertEqual([i['id'] for i in checklist.matching(self.root)], ['in-head'])
        done = self.command()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('1 of 1 items fire (the list as HEAD has it):', done.stdout)
        self.assertIn('- in-head (ledlab/a.py)', done.stdout)
        self.assertNotIn('only-in-the-tree', done.stdout)

    def test_with_no_list_at_head_the_trees_is_read_and_said(self):
        self.commit('no list yet')
        self.write(checklist.HERE, self.listing(('first', None)))
        self.write('ledlab/a.py', 'A = 2\n')
        items, source = checklist.load(self.root)
        self.assertEqual(([i['id'] for i in items], source), (['first'], 'tree'))
        self.assertIn('(the list as tree has it)', self.command().stdout)

    def test_a_commit_answers_to_the_list_before_it(self):
        self.write(checklist.HERE, self.listing(('before', None)))
        self.commit('the list')
        self.write(checklist.HERE, self.listing(('after', None)))
        self.write('ledlab/a.py', 'A = 2\n')
        self.commit('a change and a new list')
        done = self.command('--commit', 'HEAD')
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('1 of 1 items fire (the list as HEAD^ has it):', done.stdout)
        self.assertIn('- before (ledlab/a.py', done.stdout)

    def test_an_item_whose_command_fails_fails_the_run(self):
        self.write(checklist.HERE, self.listing(('holds', 'true'), ('breaks', 'echo broken here; exit 3')))
        self.commit('the list')
        self.write('ledlab/a.py', 'A = 2\n')
        done = self.command('--run')
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn('run: true -> holds', done.stdout)
        self.assertIn('run: echo broken here; exit 3 -> FAILED', done.stdout)
        self.assertIn('broken here', done.stdout)
        asked = self.command()                                  # asked, not run: nothing failed
        self.assertEqual(asked.returncode, 0, asked.stdout)
        self.assertNotIn('FAILED', asked.stdout)
        self.write(checklist.HERE, self.listing(('holds', 'true')))
        self.commit('only the one that holds')
        self.write('ledlab/a.py', 'A = 3\n')
        held = self.command('--run')
        self.assertEqual(held.returncode, 0, held.stdout)
        self.assertIn('run: true -> holds', held.stdout)


if __name__ == '__main__':
    unittest.main()

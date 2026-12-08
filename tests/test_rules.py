"""tools/verify/rules.py: the project's rules a machine checks on added lines, in a
repository made for each test."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import rules  # noqa: E402

ENV = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
       'GIT_COMMITTER_EMAIL': 't@t', 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
# the first line of a key block, in two parts: this file is held to the rule too, when a whole tree is
KEY_BLOCK = '-----BEGIN OPENSSH PRIV' 'ATE KEY-----'


class Rules(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='rules-test-'))
        self.git('init', '-q', '-b', 'main')
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def git(self, *args):
        subprocess.run(['git', '-C', str(self.root), *args], env=ENV, check=True, capture_output=True)

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def found(self):
        return [(f['rule'], f['level'], f['path']) for f in rules.check(self.root)]

    def test_a_real_address_in_code_stops(self):
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\nLEADER = "198.18.0.20"\n')
        self.assertEqual(self.found(), [('no-addresses', 'stop', 'ledlab/net.py')])
        self.assertEqual(rules.check(self.root)[0]['line'], 2)

    def test_an_address_at_the_end_of_a_sentence_is_seen(self):
        """An address with a full stop after it is found, in code and in a doc, as one with a
        comma or a quote after it is."""
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\n# the player listens on 198.18.0.20.\n')
        self.write('docs/x.md', 'The player is at 198.18.0.20.\nOr at 198.18.0.21.)\n')
        found = rules.check(self.root)
        self.assertEqual([(f['rule'], f['level'], f['path'], f['line'], f['message']) for f in found],
                         [('no-addresses', 'ask', 'docs/x.md', 1, 'the address 198.18.0.20'),
                          ('no-addresses', 'ask', 'docs/x.md', 2, 'the address 198.18.0.21'),
                          ('no-addresses', 'stop', 'ledlab/net.py', 2, 'the address 198.18.0.20')])

    def test_a_longer_run_of_numbers_is_still_no_address(self):
        self.write('ledlab/net.py', 'A = "1.2.3.4.5"\nB = "the drivers 10.2.3.4.5."\nC = "v2.3.88.1x"\n')
        self.assertEqual(self.found(), [])

    def test_loopback_broadcast_and_documentation_addresses_are_fine(self):
        self.write('ledlab/net.py', 'A = "127.0.0.9"\nB = "0.0.0.0"\nC = "255.255.255.255"\nD = "192.0.2.7"\nE = "203.0.113.1"\n')
        self.assertEqual(self.found(), [])

    def test_versions_are_not_addresses(self):
        self.write('ledlab/net.py', 'VERSION = "v4.1.656"\nREADS = "1.2.3.4.5"\nfloat = 3.14\n')
        self.assertEqual(self.found(), [])

    def test_an_address_in_a_doc_is_a_question_and_in_a_test_nothing(self):
        self.write('docs/x.md', 'Drivers 198.18.2.18 are installed\n')
        self.write('tests/test_x.py', 'FAKE = "198.18.0.2"\n')
        self.assertEqual(self.found(), [('no-addresses', 'ask', 'docs/x.md')])

    def test_key_files_and_key_blocks_stop(self):
        self.write('state/beat.key', 'x\n')
        self.write('ledlab/k.py', f'K = """{KEY_BLOCK}"""\n')
        found = self.found()
        self.assertIn(('no-keys-in-git', 'stop', 'state/beat.key'), found)
        self.assertIn(('no-keys-in-git', 'stop', 'ledlab/k.py'), found)

    def test_saying_a_key_on_the_door_is_a_question(self):
        self.write('ledlab/pair.py', 'LOG.info("the key is %s", key)\nprint("deck key 4 pressed")\n')
        self.write('ledlab/deck.py', 'LOG.info("key %d", key)\n')
        self.assertEqual(self.found(), [('keys-never-said', 'ask', 'ledlab/pair.py')] * 2)

    def test_three_js_is_not_ours_to_check(self):
        self.write('ledlab/vendor/three/x.js', 'const A = "198.18.1.1";\n')
        self.assertEqual(self.found(), [])

    def test_only_the_paths_asked(self):
        self.write('ledlab/net.py', 'LEADER = "198.18.0.20"\n')
        self.write('ledlab/other.py', 'LEADER = "198.18.0.21"\n')
        self.assertEqual([f['path'] for f in rules.check(self.root, ['ledlab/other.py'])], ['ledlab/other.py'])

    def test_a_whole_tree_is_held_line_by_line_whatever_was_committed_before(self):
        self.write('ledlab/net.py', 'HOST = "127.0.0.1"\nLEADER = "198.18.0.20"\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'an address goes in')
        self.write('docs/x.md', 'Drivers 198.18.2.18 are installed\n')
        self.assertEqual(self.found(), [('no-addresses', 'ask', 'docs/x.md')])      # the change alone
        self.assertEqual([(f['rule'], f['level'], f['path'], f['line']) for f in rules.whole(self.root)],
                         [('no-addresses', 'ask', 'docs/x.md', 1), ('no-addresses', 'stop', 'ledlab/net.py', 2)])

    def test_a_tree_with_no_commit_yet_is_held_whole(self):
        fresh = Path(tempfile.mkdtemp(prefix='rules-test-'))
        self.addCleanup(shutil.rmtree, fresh, ignore_errors=True)
        subprocess.run(['git', '-C', str(fresh), 'init', '-q', '-b', 'main'], env=ENV, check=True, capture_output=True)
        (fresh / 'ledlab').mkdir()
        (fresh / 'ledlab' / 'net.py').write_text('LEADER = "198.18.0.20"\n')
        (fresh / 'beat.key').write_text('x\n')
        (fresh / 'fine.py').write_text('HOST = "192.0.2.7"\n')
        subprocess.run(['git', '-C', str(fresh), 'add', '-A'], env=ENV, check=True, capture_output=True)
        self.assertEqual(sorted((f['rule'], f['level'], f['path']) for f in rules.whole(fresh)),
                         [('no-addresses', 'stop', 'ledlab/net.py'), ('no-keys-in-git', 'stop', 'beat.key')])


class TheirOwnText(unittest.TestCase):
    def test_the_files_the_rules_pass_over_name_no_address(self):
        """rules.py and the checklist name what the rules look for, so the rules pass over them
        and no check reads what a change writes there: they are held to the address rule here
        (a comment of rules.py once named a private address, and nothing said so)."""
        found = [(path, number, rules._address(text)) for path in rules.OWN
                 for number, text in enumerate((ROOT / path).read_text().splitlines(), 1) if rules._address(text)]
        self.assertEqual(found, [])
        self.assertIn('tools/verify/rules.py', rules.OWN)


if __name__ == '__main__':
    unittest.main()

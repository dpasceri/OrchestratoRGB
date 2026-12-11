"""tools/verify/rules.py, the project's rules a machine checks on added lines: they still
catch a planted break (a key's file and a key block, in a repository made for the test), and
the files they pass over, their own text, name no address."""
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
        self.write('orchestratorgb/net.py', 'HOST = "127.0.0.1"\n')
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

    def test_key_files_and_key_blocks_stop(self):
        self.write('state/beat.key', 'x\n')
        self.write('orchestratorgb/page/vendor/three/beat.key', 'x\n')
        self.write('orchestratorgb/k.py', f'K = """{KEY_BLOCK}"""\n')
        found = self.found()
        self.assertIn(('no-keys-in-git', 'stop', 'state/beat.key'), found)
        self.assertIn(('no-keys-in-git', 'stop', 'orchestratorgb/page/vendor/three/beat.key'), found)
        self.assertIn(('no-keys-in-git', 'stop', 'orchestratorgb/k.py'), found)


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

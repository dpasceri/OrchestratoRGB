"""tools/verify/review_eval/cases.toml, the project's past changes as review cases:
every case is whole, its names are its own, the held-out third is the one its seed
draws, and, in a clone with the project's history, every commit it names is there,
each fix after its change and each count of lines the change's own. Quick: no
bundle is made here."""
from pathlib import Path
import random
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify' / 'review_eval'))
import bundle  # noqa: E402

AREAS = {'engine', 'deck', 'viewer', 'map', 'beat', 'windows', 'deploy', 'tests', 'themes', 'screensaver'}
EVERY = {'id', 'kind', 'target', 'lines', 'area', 'source'}
INCIDENT = EVERY | {'fix', 'answer', 'detectable'}
MAY = {'blind', 'note', 'held_out', 'run', 'why_not', 'unfixed', 'redact', 'found'}
FIXED_IN = re.compile(r'\((?:fixed|kept|said) in ([0-9a-f]{7})|in ([0-9a-f]{7})\)|since ([0-9a-f]{7})')
SHORT = re.compile(r'[0-9a-f]{7}')


def in_history(sha):
    return subprocess.run(['git', '-C', str(ROOT), 'cat-file', '-e', f'{sha}^{{commit}}'],
                          capture_output=True).returncode == 0


def git(*args):
    return subprocess.run(['git', '-C', str(ROOT), *args], capture_output=True, text=True)


class TheCases(unittest.TestCase):
    def setUp(self):
        self.file = bundle.load()
        self.cases = self.file['case']
        self.findable = [c for c in self.cases if c['kind'] == 'incident' and c['detectable'] in bundle.FINDABLE]

    def test_every_case_is_whole(self):
        for case in self.cases:
            with self.subTest(case.get('id')):
                need = INCIDENT if case['kind'] == 'incident' else EVERY | {'note'}
                self.assertIn(case['kind'], ('incident', 'control'))
                self.assertLessEqual(need, set(case), 'a field is missing')
                self.assertLessEqual(set(case), need | MAY, 'a field this file does not know')
                self.assertRegex(case['target'], SHORT)
                self.assertIn(case['area'], AREAS)
                self.assertIsInstance(case['lines'], int)
                self.assertTrue(case['source'] and all(s.strip() for s in case['source']))
                if case['kind'] == 'control':
                    self.assertTrue(case['note'].strip(), 'a control says why it is taken to be clean')
                    continue
                self.assertIn(case['detectable'], ('diff', 'diff+run', 'no'))
                self.assertEqual('run' in case, case['detectable'] == 'diff+run', 'diff+run names its command, and only it')
                self.assertEqual('why_not' in case, case['detectable'] == 'no', '"no" says what it needed, and only it')
                self.assertEqual('held_out' in case, case['detectable'] in bundle.FINDABLE)
                if case['fix']:
                    self.assertRegex(case['fix'], SHORT)
                    self.assertNotIn('unfixed', case)
                else:
                    self.assertTrue(case.get('unfixed', '').strip(), 'a case never fixed says why')

    def test_every_incident_has_its_answer_in_one_sentence(self):
        for case in (c for c in self.cases if c['kind'] == 'incident'):
            answer = case['answer']
            self.assertNotIn('\n', answer, case['id'])
            self.assertTrue(answer.endswith('.') and len(answer) > 60, case['id'])
        for case in (c for c in self.cases if c['kind'] == 'control'):
            self.assertNotIn('answer', case, 'a control has nothing to find')

    def test_ids_are_unique_and_a_bundle_name_says_nothing(self):
        ids = [c['id'] for c in self.cases]
        self.assertEqual(len(ids), len(set(ids)))
        named = {}
        for case in self.cases:
            self.assertEqual('blind' in case, case in bundle.bundled(self.cases), case['id'])
            if 'blind' in case:
                self.assertRegex(case['blind'], r'^r\d\d$')
                named.setdefault(case['blind'], set()).add(case['target'])
        self.assertTrue(all(len(targets) == 1 for targets in named.values()), 'one bundle name, one change')
        targets = [next(iter(t)) for t in named.values()]
        self.assertEqual(len(targets), len(set(targets)), 'one change, one bundle name')

    def test_the_held_out_third_is_the_one_its_seed_draws(self):
        draw = self.file['draw']
        pool, picked = draw['pool'], draw['picked']
        self.assertEqual(picked, sorted(random.Random(draw['seed']).sample(sorted(pool), len(picked))))
        self.assertEqual(len(picked), round(len(self.findable) / 3))
        self.assertLessEqual(set(pool), {c['id'] for c in self.findable})
        self.assertEqual({c['id'] for c in self.findable if c['held_out']}, set(picked))

    def test_a_line_of_the_message_that_names_later_history_is_left_out(self):
        message = 'Draw the thing\n\nAs 1234abc had it.\nMended later in 89abcdef.\nThe rest.'
        later = {'89abcdef'}.__contains__
        self.assertEqual(bundle.clean(message, later), 'Draw the thing\n\nAs 1234abc had it.\nThe rest.')
        self.assertEqual(bundle.clean(message, later, redact=[r'^As ']), 'Draw the thing\n\nThe rest.')


class InTheHistory(unittest.TestCase):
    def setUp(self):
        self.cases = bundle.load()['case']
        if not in_history(self.cases[0]['target']):
            self.skipTest("not a clone with the project's history")

    def test_every_commit_named_is_there_and_each_fix_came_after_its_change(self):
        for case in self.cases:
            with self.subTest(case['id']):
                for sha in filter(None, (case['target'], case.get('fix'))):
                    self.assertEqual(git('rev-parse', '--verify', '--quiet', f'{sha}^{{commit}}').returncode, 0,
                                     f'{sha} is not one commit here')
                self.assertEqual(git('rev-parse', '--verify', '--quiet', f"{case['target']}^").returncode, 0,
                                 'a change under review has a parent to be the base')
                if case.get('fix'):
                    self.assertEqual(git('merge-base', '--is-ancestor', case['target'], case['fix']).returncode, 0,
                                     'the fix came after the change')

    def test_each_count_of_lines_is_the_changes_own(self):
        for case in self.cases:
            numbers = git('show', '--numstat', '--format=', case['target']).stdout.splitlines()
            counted = sum(int(a) + int(d) for a, d, _ in (n.split('\t', 2) for n in numbers) if a != '-')
            self.assertEqual(case['lines'], counted, case['id'])


if __name__ == '__main__':
    unittest.main()


class TheRuns(unittest.TestCase):
    """runs.toml: each replay's counts are its cases', and every case it names is in
    cases.toml under the bundle it was replayed as."""

    def setUp(self):
        import tomllib
        with open(ROOT / 'tools' / 'verify' / 'review_eval' / 'runs.toml', 'rb') as f:
            self.runs = tomllib.load(f)['run']
        self.cases = {c['id']: c for c in bundle.load()['case']}
        # a clone with the project's history, as InTheHistory asks it: a clone of the last commit
        # alone, or a repository begun anew from these files, has a HEAD and none of the commits named
        self.history = in_history(next(iter(self.cases.values()))['target'])

    def test_every_case_is_one_of_the_cases_under_its_own_bundle(self):
        for run in self.runs:
            for case in run['cases'] + run.get('controls', []):
                with self.subTest(run=run['half'], case=case['id']):
                    self.assertIn(case['id'], self.cases)
                    self.assertEqual(self.cases[case['id']].get('blind'), case['bundle'])
            for case in run['cases']:
                self.assertEqual(self.cases[case['id']]['kind'], 'incident')
                self.assertEqual(self.cases[case['id']]['held_out'], run['half'] == 'held-out', case['id'])
            for case in run.get('controls', []):
                self.assertEqual(self.cases[case['id']]['kind'], 'control')

    def test_the_counts_are_the_cases_counted(self):
        for run in self.runs:
            with self.subTest(run=run['half']):
                self.assertEqual(run['findable'], len(run['cases']))
                self.assertEqual(run['caught'], sum(1 for c in run['cases'] if c['caught_by'] >= 2))
                if 'controls' in run:
                    self.assertEqual(run['control_reviews'], 3 * len(run['controls']))
                    self.assertEqual(run['control_reviews_with_a_must_fix'], sum(c['must_fix_by'] for c in run['controls']))

    def test_a_control_found_not_clean_names_what_fixed_each_fault(self):
        for case in self.cases.values():
            for fault in case.get('found', []):
                with self.subTest(case=case['id'], fault=fault[:60]):
                    self.assertEqual(case['kind'], 'control')
                    shas = [sha for groups in FIXED_IN.findall(fault) for sha in groups if sha]
                    self.assertTrue(shas, 'each fault says what fixed it, or why it is kept')
                    for sha in shas:
                        if self.history:
                            self.assertTrue(in_history(sha), sha)


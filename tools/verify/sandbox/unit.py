"""Run one tests/test_*.py file as `python3 -m unittest discover -s tests` loads it
(the folder tests/ first on the path, the checkout next, the checkout as the
working folder), and write what each test did to a JSON file for check.py.

    python3 tools/verify/sandbox/unit.py ROOT test_x OUT.json [--hang SECONDS] [--only IDS | --without IDS]

--hang (default 600) is when the stacks of every thread are written to stderr,
for a file that hangs: check.py stops it a little later and shows them.
--only and --without name a JSON file holding a list of test ids: the file's
tests are run, in their own order, keeping only those or all but those. check.py
splits a slow file into parts that way, one of them always taking all the tests
the others do not name, so a test new since the last run is never left out.
Besides each test's seconds it writes each class's, for check.py to keep a class
whole where it can (its tests may share what the first of them makes)."""
import faulthandler
import json
import os
import sys
import time
import unittest


def class_of(test_id):
    """'test_x.Some.test_it' -> 'test_x.Some': the class a test belongs to."""
    return test_id.rsplit('.', 1)[0]


class Result(unittest.TextTestResult):
    """Each test's outcome and seconds, and each class's seconds from the end of the
    test before it to the end of its last (its setUpClass and its caches included); a
    failing subtest counts against its test."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = {}
        self.order = []
        self.began = {}
        self.classes = {}
        self.since = time.perf_counter()        # the end of the test before
        self.current = None

    def _row(self, test):
        key = test.id()
        if key not in self.rows:
            self.rows[key] = {'id': key, 'outcome': 'ok', 'seconds': 0.0, 'details': []}
            self.order.append(key)
        return self.rows[key]

    def startTest(self, test):
        super().startTest(test)
        self._row(test)
        self.began[test.id()] = time.perf_counter()
        owner = class_of(test.id())
        if owner != self.current:
            self.current = owner
            self.classes.setdefault(owner, 0.0)

    def stopTest(self, test):
        super().stopTest(test)
        now = time.perf_counter()
        began = self.began.pop(test.id(), None)
        if began is not None:
            self._row(test)['seconds'] = round(now - began, 3)
        owner = class_of(test.id())
        self.classes[owner] = round(self.classes.get(owner, 0.0) + now - self.since, 3)
        self.since = now

    def _bad(self, test, outcome, err, label=None):
        row = self._row(test)
        if row['outcome'] in ('ok', 'skip', 'xfail'):
            row['outcome'] = outcome
        elif outcome == 'error':
            row['outcome'] = 'error'
        text = self._exc_info_to_string(err, test)
        row['details'].append({'label': label, 'text': text})

    def addError(self, test, err):
        super().addError(test, err)
        self._bad(test, 'error', err)

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._bad(test, 'fail', err)

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            failed = issubclass(err[0], test.failureException)
            self._bad(test, 'fail' if failed else 'error', err, label=subtest._subDescription())

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        row = self._row(test)
        if row['outcome'] == 'ok':
            row['outcome'] = 'skip'
            row['reason'] = reason

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        row = self._row(test)
        row['outcome'] = 'xfail'
        lines = self._exc_info_to_string(err, test).strip().splitlines()
        row['reason'] = lines[-1] if lines else ''         # what it fails with: the known bug, in its own words

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        row = self._row(test)
        row['outcome'] = 'xpass'
        row['details'].append({'label': None, 'text': 'expected to fail, and it passed'})


def chosen(suite, keep):
    """The suite with only the tests `keep` keeps, in the same order and grouping (so a
    class's or a module's fixtures still run around its own tests)."""
    out = unittest.TestSuite()
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            inner = chosen(item, keep)
            if inner.countTestCases():
                out.addTest(inner)
        elif keep(item.id()):
            out.addTest(item)
    return out


def main(argv):
    root, name, out = argv[0], argv[1], argv[2]
    more = argv[3:]
    options = dict(zip(more[::2], more[1::2]))
    hang = float(options.get('--hang', 600.0))
    sys.path[0:1] = [os.path.join(root, 'tests'), root]          # in place of this file's own folder
    os.chdir(root)
    faulthandler.enable()
    faulthandler.dump_traceback_later(hang, exit=False)
    began = time.perf_counter()
    suite = unittest.defaultTestLoader.loadTestsFromName(name)
    if '--only' in options or '--without' in options:
        with open(options.get('--only') or options['--without'], encoding='utf-8') as listed:
            named = frozenset(json.load(listed))
        only = '--only' in options
        suite = chosen(suite, lambda test_id: (test_id in named) == only)
    runner = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=Result)
    result = runner.run(suite)
    faulthandler.cancel_dump_traceback_later()
    report = {'module': name, 'seconds': round(time.perf_counter() - began, 3), 'ran': result.testsRun,
              'ok': result.wasSuccessful(), 'tests': [result.rows[k] for k in result.order],
              'classes': result.classes}
    temporary = out + '.part'
    with open(temporary, 'w', encoding='utf-8') as stream:
        json.dump(report, stream)
    os.replace(temporary, out)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

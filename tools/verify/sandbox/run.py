"""Run test files, or any command, in the sandbox by hand, as check.py runs them.

    python3 tools/verify/sandbox/run.py tests/test_x.py [tests/test_y.mjs ...]
    python3 tools/verify/sandbox/run.py ~/.local/state/rgb/tests/test_x_here.py
    python3 tools/verify/sandbox/run.py -- COMMAND ...

A file outside the checkout's tests/ is one of a PC's own tests (sandbox.own_tests()): it
runs in a checkout made for its folder (sandbox.Run.mirror_of), as check.py runs it; the
PC's own files given at once are of one folder.

Each file gets a PC and folders of its own, exactly as in check.py, and its own
output shows as it comes. At the end it says what the guards stopped, if anything.
A file is judged as check.py judges it: exit 0 when every file passed and nothing
was stopped; a file ended by a signal gives 128 + its number, as a shell says it, and
1 at least comes from a Python file that ended before its tests were counted, a file
in which no test ran and one that left processes running (they are stopped). A
command keeps the terminal, and is judged by its exit code and the guards alone.

A file runs in a session of its own, as in check.py, so a signal to run.py's group
does not reach it. Whatever ends run.py, Ctrl-C, SIGTERM (as `timeout` sends it) or
SIGHUP (as a closed terminal sends it), first stops the file and all it started and
removes the run's folders, even while they are still being made; run.py then exits
with 128 + that signal's number. A signal that was ignored when run.py began (under
nohup, or Ctrl-C for a job a script put in the background) stays ignored."""
import json
from pathlib import Path
import signal
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import sandbox  # noqa: E402

# what ends run.py from outside: Ctrl-C, `timeout`, a closed terminal
ENDINGS = tuple(getattr(signal, name) for name in ('SIGINT', 'SIGTERM', 'SIGHUP') if hasattr(signal, name))


def command_for(root, path, folder):
    path = Path(path)
    if path.suffix == '.py':
        return [sys.executable, str(HERE / 'unit.py'), str(root), path.stem, str(folder / 'result.json')]
    # node:test's own picture of the run as it comes, and check.py's reporter beside it
    return ['node', '--test', '--test-reporter=spec', '--test-reporter-destination=stdout',
            f"--test-reporter={(HERE / 'report.mjs').as_uri()}", f"--test-reporter-destination={folder / 'report.jsonl'}",
            str((root / path) if not path.is_absolute() else path)]


def tests_of(name, folder):
    """The tests the file's run counted, or None when it ended before they were."""
    if Path(name).suffix == '.py':
        try:
            return json.loads((folder / 'result.json').read_text())['tests']
        except (OSError, ValueError, KeyError):
            return None
    return sandbox.node_rows(folder / 'report.jsonl')


class Ended(BaseException):
    """run.py was asked to end by a signal (ENDINGS): what it ran is stopped, then it exits."""

    def __init__(self, signum):
        super().__init__(signum)
        self.signum = signum


class Running:
    """The file running now, in a session of its own. A signal that ends run.py stops the
    file's whole group before run.py goes (else SIGTERM and SIGHUP end run.py and leave
    the file running, which only Ctrl-C stops). One that comes while the run is
    being made waits until it is made, so that it is taken down whole (else one in
    run.py's first tenth of a second leaves the run's folder behind)."""

    def __init__(self):
        self.process = None
        self.starting = False
        self.making = False
        self.asked = None

    def ended(self, signum, frame):
        if self.asked is not None:
            return                                  # asked once: what it ran is being stopped
        self.asked = signum
        if self.starting or self.making:
            return                                  # the file or the run is being made: it ends once it is there
        if self.process is not None:
            sandbox.stop_group(self.process)
        raise Ended(signum)

    def start(self, argv, **how):
        """The file's process, in a session of its own; one asked to end as it was made is
        stopped at once."""
        self.starting = True
        try:
            process = subprocess.Popen(argv, start_new_session=True, **how)
        finally:
            self.starting = False
        self.process = process
        if self.asked is not None:
            sandbox.stop_group(process)
            process.wait()
            raise Ended(self.asked)
        return process


def run_files(root, run, jobs, running):
    worst = 0
    for name, given, where in jobs:
        where = where or root                       # a PC's own file runs in the checkout made for it
        folder = run.folders(Path(name).stem)
        try:
            env = run.environment(folder, {'RGB_SANDBOX_NAME': name if where == root else str(where / name)})
            if given is not None:
                code = subprocess.call(run.command(given, folder), cwd=root, env=env)
                left = False
            else:                                   # as check.py starts a file: a session of its own
                process = running.start(run.command(command_for(where, name, folder), folder), cwd=where, env=env,
                                        stdin=subprocess.DEVNULL)
                try:
                    code = process.wait()
                    left = sandbox.left_running(process)
                except BaseException:               # run.py is asked to end: the file and all it started are stopped
                    sandbox.stop_group(process)
                    process.wait()
                    raise
                finally:
                    running.process = None
            if code < 0:                                # ended by a signal: the shell's 128 + its number
                print(f'{name}: ended by signal {-code}', file=sys.stderr)
                code = 128 - code
            stops = run.stops(folder)
            if given is None:
                tests = tests_of(name, folder)
                if Path(name).suffix == '.py' and tests is None:
                    print(f'{name}: it ended (exit code {code}) before its tests were counted', file=sys.stderr)
                    code = code or 1
                elif code == 0 and not stops and not left and not tests:
                    print(f'{name}: {sandbox.NO_TESTS}', file=sys.stderr)
                    code = 1
                if left:
                    print(f'{name}: {sandbox.LEFT_RUNNING}', file=sys.stderr)
                    code = code or 1
            for kind, what, where in stops:
                print(f'sandbox stopped ({kind}): {what}' + (f'  (in {where})' if where else ''), file=sys.stderr)
            worst = max(worst, code, 1 if stops else 0)
        finally:
            run.done(folder)
    return worst


def own_files(root, paths):
    """[(name, None, None)] for each file of the checkout's tests/, and for a PC's own (a file
    lying anywhere else) its name in the checkout made for it, with that checkout's folder:
    (folder of the PC's own, [their names]). ValueError when the PC's own given are not of
    one folder."""
    tests = (root / 'tests').resolve()
    jobs, folder = [], None
    for path in paths:
        given = Path(path).expanduser()
        full = (given if given.is_absolute() else Path.cwd() / given).resolve()
        if full.parent == tests or not full.is_file():
            jobs.append((path, None, None))         # the checkout's own, or a name that says so when it runs
            continue
        if folder is not None and full.parent != folder:
            raise ValueError(f"the PC's own tests given are not of one folder: {folder} and {full.parent}")
        folder = full.parent
        jobs.append((f'tests/{full.name}', None, 'own'))
    return jobs, folder


def main(argv):
    root = HERE.parents[2]
    if not argv:
        print(__doc__.strip())
        return 2
    running = Running()
    # a signal ignored when run.py began stays ignored (else under nohup a closed
    # terminal's SIGHUP ends run.py, which nohup is there to keep going)
    before = {each: signal.signal(each, running.ended) for each in ENDINGS
              if signal.getsignal(each) is not signal.SIG_IGN}
    try:
        running.making = True                       # until the run is there to be taken down, an ending waits
        try:
            run = sandbox.Run(root)
        except OSError as error:                    # its folders could not be made: nothing can run
            running.making = False
            print(f'sandbox: {error}', file=sys.stderr)
            if running.asked is not None:
                raise Ended(running.asked) from None
            return 2
        try:
            running.making = False                  # from here an ending is raised inside this try: the run goes
            if running.asked is not None:           # asked to end while the run was made
                raise Ended(running.asked)
            print(f'sandbox: {run.describe()}', file=sys.stderr)
            if argv[0] == '--':
                jobs = [('command', argv[1:], None)]
            else:
                try:
                    jobs, folder = own_files(root, argv)
                    mirror = run.mirror_of(folder) if folder is not None else None
                except (ValueError, OSError) as error:
                    print(f'sandbox: {error}', file=sys.stderr)
                    return 2
                jobs = [(name, given, mirror if where == 'own' else None) for name, given, where in jobs]
            return run_files(root, run, jobs, running)
        finally:
            run.close()
    except Ended as ended:
        print(f'sandbox: {signal.Signals(ended.signum).name} ended run.py: what it was running was stopped '
              'first, with all that it had started', file=sys.stderr)
        return 128 + ended.signum
    finally:
        for each, handler in before.items():
            signal.signal(each, handler)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

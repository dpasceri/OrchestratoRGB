"""tools/verify/sandbox: no test touches the real PC.

The guard's rules one by one (Policy), then the whole sandbox end to end: a
Python, a shell script and a node started in it, as check.py starts the test
files, each trying one thing it must not do. Each try is made so that it touches
nothing even if the guard failed: in the sandbox's PC of its own /dev holds no
device and the network holds nothing but its own loopback, the program asked for
is the harmless `--version`, a write is made into a tree made for the test, and
the Python first checks that the guard is on before it tries at all. Last, the
property helpers (tests/props.py, tests/props.mjs) as a test meets them there."""
import contextlib
import errno
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'verify'))
import check  # noqa: E402
import sandbox  # noqa: E402

_spec = importlib.util.spec_from_file_location('rgb_sandbox_guard', sandbox.SITE / 'sitecustomize.py')
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)                 # read as a module of its own: it installs nothing

HOME = '/home/owner'
RUNTIME = '/run/user/4321'
ON_LINUX = unittest.skipUnless(sys.platform.startswith('linux'), "the sandbox is this PC's own: check.py runs on Linux")
# The live ports, by number and what listens there. Pinned here, not read from the guard's
# own table: a port that went missing from that table would go unseen (with 27004 taken out
# of it, every other test passes).
LIVE = {27600: 'the live app', 27602: 'the live 3D view', 27003: "the hub service's REST",
        6743: "the hub service's light socket", 27004: 'Time Warp door', 27610: 'the beat line'}


def policy(own_net=True, **more):
    return guard.Policy(own=[more.pop('own', '/tmp/t-1')], tree=more.pop('tree', '/src/rgb'), home=HOME,
                        runtime=RUNTIME, ports=sandbox.LIVE_PORTS, programs=sandbox.PROGRAMS,
                        cards=['/dev/dri/renderD128'], own_net=own_net, nodename='thispc', **more)


@ON_LINUX
class FileRules(unittest.TestCase):
    def setUp(self):
        self.p = policy()

    def test_no_device_of_the_pc_opens(self):
        for path in ('/dev/hidraw0', '/dev/hidraw10', '/dev/i2c-3', '/dev/bus/usb/001/004', '/dev/ttyACM0',
                     '/dev/ttyS0', '/dev/tty', '/dev/uinput', '/dev/input/event3', '/dev/watchdog', '/dev/mem'):
            with self.subTest(path=path):
                said = self.p.open(path, os.O_RDONLY)
                self.assertIsNotNone(said)
                self.assertIn(path, said)

    def test_the_harmless_nodes_and_the_display_card_open(self):
        for path in ('/dev/null', '/dev/zero', '/dev/urandom', '/dev/random', '/dev/full', '/dev/shm/sem.x',
                     '/dev/fd/3', '/dev/stdout', '/dev/dri/renderD128'):
            with self.subTest(path=path):
                self.assertIsNone(self.p.open(path, os.O_RDWR))

    def test_the_ai_cards_do_not(self):
        said = self.p.open('/dev/dri/renderD129', os.O_RDWR)
        self.assertIn('not the display card', said)

    def test_the_owners_home_is_neither_read_nor_written(self):
        for name in ('.local/state/rgb/settings.json', '.local/state/rgb/beat.key', '.local/state/rgb/beat-pin',
                     '.local/state/rgb/fan-layout.json', '.config/systemd/user/rgb-app.service', '.ssh/id_ed25519'):
            with self.subTest(name=name):
                self.assertIn('read', self.p.open(f'{HOME}/{name}', os.O_RDONLY))
                self.assertIn('write', self.p.open(f'{HOME}/{name}', os.O_WRONLY | os.O_CREAT))
        self.assertIsNotNone(self.p.open(f'{RUNTIME}/rgb-app.lock', os.O_RDONLY))

    def test_the_checkout_is_read_and_not_written_but_for_byte_code(self):
        self.assertIsNone(self.p.open('/src/rgb/orchestratorgb/engine/state.py', os.O_RDONLY))
        self.assertIn('into the checkout', self.p.open('/src/rgb/orchestratorgb/page/fan-layout.js', os.O_WRONLY | os.O_TRUNC))
        self.assertIsNone(self.p.open('/src/rgb/orchestratorgb/__pycache__/x.cpython-314.pyc', os.O_WRONLY | os.O_CREAT))

    def test_the_checkout_a_pcs_own_tests_run_in_is_read_and_not_written_but_for_byte_code(self):
        """Its names are links into the checkout beside a copy of the PC's own tests
        (sandbox.Run.mirror_of): a write there would land in the checkout, or change the tests
        under the next one, wherever the guard alone keeps it."""
        own = policy(mirror='/tmp/rgb-verify-x/pc')
        self.assertIsNone(own.open('/tmp/rgb-verify-x/pc/orchestratorgb/engine/engine.py'))
        self.assertIsNone(own.open('/tmp/rgb-verify-x/pc/tests/test_x_here.py'))
        for path in ('/tmp/rgb-verify-x/pc/orchestratorgb/engine/engine.py', '/tmp/rgb-verify-x/pc/tests/made.txt'):
            with self.subTest(path=path):
                self.assertIn("into the checkout a PC's own tests run in", own.open(path, os.O_WRONLY | os.O_CREAT))
        self.assertIsNone(own.open('/tmp/rgb-verify-x/pc/tests/__pycache__/x.pyc', os.O_WRONLY | os.O_CREAT))

    def test_a_checkout_and_folders_under_dev_shm_keep_their_rules(self):
        shm = policy(tree='/dev/shm/x/rgb', own='/dev/shm/x/run/t-1')
        self.assertIn('into the checkout', shm.open('/dev/shm/x/rgb/orchestratorgb/engine/state.py', os.O_WRONLY | os.O_TRUNC))
        self.assertIsNone(shm.open('/dev/shm/x/rgb/orchestratorgb/engine/state.py', os.O_RDONLY))
        self.assertIsNone(shm.open('/dev/shm/x/run/t-1/home/x.json', os.O_RDWR | os.O_CREAT))
        self.assertIn("screen saver's lock", shm.open('/dev/shm/x/run/t-1/runtime/rgb-screensaver.lock', os.O_RDWR))
        self.assertIsNone(shm.open('/dev/shm/sem.mp-1', os.O_RDWR | os.O_CREAT))       # what Python's own locks make there

    def test_the_sandboxs_own_files_are_read_wherever_they_lie_and_never_written(self):
        # a checkout in the owner's home whose own tests run trees of their own (check.py's do),
        # or HEAD's judge unpacked in that home: every test file is run through these files
        here = f'{HOME}/Desktop/RGB/tools/verify/sandbox'
        p = policy(here=here)
        for name in ('unit.py', 'report.mjs', 'guard.mjs', 'python/sitecustomize.py'):
            with self.subTest(name=name):
                self.assertIsNone(p.open(f'{here}/{name}', os.O_RDONLY))
                self.assertIn("the sandbox's own", p.open(f'{here}/{name}', os.O_WRONLY | os.O_TRUNC))
        self.assertIn("the sandbox's own", p.open(f'{here}/new.py', os.O_WRONLY | os.O_CREAT))
        for name in ('Desktop/RGB/tools/verify/check.py', 'Desktop/RGB/orchestratorgb/engine/state.py',
                     'Desktop/RGB/tools/verify/sandbox-old/unit.py', '.local/state/rgb/settings.json'):
            with self.subTest(name=name):                       # nothing else of the home opens up
                self.assertIn("owner's home", p.open(f'{HOME}/{name}', os.O_RDONLY))

    def test_the_guard_itself_is_never_written(self):
        guard_file = str(sandbox.SITE / 'sitecustomize.py')
        self.assertIsNone(self.p.open(guard_file, os.O_RDONLY))
        self.assertIn("the sandbox's own", self.p.open(guard_file, os.O_WRONLY | os.O_TRUNC))

    def test_its_own_folders_are_its_own_and_the_screen_savers_lock_reads_only(self):
        self.assertIsNone(self.p.open('/tmp/t-1/home/x.json', os.O_RDWR | os.O_CREAT))
        self.assertIsNone(self.p.open('/tmp/t-1/runtime/rgb-screensaver.lock', os.O_RDONLY))
        self.assertIn("screen saver's lock", self.p.open('/tmp/t-1/runtime/rgb-screensaver.lock', os.O_RDWR | os.O_CREAT))

    def test_the_pcs_settings_in_sys_are_read_but_never_written(self):
        self.assertIsNone(self.p.open('/sys/class/drm/renderD128/device/boot_vga', os.O_RDONLY))
        self.assertIn('a setting of the real PC', self.p.open('/sys/class/hwmon/hwmon3/pwm1', os.O_WRONLY))
        self.assertIn('a setting of the real PC', self.p.open('/proc/sys/kernel/sysrq', os.O_WRONLY))
        self.assertIsNone(self.p.open('/proc/self/oom_score_adj', os.O_WRONLY))

    def test_a_handle_already_open_is_not_judged(self):
        self.assertIsNone(self.p.open(3, os.O_RDWR))


@ON_LINUX
class NetworkRules(unittest.TestCase):
    def setUp(self):
        self.p = policy()

    def test_no_live_service_is_reached(self):
        for port, name in LIVE.items():
            for host in ('127.0.0.1', 'localhost', '::1'):
                with self.subTest(port=port, host=host):
                    said = self.p.address((host, port))
                    self.assertIsNotNone(said, f'port {port} ({name}) is not on the guard\'s list')
                    self.assertIn(str(port), said)
                    self.assertIn(name, said)

    def test_a_server_of_its_own_is_reached(self):
        self.assertIsNone(self.p.address(('127.0.0.1', 41234)))
        self.assertIsNone(self.p.address(('::1', 41234, 0, 0)))
        self.assertIsNone(self.p.address('/tmp/t-1/tmp/door.sock'))

    def test_nothing_off_this_machine_is_reached(self):
        for host in ('192.0.2.7', '198.51.100.20', 'example.com', 'thispc'):
            with self.subTest(host=host):
                self.assertIn('off this machine', self.p.address((host, 27610)))

    def test_the_typist_and_the_desktops_sockets_are_not_reached(self):
        self.assertIn("number pad's typist", self.p.address('/run/rgb-numpad.sock', 'send to'))
        self.assertIn('outside', self.p.address(f'{RUNTIME}/bus'))
        self.assertIn('outside', self.p.address(f'{RUNTIME}/wayland-0'))
        self.assertIn('outside', self.p.address('/run/systemd/private'))

    def test_abstract_sockets_are_private_only_in_a_network_of_its_own(self):
        self.assertIsNone(self.p.address('\0/tmp/.X11-unix/X0'))
        self.assertIn('abstract', policy(own_net=False).address('\0/tmp/.X11-unix/X0'))

    def test_a_live_port_is_listened_on_only_in_a_network_of_its_own(self):
        self.assertIsNone(self.p.bind(('127.0.0.1', 27600)))
        self.assertIn('27600', policy(own_net=False).bind(('127.0.0.1', 27600)))
        self.assertIn('outside', self.p.bind(f'{RUNTIME}/door.sock'))
        self.assertIsNone(self.p.bind('/tmp/t-1/tmp/door.sock'))

    def test_only_names_of_this_machine_are_looked_up(self):
        for host in (None, '', 'localhost', '127.0.0.1', '::1', '192.0.2.1', 'thispc'):
            with self.subTest(host=host):
                self.assertIsNone(self.p.lookup(host))
        self.assertIn('example.com', self.p.lookup('example.com'))
        self.assertIn('203.0.113.8', self.p.reverse('203.0.113.8'))
        self.assertIsNone(self.p.reverse('127.0.0.1'))


@ON_LINUX
class ProgramRules(unittest.TestCase):
    def setUp(self):
        self.p = policy()

    def test_the_programs_that_reach_the_desktop_or_the_system_do_not_start(self):
        for argv in (['systemd-run', '--user', '--unit=rgb-screensaver', '--', 'python3'],
                     ['/usr/bin/systemctl', '--user', 'stop', 'rgb-screensaver.service'],
                     ['ptyxis', '--new-window'], ['xdg-open', 'http://127.0.0.1:27602/case'],
                     ['ddcutil', '-b', '21', 'getvcp', '10'], ['i2cset', '-y', '3', '0x58', '0x00'],
                     ['i2cget', '-y', '3', '0x58'], ['OpenLinkHub'], ['openrgb', '--list-devices'],
                     ['python3', '-I', '/usr/local/lib/rgb-numpad/rgb_numpad.py'], ['pkill', '-f', 'rgb-app']):
            with self.subTest(argv=argv):
                said = self.p.program(None, argv)
                self.assertIsNotNone(said)
                self.assertIn(os.path.basename(argv[0]) if argv[0] != 'python3' else 'rgb_numpad.py', said)

    def test_a_wrapper_or_a_shell_does_not_hide_them(self):
        for argv in (['timeout', '5', 'systemctl', 'is-active', 'rgb-app'], ['env', 'A=1', 'ptyxis'],
                     ['nice', '-n', '5', '/usr/bin/ddcutil', 'detect'],
                     ['/bin/sh', '-c', 'cd /tmp && systemd-run --user true'],
                     ['bash', '-c', 'echo hi; xdg-open http://x']):
            with self.subTest(argv=argv):
                self.assertIsNotNone(self.p.program(None, argv))
        self.assertIsNotNone(self.p.shell('sleep 1; systemctl --user restart rgb-app'))

    def test_the_tests_own_programs_start(self):
        for argv in (['python3', '-c', 'print(1)'], [sys.executable, '-m', 'orchestratorgb.screensaver', 'shots'],
                     ['node', '--test', 'tests/test_case_model.mjs'], ['git', 'status'], ['openssl', 'req'],
                     ['unshare', '-Urn', 'python3', '-c', 'import os'], ['ip', 'link', 'set', 'lo', 'up']):
            with self.subTest(argv=argv):
                self.assertIsNone(self.p.program(None, argv))

    def test_only_its_own_processes_are_signalled(self):
        child = subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()'], stdin=subprocess.PIPE)
        self.addCleanup(child.wait)
        self.addCleanup(child.stdin.close)
        self.assertIsNone(self.p.kill(child.pid, 15))
        self.assertIsNone(self.p.kill(os.getpid(), 10))
        self.assertIsNone(self.p.kill(1, 0))                       # asking whether it is there changes nothing
        self.assertIn('did not start', self.p.kill(1, 15))
        self.assertIn('did not start', self.p.kill(-1, 9))

    def test_a_member_once_seen_to_be_its_own_stays_so_while_it_is_that_same_process(self):
        """A group signalled twice. At the second signal a member that is being killed has been
        handed to init and has lost its environment: it is still the test's own, being the same
        number born at the same moment. One born later with that number is not, nor is a newcomer
        the test did not make; one gone since it was listed is nothing to signal."""
        p = policy()
        born = {40: 7, 41: 8}
        made = {40, 41}
        p._members = lambda group: sorted(born)
        p._born = lambda pid: born.get(pid)
        p._made_here = lambda pid, me: pid in made
        self.assertIsNone(p.kill(-40, 9))
        made.clear()                                        # dying: no parent to follow up, no environment to read
        self.assertIsNone(p.kill(-40, 9))
        born[41] = 9                                        # that number, given to a process born later
        self.assertIn('did not start', p.kill(-40, 9))
        born.update({41: 8, 42: 3})                         # a newcomer in the group that nobody here made
        self.assertIn('did not start', p.kill(-40, 9))
        born[42] = None                                     # gone between the listing and the look
        self.assertIsNone(p.kill(-40, 9))
        fresh = policy()                                    # and a test that never saw them made is refused
        fresh._members, fresh._born, fresh._made_here = p._members, (lambda pid: {40: 7, 41: 8}.get(pid)), p._made_here
        self.assertIn('did not start', fresh.kill(-40, 9))


OK_FILE = ('import unittest\n\n\nclass T(unittest.TestCase):\n'
           '    def test_it(self):\n'
           '        self.assertEqual(1 + 1, 2)\n')
# a node test file in script form (tests/test_case_parent.mjs is one): assertions at its top level
SCRIPT = "import assert from 'node:assert/strict';\nassert.equal(await Promise.resolve(1 + 1), 2);\n"


def under(path, folder):
    return str(path).startswith(str(folder).rstrip('/') + '/')


def stop_quietly(pidfd):
    """Stop the process a pidfd holds, if it still runs: that very one, whatever its number."""
    try:
        signal.pidfd_send_signal(pidfd, signal.SIGKILL)
    except ProcessLookupError:
        pass


@ON_LINUX
class TestFiles(unittest.TestCase):
    """Whole test files run as check.py runs them (run_job), and by hand (run.py), in trees
    made for each test: what a file does to the process it runs in is counted too."""

    def tree(self, files, under=None, sandbox_copy=False):
        root = Path(tempfile.mkdtemp(prefix='sandbox-tree-', dir=under))
        self.addCleanup(shutil.rmtree, root, True)
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        if sandbox_copy:                                    # run.py takes its tree from where it lies
            shutil.copytree(sandbox.HERE, root / 'tools' / 'verify' / 'sandbox',
                            ignore=shutil.ignore_patterns('__pycache__'))
        return root

    def job(self, root, path):
        run = sandbox.Run(root)
        self.addCleanup(run.close)
        return check.run_job(check.Job(path), root, run, 120, check.Stopping())

    def by_hand(self, root, *args, env=None):
        return subprocess.run([sys.executable, str(root / 'tools' / 'verify' / 'sandbox' / 'run.py'), *args],
                              capture_output=True, text=True, timeout=180, env=env)

    @unittest.skipUnless(shutil.which('node'), 'no node here')

    def test_a_node_file_that_ends_its_own_process_fails(self):
        """node:test then counts the whole file as one passing test, its failure lost."""
        for ending in ('after(() => process.exit(0));', "test('ends it', () => process.exit());"):
            with self.subTest(ending=ending):
                root = self.tree({'tests/test_x.mjs': (
                    "import test, { after } from 'node:test';\nimport assert from 'node:assert/strict';\n"
                    f"test('fails', () => assert.fail('a real failure'));\n{ending}\n")})
                job = self.job(root, 'tests/test_x.mjs')
                self.assertTrue(check.failed(job))
                self.assertEqual([kind for kind, _, _ in job.stops], ['exit'], job.stops)

    @unittest.skipUnless(shutil.which('node'), 'no node here')
    def test_a_node_a_test_starts_may_end_itself(self):
        root = self.tree({'tests/test_y.mjs': (
            "import test from 'node:test';\nimport { execFileSync } from 'node:child_process';\n"
            "test('a child ends itself', () => execFileSync(process.execPath, ['-e', 'process.exit(0)']));\n")})
        job = self.job(root, 'tests/test_y.mjs')
        self.assertFalse(check.failed(job), (job.crash, job.stops, job.tests))

    def test_a_file_that_leaves_a_process_running_fails_and_the_process_is_stopped(self):
        root = self.tree({'tests/test_left.py': (
            'import subprocess, sys, unittest\n\n\nclass T(unittest.TestCase):\n'
            '    def test_it_leaves_one(self):\n'
            "        helper = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(5)'])\n"
            "        print('helper', helper.pid, flush=True)\n")})
        job = self.job(root, 'tests/test_left.py')
        self.assertIn('left processes running', job.crash or '', job.output[-400:])
        pid = int(re.search(r'helper (\d+)', job.output).group(1))
        try:
            alive = 'time.sleep' in Path(f'/proc/{pid}/cmdline').read_text(errors='replace')
        except OSError:
            alive = False
        self.assertFalse(alive, 'the helper still runs')

    def test_a_file_that_waits_for_what_it_starts_passes(self):
        root = self.tree({'tests/test_waits.py': (
            'import subprocess, sys, unittest\n\n\nclass T(unittest.TestCase):\n'
            '    def test_it_waits(self):\n'
            "        subprocess.run([sys.executable, '-c', 'pass'], check=True)\n")})
        job = self.job(root, 'tests/test_waits.py')
        self.assertFalse(check.failed(job), (job.crash, job.stops))

    def test_the_sandboxs_own_files_are_read_where_they_lie_in_the_owners_home_and_nothing_else_there(self):
        """A checkout in the owner's home whose tests make trees of their own (check.py's tests
        do), or HEAD's judge unpacked in that home: a test file is run through the sandbox's
        files where they lie, outside its tree. They are read and never written, and nothing
        else of that home is read."""
        home = sandbox.HERE.parents[1]          # tools/verify plays the owner's home, the sandbox in it
        beside, unit = home / 'check.py', sandbox.HERE / 'unit.py'      # beside: in that home, outside the sandbox
        # no try writes a byte even if it went through: unit.py is opened to write, then closed
        files = {
            'tests/test_ok.py': OK_FILE,
            'tests/test_beside.py': ('import unittest\n\n\nclass T(unittest.TestCase):\n'
                                     f'    def test_it(self):\n        open({str(beside)!r}).close()\n'),
            'tests/test_write.py': ('import os, unittest\n\n\nclass T(unittest.TestCase):\n'
                                    '    def test_it(self):\n'
                                    f'        os.close(os.open({str(unit)!r}, os.O_WRONLY | os.O_APPEND))\n'),
            'tests/test_ok.mjs': "import test from 'node:test';\ntest('passes', () => {});\n",
            'tests/test_write.mjs': ("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                                     "import { closeSync, openSync } from 'node:fs';\n"
                                     "test('the sandbox is read-only', () => assert.throws("
                                     f"() => closeSync(openSync({json.dumps(str(unit))}, 'r+')), {{ code: 'EROFS' }}));\n"),
        }
        root = self.tree(files)
        run = sandbox.Run(root, env=dict(os.environ, HOME=str(home)))
        self.addCleanup(run.close)
        node = shutil.which('node')
        ran = {path: check.run_job(check.Job(path), root, run, 120, check.Stopping()) for path in files
               if path.endswith('.py') or (node and (path != 'tests/test_write.mjs' or run.mode == 'full'))}
        for path in ('tests/test_ok.py', 'tests/test_ok.mjs', 'tests/test_write.mjs'):
            if path in ran:
                with self.subTest(path=path):
                    job = ran[path]
                    self.assertFalse(check.failed(job), (job.crash, job.stops, job.output[-400:]))
        for path, words in (('tests/test_beside.py', ('read', str(beside), "owner's home")),
                            ('tests/test_write.py', ('write', str(unit), "the sandbox's own"))):
            with self.subTest(path=path):
                job = ran[path]
                self.assertTrue(check.failed(job))
                self.assertEqual([kind for kind, _, _ in job.stops], ['file'], job.stops)
                for word in words:
                    self.assertIn(word, job.stops[0][1])

    def test_run_py_says_how_a_file_ended(self):
        cut = ('import os, unittest\n\n\nclass T(unittest.TestCase):\n'
               '    def test_1(self):\n        pass\n\n'
               '    def test_2(self):\n        os._exit(0)\n\n'
               '    def test_3(self):\n        self.fail("never seen")\n')
        killed = ('import os, signal, unittest\n\n\nclass T(unittest.TestCase):\n'
                  '    def test_it(self):\n        os.kill(os.getpid(), signal.SIGKILL)\n')
        root = self.tree({'tests/test_ok.py': OK_FILE, 'tests/test_cut.py': cut, 'tests/test_killed.py': killed},
                         sandbox_copy=True)
        self.assertEqual(self.by_hand(root, 'tests/test_ok.py').returncode, 0)
        ended = self.by_hand(root, 'tests/test_cut.py')
        self.assertEqual(ended.returncode, 1)
        self.assertIn('before its tests were counted', ended.stderr)
        self.assertEqual(self.by_hand(root, 'tests/test_killed.py').returncode, 128 + 9)
        self.assertEqual(self.by_hand(root, '--', 'sh', '-c', 'kill -9 $$').returncode, 128 + 9)
        self.assertEqual(self.by_hand(root, '--', 'sh', '-c', 'exit 3').returncode, 3)

    def test_the_checkout_is_read_only_to_everything_a_test_runs(self):
        """Python's open() meets the guard (FileRules); a folder made, a file renamed or
        removed, a shell's write and node's meet a read-only checkout. Only writing is taken
        away: a script there still runs. In a tree made for
        this test."""
        writes = ('import errno, os, subprocess, unittest\n\nTREE = os.environ["RGB_SANDBOX_TREE"]\n\n\n'
                  'class T(unittest.TestCase):\n'
                  '    def refused(self, act):\n'
                  '        with self.assertRaises(OSError) as caught:\n'
                  '            act()\n'
                  '        self.assertEqual(caught.exception.errno, errno.EROFS)\n\n'
                  '    def test_no_way_of_writing_goes_through(self):\n'
                  '        self.refused(lambda: os.mkdir(os.path.join(TREE, "made")))\n'
                  '        self.refused(lambda: os.rename(os.path.join(TREE, "THANKS.md"), os.path.join(TREE, "gone.md")))\n'
                  '        self.refused(lambda: os.remove(os.path.join(TREE, "LICENSE")))\n'
                  '        done = subprocess.run(["sh", "-c", "echo more >> README.md"], cwd=TREE, capture_output=True, text=True)\n'
                  '        self.assertNotEqual(done.returncode, 0)\n'
                  '        self.assertIn("Read-only", done.stderr)\n')
        script = ('import os, subprocess, unittest\n\n\nclass T(unittest.TestCase):\n'
                  '    def test_a_script_there_still_runs(self):\n'
                  '        done = subprocess.run([os.path.join(os.environ["RGB_SANDBOX_TREE"], "tools", "hello.sh")],\n'
                  '                              capture_output=True, text=True)\n'
                  '        self.assertEqual(done.stdout.strip(), "hello from the checkout")\n')
        files = {'README.md': 'the readme\n', 'THANKS.md': 'thanks\n', 'LICENSE': 'the licence\n',
                 'tools/hello.sh': '#!/bin/sh\necho hello from the checkout\n', 'tests/test_writes.py': writes,
                 'tests/test_script.py': script,
                 'tests/test_writes.mjs': ("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                                           "import { mkdirSync, writeFileSync } from 'node:fs';\nimport { join } from 'node:path';\n"
                                           'const tree = process.env.RGB_SANDBOX_TREE;\n'
                                           "test('node writes nothing there', () => {\n"
                                           "  assert.throws(() => writeFileSync(join(tree, 'README.md'), 'over\\n'), { code: 'EROFS' });\n"
                                           "  assert.throws(() => mkdirSync(join(tree, 'made')), { code: 'EROFS' });\n"
                                           '});\n'
                                           "test('nor by a name from its working folder, the checkout', () => {\n"
                                           '  assert.equal(process.cwd(), tree);\n'
                                           "  assert.throws(() => writeFileSync('README.md', 'over\\n'), { code: 'EROFS' });\n"
                                           "  assert.throws(() => mkdirSync('made'), { code: 'EROFS' });\n"
                                           '});\n')}
        root = self.tree(files)
        (root / 'tools' / 'hello.sh').chmod(0o755)
        before = sorted(str(p.relative_to(root)) for p in root.rglob('*'))
        run = sandbox.Run(root)
        self.addCleanup(run.close)
        if run.mode != 'full':
            self.skipTest('this machine gives a test no PC of its own: the guard alone holds Python\'s open()')
        paths = ['tests/test_writes.py'] + (['tests/test_writes.mjs'] if shutil.which('node') else [])
        if not os.statvfs(root).f_flag & os.ST_NOEXEC:          # where the tree lies, a script may run
            paths.append('tests/test_script.py')
        for path in paths:
            with self.subTest(path=path):
                job = check.run_job(check.Job(path), root, run, 120, check.Stopping())
                self.assertFalse(check.failed(job), (job.crash, job.stops, job.output[-800:]))
        self.assertEqual(sorted(str(p.relative_to(root)) for p in root.rglob('*')), before)
        self.assertEqual((root / 'README.md').read_text(), 'the readme\n')

    def test_a_pcs_own_tests_run_as_the_checkouts_in_a_checkout_of_their_own_that_takes_no_write(self):
        """A PC's own tests (sandbox.own_tests(), which a test never sees where they lie) run in
        a checkout made for them (Run.mirror_of): they import the code and what the tests use
        by the names a test of the checkout does, in check.py and by hand alike, and neither
        that checkout nor the checkout itself takes a write from them. A name the checkout's
        tests/ has is refused for one of them, saying which. In a tree made for this test."""
        mine = ('import errno, os, unittest\nfrom pathlib import Path\n\nfrom helper import HELPED\n'
                'from orchestratorgb.thing import VALUE\n\nHERE = Path(__file__).resolve().parent\n\n\n'
                'class T(unittest.TestCase):\n'
                '    def test_it_finds_the_code_and_what_the_tests_use(self):\n'
                '        self.assertEqual((HELPED, VALUE), (True, 7))\n'
                "        self.assertEqual((HERE.parent / 'orchestratorgb' / 'thing.py').read_text(), 'VALUE = 7\\n')\n\n"
                '    def test_its_checkout_takes_no_write(self):\n'
                "        for made in (HERE.parent / 'orchestratorgb' / 'made', HERE / 'made'):\n"
                '            with self.assertRaises(OSError) as caught:\n'
                '                os.mkdir(made)\n'
                '            self.assertEqual(caught.exception.errno, errno.EROFS)\n')
        mine_js = ("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                   "import { mkdirSync, readFileSync } from 'node:fs';\nimport { helped } from './helper.mjs';\n"
                   "test('it finds the code and what the tests use', () => {\n"
                   '  assert.equal(helped, true);\n'
                   "  assert.equal(readFileSync(new URL('../orchestratorgb/thing.py', import.meta.url), 'utf8'), 'VALUE = 7\\n');\n"
                   '});\n'
                   "test('its checkout takes no write', () => {\n"
                   "  assert.throws(() => mkdirSync(new URL('../orchestratorgb/made', import.meta.url)), { code: 'EROFS' });\n"
                   "  assert.throws(() => mkdirSync(new URL('./made', import.meta.url)), { code: 'EROFS' });\n"
                   '});\n')
        root = self.tree({'orchestratorgb/__init__.py': '', 'orchestratorgb/thing.py': 'VALUE = 7\n', 'tests/helper.py': 'HELPED = True\n',
                          'tests/helper.mjs': 'export const helped = true;\n', 'tests/test_repo.py': OK_FILE},
                         sandbox_copy=True)
        own = Path(tempfile.mkdtemp(prefix='sandbox-own-'))
        self.addCleanup(shutil.rmtree, own, True)
        (own / 'test_mine_here.py').write_text(mine)
        paths = ['tests/test_mine_here.py']
        if shutil.which('node'):
            (own / 'test_mine_here.mjs').write_text(mine_js)
            paths.append('tests/test_mine_here.mjs')
        seen = lambda folder: sorted(str(p.relative_to(folder)) for p in folder.rglob('*') if '__pycache__' not in p.parts)
        before, theirs = seen(root), seen(own)
        run = sandbox.Run(root)
        self.addCleanup(run.close)
        if run.mode != 'full':
            self.skipTest("this machine gives a test no PC of its own: the guard alone holds Python's open()")
        mirror = run.mirror_of(own)
        self.assertIn(str(mirror), run.read_only())
        for path in paths:
            with self.subTest(path=path):
                job = check.run_job(check.Job(path, own=mirror), root, run, 120, check.Stopping())
                self.assertFalse(check.failed(job), (job.crash, job.stops, job.output[-800:]))
                self.assertEqual(len(job.tests), 2, job.output[-800:])
        done = self.by_hand(root, str(own / 'test_mine_here.py'))
        self.assertEqual(done.returncode, 0, done.stderr[-800:])
        self.assertEqual((seen(root), seen(own)), (before, theirs))
        (own / 'test_repo.py').write_text(OK_FILE)
        again = sandbox.Run(root)
        self.addCleanup(again.close)
        with self.assertRaises(OSError) as caught:
            again.mirror_of(own)
        self.assertIn('test_repo.py', str(caught.exception))
        done = self.by_hand(root, str(own / 'test_mine_here.py'))
        self.assertEqual(done.returncode, 2, done.stderr[-800:])
        self.assertIn('test_repo.py', done.stderr)

    def test_a_command_writes_nothing_into_the_checkout_by_a_name_from_its_working_folder(self):
        """A command starts in the checkout, the folder it was given before its PC of its own
        was made: by a name from there it would write the folder beneath the read-only one
        (`run.py -- sh -c 'echo more >> README.md'`). It starts in the read-only one."""
        root = self.tree({'README.md': 'the readme\n'}, sandbox_copy=True)
        run = sandbox.Run(root)
        run.close()
        if run.mode != 'full':
            self.skipTest('this machine gives a test no PC of its own')
        done = self.by_hand(root, '--', 'sh', '-c', 'echo more >> README.md')
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('Read-only', done.stderr)
        self.assertEqual((root / 'README.md').read_text(), 'the readme\n')

    def test_run_py_judges_a_file_as_check_py_does(self):
        """A file that leaves a process running, or in which no test runs, fails by hand too,
        as it fails in check.py; what was left is stopped."""
        left = ('import subprocess, sys, unittest\n\n\nclass T(unittest.TestCase):\n'
                '    def test_it_leaves_one(self):\n'
                "        helper = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(5)'])\n"
                "        print('helper', helper.pid, flush=True)\n")
        files = {'tests/test_ok.py': OK_FILE, 'tests/test_left.py': left,
                 'tests/test_none.py': OK_FILE.replace('(unittest.TestCase)', ''),
                 'tests/test_ok.mjs': "import test from 'node:test';\ntest('passes', () => {});\n",
                 'tests/test_script.mjs': SCRIPT,           # one test: the script, run whole
                 'tests/test_none.mjs': "import { describe } from 'node:test';\ndescribe('no test in it', () => {});\n"}
        root = self.tree(files, sandbox_copy=True)
        done = self.by_hand(root, 'tests/test_left.py')
        self.assertEqual(done.returncode, 1, done.stderr[-600:])
        self.assertIn(sandbox.LEFT_RUNNING, done.stderr)
        pid = int(re.search(r'helper (\d+)', done.stdout + done.stderr).group(1))
        try:
            alive = 'time.sleep' in Path(f'/proc/{pid}/cmdline').read_text(errors='replace')
        except OSError:
            alive = False
        self.assertFalse(alive, 'the helper still runs')
        node = shutil.which('node')
        for path, code in (('tests/test_none.py', 1), ('tests/test_ok.py', 0),
                           *((('tests/test_none.mjs', 1), ('tests/test_ok.mjs', 0), ('tests/test_script.mjs', 0))
                             if node else ())):
            with self.subTest(path=path):
                done = self.by_hand(root, path)
                self.assertEqual(done.returncode, code, done.stderr[-600:])
                self.assertEqual(sandbox.NO_TESTS in done.stderr, code == 1, done.stderr[-600:])

    def test_run_py_stops_the_file_and_all_it_started_however_it_is_ended(self):
        """A file runs in a session of its own, so a signal to run.py's group does not reach
        it. Ctrl-C, SIGTERM (as `timeout` sends it) and SIGHUP (as a closed terminal sends it)
        each end run.py, which first stops the file and what the file started. That each has
        ended is the kernel's word:
        a pidfd reads once its process has ended."""
        waits = ('import os, subprocess, sys, unittest\n\n\nclass T(unittest.TestCase):\n'
                 '    def test_it_waits(self):\n'
                 "        helper = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
                 "        print('running', os.getpid(), helper.pid, flush=True)\n"
                 '        helper.wait()\n')
        root = self.tree({'tests/test_waits.py': waits}, sandbox_copy=True)
        for ending in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(ending=ending.name):
                errors = root / f'run-{ending.name}.txt'
                with open(errors, 'w') as sink:
                    by_hand = subprocess.Popen([sys.executable, str(root / 'tools' / 'verify' / 'sandbox' / 'run.py'),
                                                'tests/test_waits.py'], stdout=subprocess.PIPE, stderr=sink, text=True,
                                               start_new_session=True)
                self.addCleanup(by_hand.stdout.close)
                line = by_hand.stdout.readline()                # the file's own word that it runs
                if not line.startswith('running '):
                    by_hand.kill()
                    by_hand.wait()
                    self.fail(errors.read_text()[-800:])
                pids = [int(word) for word in line.split()[1:]]
                watched = [os.pidfd_open(pid) for pid in pids]
                for fd in watched:
                    self.addCleanup(os.close, fd)
                    self.addCleanup(stop_quietly, fd)           # whatever happens here, nothing is left
                os.killpg(by_hand.pid, ending)
                self.assertEqual(by_hand.wait(timeout=120), 128 + ending, errors.read_text()[-800:])
                self.assertIn(f'{ending.name} ended run.py', errors.read_text())
                for pid, fd in zip(pids, watched):
                    # run.py waited for the file; the helper was sent SIGKILL with it, and ends at
                    # once: the bound is there only so that a process left running fails, not hangs
                    ended = select.select([fd], [], [], 20)[0]
                    self.assertEqual(ended, [fd], f'process {pid} still runs after run.py ended')

    def test_a_signal_ignored_when_run_py_began_stays_ignored(self):
        """Under nohup, or put in the background by a script (which ignores Ctrl-C there),
        run.py outlives those signals, though it takes the endings over (under nohup a closed
        terminal's SIGHUP does not end it). Sent after the two
        ignored ones, SIGTERM is the one that ends it: a SIGHUP or SIGINT taken over would
        have ended it first, by its lower number."""
        waits = ('import os, subprocess, sys, unittest\n\n\nclass T(unittest.TestCase):\n'
                 '    def test_it_waits(self):\n'
                 "        helper = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])\n"
                 "        print('running', os.getpid(), helper.pid, flush=True)\n"
                 '        helper.wait()\n')
        root = self.tree({'tests/test_waits.py': waits}, sandbox_copy=True)
        errors = root / 'run.txt'
        with open(errors, 'w') as sink:
            by_hand = subprocess.Popen(['sh', '-c', 'trap "" HUP INT; exec "$0" "$@"', sys.executable,
                                        str(root / 'tools' / 'verify' / 'sandbox' / 'run.py'), 'tests/test_waits.py'],
                                       stdout=subprocess.PIPE, stderr=sink, text=True, start_new_session=True)
        self.addCleanup(by_hand.stdout.close)
        line = by_hand.stdout.readline()
        if not line.startswith('running '):
            by_hand.kill()
            by_hand.wait()
            self.fail(errors.read_text()[-800:])
        watched = [os.pidfd_open(int(word)) for word in line.split()[1:]]
        for fd in watched:
            self.addCleanup(os.close, fd)
            self.addCleanup(stop_quietly, fd)
        for ending in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
            os.killpg(by_hand.pid, ending)
        self.assertEqual(by_hand.wait(timeout=120), 128 + signal.SIGTERM, errors.read_text()[-800:])
        said = errors.read_text()
        self.assertIn('SIGTERM ended run.py', said)
        self.assertNotIn('SIGHUP ended', said)
        self.assertNotIn('SIGINT ended', said)
        for fd in watched:
            self.assertEqual(select.select([fd], [], [], 20)[0], [fd], 'a process of the file still runs')

    def test_a_signal_while_the_run_is_made_ends_run_py_with_the_run_taken_down(self):
        """A SIGTERM while run.py still makes its run (here as the stand-ins are written) waits
        until the run is there, then takes it down whole: nothing is run and the run's folder
        is gone (one in run.py's first tenth of a second too). Run in this process, so the
        moment is the test's to choose."""
        spec = importlib.util.spec_from_file_location('rgb_sandbox_run', sandbox.HERE / 'run.py')
        run_py = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run_py)
        made, real = [], sandbox.Run.make_shims

        def shims_and_a_signal(run):
            made.append(run.folder)
            os.kill(os.getpid(), signal.SIGTERM)            # as `timeout` sends it
            real(run)
        said = io.StringIO()
        with mock.patch.object(sandbox.Run, 'make_shims', shims_and_a_signal), contextlib.redirect_stderr(said):
            code = run_py.main(['tests/test_nothing_is_run.py'])
        self.assertEqual(code, 128 + signal.SIGTERM, said.getvalue())
        self.assertIn('SIGTERM ended run.py', said.getvalue())
        self.assertNotIn('test_nothing_is_run', said.getvalue())
        self.assertEqual(len(made), 1)
        self.assertFalse(made[0].exists(), f'the run\'s folder {made[0]} was left behind')
        self.assertEqual(signal.sigpending(), set())

    def test_the_owners_home_is_read_only_to_everything_a_test_runs(self):
        """In a test's PC of its own the owner's home is read-only to every program, as the
        checkout is: a folder made, a file renamed or removed, a shell's write and node's,
        not only Python's open(). Its private folders
        are still seen empty, the rest can still be read, and what a test writes goes into its
        own folders as before. In a home made for this test, with its checkout in it."""
        home = Path(tempfile.mkdtemp(prefix='sandbox-home-'))
        self.addCleanup(shutil.rmtree, home, True)
        (home / 'profile').write_text("the owner's\n")
        (home / '.config').mkdir()
        (home / '.config' / 'settings').write_text('kept from every test\n')
        writes = ('import errno, os, subprocess, unittest\n\nHOME_ = os.environ["RGB_SANDBOX_HOME"]\n\n\n'
                  'class T(unittest.TestCase):\n'
                  '    def refused(self, act):\n'
                  '        with self.assertRaises(OSError) as caught:\n'
                  '            act()\n'
                  '        self.assertEqual(caught.exception.errno, errno.EROFS)\n\n'
                  '    def test_nothing_in_the_home_is_written(self):\n'
                  '        self.refused(lambda: os.mkdir(os.path.join(HOME_, "made")))\n'
                  '        self.refused(lambda: os.rename(os.path.join(HOME_, "profile"), os.path.join(HOME_, "gone")))\n'
                  '        self.refused(lambda: os.remove(os.path.join(HOME_, "profile")))\n'
                  '        done = subprocess.run(["sh", "-c", "echo more >> profile"], cwd=HOME_, capture_output=True,\n'
                  '                              text=True)\n'
                  '        self.assertNotEqual(done.returncode, 0)\n'
                  '        self.assertIn("Read-only", done.stderr)\n\n'
                  '    def test_its_private_folders_are_seen_empty_and_the_rest_is_read(self):\n'
                  '        self.assertEqual(os.listdir(os.path.join(HOME_, ".config")), [])\n'
                  '        done = subprocess.run(["cat", "profile"], cwd=HOME_, capture_output=True, text=True)\n'
                  '        self.assertEqual(done.stdout, "the owner\'s\\n")\n\n'
                  '    def test_its_own_folders_are_written(self):\n'
                  '        for name in ("HOME", "TMPDIR", "XDG_CACHE_HOME", "XDG_STATE_HOME"):\n'
                  '            with open(os.path.join(os.environ[name], "made"), "w") as out:\n'
                  '                out.write("its own\\n")\n')
        node = ("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                "import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';\nimport { join } from 'node:path';\n"
                'const home = process.env.RGB_SANDBOX_HOME;\n'
                "test('node writes nothing in the home, and reads it', () => {\n"
                "  assert.throws(() => writeFileSync(join(home, 'zz'), 'x\\n'), { code: 'EROFS' });\n"
                "  assert.throws(() => mkdirSync(join(home, 'made')), { code: 'EROFS' });\n"
                "  assert.equal(readFileSync(join(home, 'profile'), 'utf8'), \"the owner's\\n\");\n"
                '});\n')
        root = self.tree({'tests/test_home.py': writes, 'tests/test_home.mjs': node}, under=home)
        before = sorted(str(p.relative_to(home)) for p in home.rglob('*'))
        run = sandbox.Run(root, env=dict(os.environ, HOME=str(home)))
        self.addCleanup(run.close)
        if run.mode != 'full':
            self.skipTest("this machine gives a test no PC of its own: the guard alone keeps Python's open() "
                          "from the owner's home")
        for path in ['tests/test_home.py'] + (['tests/test_home.mjs'] if shutil.which('node') else []):
            with self.subTest(path=path):
                job = check.run_job(check.Job(path), root, run, 120, check.Stopping())
                self.assertFalse(check.failed(job), (job.crash, job.stops, job.output[-800:]))
                self.assertTrue(job.tests)
        self.assertEqual(sorted(str(p.relative_to(home)) for p in home.rglob('*')), before)
        self.assertEqual((home / 'profile').read_text(), "the owner's\n")

    def test_a_filesystem_mounted_in_the_home_is_read_only_too(self):
        """A disk mounted inside the owner's home is kept as the home is (with only the home's
        own mount made read-only, a test's shell could write into a filesystem mounted at the
        home's mnt/). Here a made-up home holds a tmpfs,
        mounted in a mount namespace of this test's own (no mount of the PC's is touched), and
        run.py runs a file there that writes into it."""
        home = Path(tempfile.mkdtemp(prefix='sandbox-home-'))
        self.addCleanup(shutil.rmtree, home, True)
        (home / 'mnt').mkdir()
        writes = ('import errno, os, subprocess, unittest\n\nHOME_ = os.environ["RGB_SANDBOX_HOME"]\n'
                  'MNT = os.path.join(HOME_, "mnt")\n\n\n'
                  'class T(unittest.TestCase):\n'
                  '    def test_what_is_mounted_in_the_home_is_not_written(self):\n'
                  '        self.assertTrue(os.path.ismount(MNT))          # the made-up disk is there\n'
                  '        with self.assertRaises(OSError) as caught:\n'
                  '            os.mkdir(os.path.join(MNT, "made"))\n'
                  '        self.assertEqual(caught.exception.errno, errno.EROFS)\n'
                  '        done = subprocess.run(["sh", "-c", "echo more > mnt/written"], cwd=HOME_, capture_output=True,\n'
                  '                              text=True)\n'
                  '        self.assertNotEqual(done.returncode, 0)\n'
                  '        self.assertIn("Read-only", done.stderr)\n')
        root = self.tree({'tests/test_mounted.py': writes}, under=home, sandbox_copy=True)
        mounts = Path(tempfile.mkdtemp(prefix='sandbox-mounts-'))       # outside the home: the helper is not under test
        self.addCleanup(shutil.rmtree, mounts, True)
        helper = mounts / 'mounted.py'
        helper.write_text(
            'import ctypes, os, sys\n'
            'uid, gid = os.getuid(), os.getgid()\n'
            'os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)\n'
            "for name, text in (('setgroups', 'deny'), ('uid_map', f'{uid} {uid} 1'), ('gid_map', f'{gid} {gid} 1')):\n"
            "    with open(f'/proc/self/{name}', 'w') as out:\n"
            '        out.write(text)\n'
            'libc = ctypes.CDLL(None, use_errno=True)\n'
            "if libc.mount(None, b'/', None, (1 << 14) | (1 << 18), None) != 0:            # private, recursively\n"
            "    sys.exit(f'private: {os.strerror(ctypes.get_errno())}')\n"
            "if libc.mount(b'made-up', os.fsencode(sys.argv[1]), b'tmpfs', 0, None) != 0:\n"
            "    sys.exit(f'tmpfs: {os.strerror(ctypes.get_errno())}')\n"
            'os.execv(sys.executable, [sys.executable, *sys.argv[2:]])\n')
        run = sandbox.Run(root, env=dict(os.environ, HOME=str(home)))
        mode = run.mode
        run.close()
        if mode != 'full':
            self.skipTest("this machine gives a test no PC of its own: the guard alone keeps Python's open() "
                          "from the owner's home")
        done = subprocess.run([sys.executable, str(helper), str(home / 'mnt'),
                               str(root / 'tools' / 'verify' / 'sandbox' / 'run.py'), 'tests/test_mounted.py'],
                              cwd=root, env=dict(os.environ, HOME=str(home)), capture_output=True, text=True, timeout=180)
        self.assertEqual(done.returncode, 0, done.stdout[-800:] + done.stderr[-800:])
        self.assertIn('a PC of its own', done.stderr)
        self.assertRegex(done.stderr, r'Ran 1 test.*\n+OK')

    def test_a_long_temporary_folder_leaves_room_for_a_tests_sockets(self):
        """A socket's path has 107 bytes at most, and a test makes its sockets in its own
        folders: with a TMPDIR some 100 bytes long, seven tests failed with "AF_UNIX path too
        long". Such a run is made in ELSEWHERE (/tmp) when it has room there. A
        short folder of this test's own plays /tmp, so the real one's room is never needed, and
        the run is made as from a terminal (outside this test's sandbox), as a person would."""
        long = Path(tempfile.mkdtemp(prefix='sandbox-long-')) / ('a-temporary-folder-' * 5)
        long.mkdir()
        self.addCleanup(shutil.rmtree, long.parent, True)
        short = Path(tempfile.mkdtemp(prefix='s', dir='/dev/shm'))
        self.addCleanup(shutil.rmtree, short, True)
        sockets = ('import os, socket, tempfile, unittest\n\n\nclass T(unittest.TestCase):\n'
                   '    def test_its_sockets_fit_in_its_own_folders(self):\n'
                   "        for folder in (os.environ['XDG_RUNTIME_DIR'], tempfile.mkdtemp(prefix='e2e-deck-test-')):\n"
                   '            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as door:\n'
                   "                door.bind(os.path.join(folder, 'rgb-cardfans.sock'))\n")
        root = self.tree({'tests/test_sockets.py': sockets})
        outside = {k: v for k, v in os.environ.items() if not k.startswith('RGB_SANDBOX')}
        with mock.patch.object(sandbox, 'ELSEWHERE', str(short)):
            run = sandbox.Run(root, folder=long / 'run', env=outside)
        self.addCleanup(run.close)
        self.assertTrue(under(run.folder, short), run.folder)
        job = check.run_job(check.Job('tests/test_sockets.py'), root, run, 120, check.Stopping())
        self.assertFalse(check.failed(job), (job.crash, job.stops, job.output[-800:]))

    def test_a_tree_and_a_temporary_folder_under_dev_shm_are_there_in_the_pc_of_its_own(self):
        shm = Path(tempfile.mkdtemp(prefix='sandbox-shm-', dir='/dev/shm'))
        self.addCleanup(shutil.rmtree, shm, True)
        (shm / 'tmp').mkdir()
        root = self.tree({'tests/test_ok.py': OK_FILE}, under=shm, sandbox_copy=True)
        done = self.by_hand(root, 'tests/test_ok.py', env=dict(os.environ, TMPDIR=str(shm / 'tmp')))
        self.assertEqual(done.returncode, 0, done.stderr[-600:])
        self.assertIn('OK', done.stderr)

    def test_dev_or_dev_shm_itself_as_a_folder_of_the_run_is_refused_in_one_plain_line(self):
        run = sandbox.Run(ROOT)
        run.close()
        if run.mode != 'full':
            self.skipTest('this machine gives a test no /dev of its own')
        root = self.tree({'tests/test_ok.py': OK_FILE}, sandbox_copy=True)
        done = self.by_hand(root, 'tests/test_ok.py', env=dict(os.environ, TMPDIR='/dev/shm'))
        self.assertNotEqual(done.returncode, 0)
        self.assertIn('/dev/shm itself', done.stderr)


@ON_LINUX
class RoomRules(unittest.TestCase):
    def test_a_temporary_folder_without_room_is_said_at_once(self):
        # a Python whose files may not grow past 1 MB: the sandbox's 32 MB look is refused, and
        # nothing is left behind (check.py says so before a single test runs)
        code = ('import resource, signal, sys, tempfile\n'
                'signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n'
                'resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))\n'
                f'sys.path.insert(0, {str(ROOT / "tools" / "verify")!r})\n'
                'import sandbox\n'
                'try:\n'
                f'    sandbox.Run({str(ROOT)!r}, folder=tempfile.mkdtemp())\n'
                'except OSError as error:\n'
                '    print("refused", error.errno)\n')
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True, timeout=60,
                                  env=dict(os.environ, TMPDIR=folder))
            self.assertEqual(done.stdout.strip(), 'refused 27', done.stderr)     # EFBIG: the file may not grow
            self.assertEqual(os.listdir(folder), [])


@ON_LINUX
class FolderRules(unittest.TestCase):
    """Where a run's folder is made, and how long its tests' folders are."""

    def test_a_long_run_folder_moves_only_where_there_is_room(self):
        """A run too long for its tests' sockets is made in ELSEWHERE (/tmp) only when the
        room a run needs is there: by statvfs's count, then by writing it, for a user's share
        of /tmp used up shows in no count. Else it stays where it is: a long TMPDIR with room
        to spare, left for a full /tmp, would run nothing.
        A folder of this test's own plays /tmp, and the run is made as from a terminal."""
        long = Path(tempfile.mkdtemp(prefix='sandbox-long-')) / ('a-temporary-folder-' * 5)
        long.mkdir()
        self.addCleanup(shutil.rmtree, long.parent, True)
        short = Path(tempfile.mkdtemp(prefix='sandbox-short-'))
        self.addCleanup(shutil.rmtree, short, True)
        outside = {k: v for k, v in os.environ.items() if not k.startswith('RGB_SANDBOX')}
        written = sandbox.roomy

        def no_share(folder):                   # room by the count, and none for this user there
            if under(folder, short):
                raise OSError(errno.EDQUOT, 'Disk quota exceeded')
            written(folder)

        for room, writes, moved in ((sandbox.ROOM_MB, written, True), (sandbox.ROOM_MB - 1, written, False),
                                    (sandbox.ROOM_MB, no_share, False)):
            with self.subTest(counted=room, written=writes.__name__):
                with mock.patch.object(sandbox, 'ELSEWHERE', str(short)), \
                        mock.patch.object(sandbox, 'room_mb', lambda path, room=room: room if path == str(short) else 0), \
                        mock.patch.object(sandbox, 'roomy', writes):
                    run = sandbox.Run(ROOT, folder=long / 'run', env=outside)
                run.close()
                self.assertEqual(under(run.folder, short), moved, run.folder)
                self.assertEqual(run.folder == long / 'run', not moved, run.folder)
                self.assertEqual(os.listdir(short), [])             # nothing is left where it did not go

    def test_room_is_what_this_user_may_write_by_the_count(self):
        held = os.statvfs_result((4096, 1024, 1 << 20, 900 << 10, 100 << 10, 0, 0, 0, 0, 255))
        with mock.patch.object(sandbox.os, 'statvfs', return_value=held):
            self.assertEqual(sandbox.room_mb('/anywhere'), 100)     # f_bavail blocks of f_frsize: not root's share
        self.assertEqual(sandbox.room_mb('/no/such/folder'), 0)

    def test_a_run_and_its_caches_are_made_outside_the_checkout_and_the_home(self):
        """A test sees the checkout, and in its PC of its own the owner's home, read-only: a run
        given a folder in either is made in ELSEWHERE (/tmp) instead, and caches a run would
        share in either are made in the run's own folder. A folder of this test's own plays /tmp."""
        top = Path(tempfile.mkdtemp(prefix='sandbox-places-'))
        self.addCleanup(shutil.rmtree, top, True)
        root, home, elsewhere = top / 'checkout', top / 'home', top / 'elsewhere'
        for folder in (root / 'tests', home, elsewhere):
            folder.mkdir(parents=True)
        outside = dict(os.environ, HOME=str(home))
        with mock.patch.object(sandbox, 'ELSEWHERE', str(elsewhere)):
            for given in (root / 'run', home / 'run'):
                with self.subTest(given=str(given.relative_to(top))):
                    run = sandbox.Run(root, folder=given, env=outside)
                    run.close()
                    self.assertTrue(under(run.folder, elsewhere), run.folder)
                    self.assertFalse(given.exists())
            for temporary in (root / 'tmp', home / 'tmp'):
                temporary.mkdir()
                with self.subTest(temporary=str(temporary.relative_to(top))), \
                        mock.patch.object(tempfile, 'gettempdir', return_value=str(temporary)):
                    run = sandbox.Run(root, env=outside)
                    run.close()
                    self.assertTrue(under(run.folder, elsewhere), run.folder)
                    self.assertEqual(run.caches, run.folder / 'caches')
                    self.assertEqual(run.read_only(), [str(root), str(sandbox.HERE), str(home)])
                    self.assertEqual(os.listdir(temporary), [])

    def test_a_pcs_own_tests_are_kept_in_the_folder_the_app_keeps_as_its_own(self):
        """sandbox.own_tests() writes orchestratorgb/state.state_dir()'s rule out again, so that the
        checks load nothing of the code they judge: the two name one folder."""
        from orchestratorgb.engine import state
        for env in ({'HOME': '/home/owner'}, {'HOME': '/home/owner', 'XDG_STATE_HOME': '/var/owner-state'}):
            with self.subTest(env=env), mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(sandbox.own_tests(), state.state_dir() / 'tests')
                self.assertEqual(sandbox.own_tests(env), state.state_dir() / 'tests')

    def test_a_tests_folder_keeps_to_folder_most_with_as_much_of_its_name_as_fits(self):
        """Each test's folders are named after it, cut so that the whole keeps to FOLDER_MOST
        bytes (its sockets must fit in it), but never to less than NAME_LEAST of its name."""
        top = Path(tempfile.mkdtemp(prefix='s', dir='/dev/shm'))
        self.addCleanup(shutil.rmtree, top, True)
        name = 'test_' + 'a_long_name_' * 8
        inside = dict(os.environ, RGB_SANDBOX='1')          # a run made in a test stays where it is given
        short = sandbox.Run(ROOT, folder=top / 'run', env=inside)
        self.addCleanup(short.close)
        folder = short.folders(name)
        self.assertEqual(len(str(folder)), sandbox.FOLDER_MOST, folder)
        self.assertTrue(name.startswith(folder.name.rsplit('-', 1)[0]), folder)
        long = sandbox.Run(ROOT, folder=top / ('x' * sandbox.FOLDER_MOST), env=inside)
        self.addCleanup(long.close)
        self.assertEqual(len(long.folders(name).name.rsplit('-', 1)[0]), sandbox.NAME_LEAST)


@ON_LINUX
class CacheRules(unittest.TestCase):
    def test_the_shared_caches_are_taken_only_when_this_user_alone_may_write_them(self):
        # every test runs what is compiled there: a folder another could write is not used
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tempfile, 'gettempdir', return_value=folder):
            shared = Path(folder) / f'rgb-verify-cache-{os.getuid()}'
            self.assertEqual(sandbox.own_caches(Path(folder) / 'run'), shared)
            self.assertEqual(shared.stat().st_mode & 0o777, 0o700)
            shared.chmod(0o777)
            self.assertEqual(sandbox.own_caches(Path(folder) / 'run'), Path(folder) / 'run' / 'caches')


@ON_LINUX
class EndToEnd(unittest.TestCase):
    """The sandbox as check.py makes it, with a test's own folders and log."""

    @classmethod
    def setUpClass(cls):
        cls.run_ = sandbox.Run(ROOT)

    @classmethod
    def tearDownClass(cls):
        cls.run_.close()

    def inside(self, argv, env=None):
        """argv in the sandbox: (exit code, what it printed, the stops the log holds)."""
        folder = self.run_.folders('probe')
        self.addCleanup(self.run_.done, folder)
        environment = self.run_.environment(folder, {'RGB_SANDBOX_NAME': 'the probe', **(env or {})})
        done = subprocess.run(self.run_.command(argv, folder), cwd=ROOT, env=environment, capture_output=True,
                              text=True, timeout=120)
        return done.returncode, done.stdout + done.stderr, self.run_.stops(folder), folder

    def python(self, attempt):
        """A Python in the sandbox that makes `attempt` (one statement), but only with the guard on."""
        code = ('import os, socket, subprocess, sys, threading\n'
                'import sitecustomize\n'
                'if not getattr(sitecustomize, "INSTALLED", False):\n'
                '    print("GUARD OFF"); sys.exit(3)\n'
                'try:\n'
                f'    {attempt}\n'
                '    print("WENT THROUGH")\n'
                'except BaseException as error:\n'
                '    print(type(error).__name__ + ": " + str(error))\n')
        return self.inside([sys.executable, '-c', code])

    def assertStopped(self, outcome, *words):
        code, said, stops, _ = outcome
        self.assertNotIn('GUARD OFF', said)
        self.assertIn('SandboxError: sandbox: the probe', said)
        for word in words:
            self.assertIn(word, said)
        self.assertTrue(stops, 'the stop is in the log')
        self.assertTrue(all(word in stops[0][1] for word in words), stops)

    def test_opening_hidraw0_fails_with_the_guards_message(self):
        self.assertStopped(self.python("os.open('/dev/hidraw0', os.O_RDONLY)"), '/dev/hidraw0', 'device')

    def test_running_systemd_run_fails_with_the_guards_message(self):
        self.assertStopped(self.python("subprocess.run(['systemd-run', '--version'], capture_output=True)"),
                           'systemd-run')

    def test_connecting_to_the_live_app_fails_with_the_guards_message(self):
        self.assertStopped(self.python("socket.create_connection(('127.0.0.1', 27600), timeout=1)"),
                           '127.0.0.1:27600', 'the live app')

    def test_the_typist_is_not_woken(self):
        self.assertStopped(self.python("socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM).sendto(b'?', '/run/rgb-numpad.sock')"),
                           "number pad's typist")

    def test_the_owners_state_is_not_read(self):
        real = self.run_.real['home'] / '.local' / 'state' / 'rgb' / 'settings.json'
        self.assertStopped(self.python(f'open({str(real)!r}).read()'), str(real))

    def test_a_stop_that_is_caught_is_still_in_the_log(self):
        code, said, stops, _ = self.python("exec('try:\\n    os.open(\"/dev/i2c-3\", os.O_RDWR)\\nexcept BaseException:\\n    pass')")
        self.assertIn('WENT THROUGH', said)                         # the code under test swallowed it
        self.assertEqual([s[0] for s in stops], ['file'])
        self.assertIn('/dev/i2c-3', stops[0][1])

    def test_a_stop_in_a_thread_is_in_the_log_with_the_thread(self):
        attempt = ("t = threading.Thread(target=lambda: os.open('/dev/hidraw3', 0), name='reader'); t.start(); t.join()")
        code, said, stops, _ = self.python(attempt)
        self.assertEqual(len(stops), 1)
        self.assertIn('/dev/hidraw3', stops[0][1])
        self.assertIn('thread reader', stops[0][2])

    def test_its_folders_are_fresh_and_its_own(self):
        code = ('import json, os, pathlib\n'
                'names = ["HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "TMPDIR"]\n'
                'print(json.dumps({n: [os.environ[n], sorted(os.listdir(os.environ[n]))] for n in names}))\n'
                'print(json.dumps(sorted(k for k in os.environ if k in ("DISPLAY", "WAYLAND_DISPLAY", "DBUS_SESSION_BUS_ADDRESS"))))\n')
        _, said, stops, folder = self.inside([sys.executable, '-c', code])
        seen, session = (json.loads(row) for row in said.strip().splitlines()[-2:])
        for name, (path, entries) in seen.items():
            with self.subTest(name=name):
                self.assertTrue(path.startswith(str(folder)), path)
                self.assertEqual([e for e in entries if e != 'rgb-screensaver.lock'], [])
        self.assertEqual(session, [])
        self.assertEqual(stops, [])

    def test_a_shell_script_meets_the_stand_in(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / 'go.sh'
            script.write_text('systemctl --version\necho "exit $?"\n')
            code, said, stops, _ = self.inside(['sh', str(script)])
        self.assertIn('exit 126', said)
        self.assertIn('sandbox: a test tried to start systemctl', said)
        self.assertEqual([s[0] for s in stops], ['program'])

    def test_no_live_port_is_reached_from_python_or_node(self):
        """Every port of LIVE, by its number, through the environment the sandbox gives a test.
        Tried only in a network of its own, where nothing listens even if the guard failed."""
        if self.run_.mode not in ('full', 'net'):
            self.skipTest('this machine gives a test no network of its own')
        python = ('import json, socket, sitecustomize\n'
                  'assert sitecustomize.INSTALLED\n'
                  'said = {}\n'
                  f'for port in {sorted(LIVE)}:\n'
                  '    try:\n'
                  "        socket.create_connection(('127.0.0.1', port), timeout=1).close()\n"
                  "        said[port] = 'WENT THROUGH'\n"
                  '    except BaseException as error:\n'
                  "        said[port] = type(error).__name__ + ': ' + str(error)\n"
                  'print(json.dumps(said))\n')
        node = ("import net from 'node:net';\nconst said = {};\n"
                f'for (const port of {sorted(LIVE)}) {{\n'
                "  try { net.connect(port, '127.0.0.1').destroy(); said[port] = 'WENT THROUGH'; }\n"
                "  catch (error) { said[port] = error.name + ': ' + error.message; }\n"
                '}\nconsole.log(JSON.stringify(said));\n')
        tries = [('python', [sys.executable, '-c', python])]
        if shutil.which('node'):
            tries.append(('node', ['node', '--input-type=module', '-e', node]))
        for language, argv in tries:
            _, out, stops, _ = self.inside(argv)
            said = {int(port): text for port, text in json.loads(out.strip().splitlines()[-1]).items()}
            for port, name in LIVE.items():
                with self.subTest(language=language, port=port):
                    self.assertTrue(said[port].startswith('SandboxError: sandbox:'), said[port])
                    self.assertIn(f'127.0.0.1:{port}', said[port])
                    self.assertIn(name, said[port])
            self.assertEqual(sorted(int(re.search(r':(\d+),', what).group(1)) for kind, what, _ in stops
                                    if kind == 'network'), sorted(LIVE))

    @unittest.skipUnless(shutil.which('node'), 'no node here')
    def test_node_is_guarded_too(self):
        code = ("import {execFileSync} from 'node:child_process'; import net from 'node:net';"
                "for (const go of [() => execFileSync('systemd-run', ['--version']),"
                "                  () => net.connect(27600, '127.0.0.1'),"
                "                  () => process.kill(1, 'SIGTERM')]) {"
                "  try { go(); console.log('WENT THROUGH'); } catch (error) { console.log(error.name + ': ' + error.message); }"
                "}")
        _, said, stops, _ = self.inside(['node', '--input-type=module', '-e', code])
        self.assertNotIn('WENT THROUGH', said)
        self.assertEqual(said.count('SandboxError: sandbox:'), 3, said)
        self.assertEqual([s[0] for s in stops], ['program', 'network', 'signal'])
        self.assertIn('systemd-run', stops[0][1])
        self.assertIn('27600', stops[1][1])

    def test_in_a_pc_of_its_own_there_is_no_device_and_no_desktop(self):
        if self.run_.mode != 'full':
            self.skipTest(f'this machine allows {self.run_.mode} only')
        code = ('import json, os\n'
                'print(json.dumps([sorted(os.listdir("/dev")), os.listdir("/run"), '
                'os.path.exists(os.path.expanduser("~owner"))]))\n')
        _, said, stops, _ = self.inside([sys.executable, '-c', code])
        dev, run, _ = json.loads(said.strip().splitlines()[-1])
        self.assertLessEqual(set(dev), {'null', 'zero', 'full', 'random', 'urandom', 'shm', 'fd', 'stdin', 'stdout',
                                        'stderr', 'dri'})
        self.assertEqual(run, [])
        self.assertEqual(stops, [])


@ON_LINUX
class MadeUpInputs(unittest.TestCase):
    """tests/props.py and tests/props.mjs as every test file meets them in the sandbox, which
    hands PROPS_RUNS on to each (KEEP)."""

    HOLDS_PY = ('import unittest\nfrom props import forall, ints\n\n\nclass T(unittest.TestCase):\n'
                '    @forall(ints(0, 9))\n    def test_a_true_property(self, n):\n        self.assertLess(n, 10)\n')
    HOLDS_JS = ("import test from 'node:test';\nimport assert from 'node:assert/strict';\n"
                "import { forall, ints } from './props.mjs';\n"
                "test('a true property', () => forall([ints(0, 9)], (n) => assert.ok(n < 10), { name: 'holds' }));\n")

    def test_props_runs_below_one_is_refused_never_a_pass(self):
        """At PROPS_RUNS=0 every Python property would pass with nothing tried, a false one
        too, and a negative number would do so in node."""
        files = {'tests/props.py': (ROOT / 'tests' / 'props.py').read_text(),
                 'tests/props.mjs': (ROOT / 'tests' / 'props.mjs').read_text(),
                 'tests/test_holds.py': self.HOLDS_PY, 'tests/test_holds.mjs': self.HOLDS_JS}
        root = Path(tempfile.mkdtemp(prefix='sandbox-props-'))
        self.addCleanup(shutil.rmtree, root, True)
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        paths = ['tests/test_holds.py'] + (['tests/test_holds.mjs'] if shutil.which('node') else [])
        for runs, ok in (('0', False), ('-3', False), ('1', True), ('', True)):
            run = sandbox.Run(root, env=dict(os.environ, PROPS_RUNS=runs))
            self.addCleanup(run.close)
            for path in paths:
                with self.subTest(runs=runs, path=path):
                    job = check.run_job(check.Job(path), root, run, 120, check.Stopping())
                    self.assertEqual(check.failed(job), not ok, (job.crash, job.output[-600:]))
                    said = ' '.join(d['text'] for t in job.tests for d in t['details'])
                    self.assertEqual('PROPS_RUNS is' in said, not ok, said[-600:])

    @unittest.skipUnless(shutil.which('node'), 'no node here')
    def test_both_languages_draw_show_times_of_the_same_years(self):
        """Python's times() reaches the ten years after today, and so must the page's copy
        (stopped at 1e7 s, it would end in late April 2026)."""
        spec = importlib.util.spec_from_file_location('rgb_props', ROOT / 'tests' / 'props.py')
        props = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(props)
        rnd = props.random.Random(1)
        edges = set(props.times().edges)
        python = {'edges': edges, 'most': max(t for t in (props.times()(rnd) for _ in range(20000)) if t not in edges)}
        # node's edges are not to be read from outside: they are the values a draw gives again and
        # again (one in five draws is an edge; any other draw all but never comes twice). The most
        # is of the other draws: the edges alone reach the years whatever the draws do.
        code = (f"import {{ times, random }} from {json.dumps((ROOT / 'tests' / 'props.mjs').as_uri())};\n"
                'const rnd = random(1);\nconst drawn = new Map();\n'
                'for (let k = 0; k < 20000; k++) {\n'
                '  const t = times()(rnd);\n  drawn.set(t, (drawn.get(t) ?? 0) + 1);\n}\n'
                'const edges = [...drawn].filter(([, n]) => n >= 20).map(([t]) => t);\n'
                'const most = Math.max(...[...drawn].filter(([, n]) => n < 20).map(([t]) => t));\n'
                'console.log(JSON.stringify({ most, edges }));\n')
        done = subprocess.run(['node', '--input-type=module', '-e', code], capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr[-600:])
        node = json.loads(done.stdout.strip().splitlines()[-1])
        ten_years = 10 * props.YEAR
        self.assertGreater(python['most'], ten_years)
        self.assertGreater(node['most'], ten_years)
        self.assertLess(node['most'], 11 * props.YEAR)
        self.assertEqual(set(node['edges']), python['edges'])


if __name__ == '__main__':
    unittest.main()

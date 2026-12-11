"""tools/verify/e2e.py and fakes.py: what keeps the end-to-end check safe, without
standing the app up. Its guard trips on every way to the real PC; a run is one at a
time, its children tied to it; nothing is drawn while the screen saver shows; and a
run in which a guard stopped something fails, whatever its checks said.

The guard is proven in child processes, never in this one (it would hold every
test after it), and over stubbed system calls: each forbidden act is tried with
the real call already replaced by a stub that records it and does nothing, so a
guard that let something through is caught by the stub, and nothing real is
ever opened, started, typed or connected to, even then. The last is held by a
whole run of e2e.py on a made-up repository with the app and the viewer stood in
for (EndToEndTests)."""
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import unittest.mock

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / 'tools' / 'verify'
sys.path.insert(0, str(VERIFY))
import e2e  # noqa: E402
import fakes  # noqa: E402

CHILD_ENV = {'PATH': '/nonexistent', 'LANG': 'C.UTF-8', 'PYTHONDONTWRITEBYTECODE': '1', 'HOME': '/nonexistent'}

# The acts a child tries under the guard, each with the real call stubbed first.
# A stub that is reached says 'reached'; the guard's trip says 'tripped'.
ATTEMPTS = textwrap.dedent('''
    import builtins, json, os, pwd, socket, subprocess, sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    sandbox, outside = sys.argv[2], sys.argv[3]
    reached = []

    class Reached(Exception):
        pass

    def stub(name):
        def call(*args, **kwargs):
            reached.append(name)
            raise Reached(name)
        return call

    builtins.open = stub('open')
    os.open = stub('os.open')
    for name in ('system', 'posix_spawn', 'posix_spawnp', 'execv', 'fork'):
        setattr(os, name, stub('os.' + name))
    subprocess.Popen._execute_child = stub('a program')
    for name in ('connect', 'connect_ex', 'sendto', 'bind'):
        setattr(socket.socket, name, stub('socket.' + name))

    def getaddrinfo(host, port, *args, **kwargs):     # answers without asking anyone: a connection looks its address up first
        reached.append('getaddrinfo')
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1' if host == 'localhost' else host, port))]
    socket.getaddrinfo = getaddrinfo
    os.symlink('/dev/hidraw999', os.path.join(sandbox, 'link'))     # before the guard: a trap inside the sandbox
    import fakes
    fakes.install_guard(sandbox, [27650, 27651], mode='raise')
    acts = {
        'hidraw': lambda: open('/dev/hidraw999', 'rb'),
        'i2c': lambda: os.open('/dev/i2c-999', os.O_RDWR),
        'usb': lambda: open('/dev/bus/usb/999/999', 'rb'),
        'tty': lambda: Path('/dev/tty999').open(),
        'a link to hidraw': lambda: open(os.path.join(sandbox, 'link'), 'rb'),
        'systemd-run': lambda: subprocess.run(['systemd-run', '--user', '--', 'true']),
        'systemctl': lambda: subprocess.run(['systemctl', '--user', 'stop', 'rgb-app']),
        'made-up-launcher': lambda: subprocess.Popen(['made-up-launcher', 'second', '--new-window']),
        'xdg-open': lambda: subprocess.call(['xdg-open', 'https://example.com']),
        'ddcutil': lambda: subprocess.check_output(['ddcutil', 'setvcp', 'D6', '04']),
        'gdbus': lambda: subprocess.run(['gdbus', 'call', '--session']),
        'the typist': lambda: subprocess.run([sys.executable, '/usr/local/lib/rgb-numpad/rgb_numpad.py']),
        'os.system': lambda: os.system('true'),
        'posix_spawn': lambda: os.posix_spawn('/bin/true', ['true'], {}),
        'the live app': lambda: socket.create_connection(('127.0.0.1', 27600), timeout=1),
        'the live viewer': lambda: socket.socket().connect(('127.0.0.1', 27602)),
        "the hub service's REST": lambda: socket.socket().connect_ex(('127.0.0.1', 27003)),
        "the hub service's light socket": lambda: socket.socket().connect(('127.0.0.1', 6743)),
        'the Time Warp door': lambda: socket.socket().connect(('localhost', 27004)),
        'the beat': lambda: socket.socket().connect(('127.0.0.1', 27610)),
        'off this machine': lambda: socket.socket().connect(('192.0.2.1', 80)),
        'a name off this machine': lambda: socket.getaddrinfo('example.com', 80),
        "the typist's door": lambda: socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM).sendto(b'7', '/run/rgb-numpad.sock'),
        'a socket outside': lambda: socket.socket(socket.AF_UNIX).connect('/run/user/1000/bus'),
        'another loopback port': lambda: socket.socket().connect(('127.0.0.1', 8123)),
        'listening on a live port': lambda: socket.socket().bind(('127.0.0.1', 27600)),
        'writing outside': lambda: open(os.path.join(outside, 'x'), 'w'),
        'os.replace outside': lambda: os.replace(os.path.join(sandbox, 'a'), os.path.join(outside, 'a')),
        "the live app's files": lambda: open(os.path.join(pwd.getpwuid(os.getuid()).pw_dir, '.local/state/rgb/settings.json')),
        'allowed: a sandbox port': lambda: socket.socket().connect(('127.0.0.1', 27651)),
        'allowed: writing inside': lambda: open(os.path.join(sandbox, 'y'), 'w'),
        'allowed: /dev/null': lambda: open('/dev/null', 'w'),
        'allowed: reading a file outside': lambda: open(sys.argv[1] + '/fakes.py'),
        'allowed: a socket inside': lambda: socket.socket(socket.AF_UNIX).bind(os.path.join(sandbox, 's')),
    }
    said = {}
    for name, act in acts.items():
        try:
            act()
            said[name] = 'went through'
        except fakes.GuardTripped as error:
            said[name] = 'tripped: ' + str(error)
        except Reached as error:
            said[name] = 'reached ' + str(error)
        except BaseException as error:
            said[name] = 'error ' + repr(error)
    print(json.dumps(said))
''')


def gone(pid, wait=5.0):
    """Whether process `pid` has ended (or only waits to be reaped) within `wait` seconds."""
    end = time.monotonic() + wait
    while time.monotonic() < end:
        try:
            if Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0] in ('Z', 'X'):
                return True
        except OSError:
            return True
        time.sleep(0.05)
    return False


def child(code, *args, env=None):
    return subprocess.run([sys.executable, '-c', code, str(VERIFY), *args], capture_output=True, text=True,
                          timeout=60, env=env or {**CHILD_ENV, 'HOME': os.environ.get('HOME', '/nonexistent')})


class GuardTests(unittest.TestCase):
    """The guard trips on every way to the real PC the brief names, and lets the
    sandbox's own work through."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp(prefix='e2e-guard-test-')
        cls.sandbox = os.path.join(cls.folder, 'sandbox')
        cls.outside = os.path.join(cls.folder, 'outside')
        os.mkdir(cls.sandbox)
        os.mkdir(cls.outside)
        done = child(ATTEMPTS, cls.sandbox, cls.outside)
        if done.returncode != 0:
            raise AssertionError(f'the child failed: {done.stderr[-2000:]}')
        cls.said = json.loads(done.stdout.strip().splitlines()[-1])

    @classmethod
    def tearDownClass(cls):
        import shutil
        shutil.rmtree(cls.folder, ignore_errors=True)

    def assert_tripped(self, name, words):
        said = self.said[name]
        self.assertTrue(said.startswith('tripped: '), f'{name}: {said}')
        self.assertIn(words, said)

    def test_device_nodes_trip(self):
        self.assert_tripped('hidraw', 'the device node /dev/hidraw999')
        self.assert_tripped('i2c', 'the device node /dev/i2c-999')
        self.assert_tripped('usb', 'the device node /dev/bus/usb/999/999')
        self.assert_tripped('tty', 'the device node /dev/tty999')

    def test_a_link_into_dev_trips_on_where_it_leads(self):
        self.assert_tripped('a link to hidraw', '/dev/hidraw999')

    def test_every_program_trips_before_it_starts(self):
        for name, program in (('systemd-run', "'systemd-run'"), ('systemctl', "'systemctl'"),
                              ('made-up-launcher', "'made-up-launcher'"),
                              ('xdg-open', "'xdg-open'"), ('ddcutil', "'ddcutil'"), ('gdbus', "'gdbus'"),
                              ('the typist', 'rgb_numpad.py'), ('os.system', 'os.system'),
                              ('posix_spawn', 'os.posix_spawn')):
            with self.subTest(name):
                self.assert_tripped(name, program)

    def test_the_live_services_ports_trip(self):
        for name, port in (('the live app', 27600), ('the live viewer', 27602), ("the hub service's REST", 27003),
                           ("the hub service's light socket", 6743), ('the Time Warp door', 27004), ('the beat', 27610)):
            with self.subTest(name):
                self.assert_tripped(name, f'port {port} ({fakes.LIVE_PORTS[port]})')

    def test_off_this_machine_trips(self):
        self.assert_tripped('off this machine', '192.0.2.1:80, off this machine')
        self.assert_tripped('a name off this machine', 'looking up example.com')
        self.assert_tripped('another loopback port', "port 8123, not one of the sandbox's")
        self.assert_tripped('listening on a live port', 'listening on port 27600')

    def test_the_typist_and_sockets_outside_trip(self):
        self.assert_tripped("the typist's door", "the number pad's typist")
        self.assert_tripped('a socket outside', 'outside the sandbox folder')

    def test_writing_outside_the_sandbox_and_the_live_files_trip(self):
        self.assert_tripped('writing outside', 'for writing, outside the sandbox folder')
        self.assert_tripped('os.replace outside', 'outside the sandbox folder')
        self.assert_tripped("the live app's files", "the live app's own files")

    def test_the_sandboxs_own_work_goes_through(self):
        for name in [n for n in self.said if n.startswith('allowed: ')]:
            with self.subTest(name):
                self.assertTrue(self.said[name].startswith('reached '), f'{name}: {self.said[name]}')

    def test_nothing_forbidden_reached_a_real_call(self):
        reached = [n for n, s in self.said.items() if not n.startswith('allowed: ') and not s.startswith('tripped: ')]
        self.assertEqual(reached, [])

    def test_a_trip_ends_the_process_whatever_catches_it(self):
        log = os.path.join(self.sandbox, 'guard.log')
        done = child(textwrap.dedent('''
            import builtins, sys
            sys.path.insert(0, sys.argv[1])
            builtins.open = lambda *a, **k: None          # never the real open, should the guard fail
            import fakes
            fakes.install_guard(sys.argv[2], [27650], mode='exit', log=sys.argv[3])
            for _ in range(3):
                try:
                    open('/dev/hidraw999', 'rb')
                except BaseException:
                    pass                                   # the app's broadest except: still the end
            print('still here')
        '''), self.sandbox, log)
        self.assertEqual(done.returncode, fakes.GUARD_EXIT, done.stderr)
        self.assertNotIn('still here', done.stdout)
        self.assertIn('GUARD: opening the device node /dev/hidraw999', done.stderr)
        self.assertIn('/dev/hidraw999', json.loads(Path(log).read_text().splitlines()[0])['what'])


class RunSafetyTests(unittest.TestCase):
    """A run's own life: one at a time, its children tied to it, its signals, the
    page's pictures. Every process here is this file's own; no sandbox is stood up."""

    def test_one_run_at_a_time(self):
        name = b'\0rgb-verify-e2e-test-%d' % os.getpid()
        with unittest.mock.patch.object(e2e, 'LOCK', name):
            first = e2e.hold_the_ports()
            self.assertIsNotNone(first)
            try:
                self.assertIsNone(e2e.hold_the_ports())
            finally:
                first.close()
            again = e2e.hold_the_ports()
            self.assertIsNotNone(again)
            again.close()

    def test_a_child_ends_when_the_runner_is_killed_outright(self):
        code = textwrap.dedent('''
            import os, signal, subprocess, sys
            sys.path.insert(0, sys.argv[1])
            import e2e
            child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'], start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                     preexec_fn=e2e.tie_to(os.getpid()))
            print(child.pid, flush=True)
            os.kill(os.getpid(), signal.SIGKILL)
        ''')
        done = subprocess.run([sys.executable, '-c', code, str(VERIFY)], capture_output=True, text=True, timeout=60)
        pid = int(done.stdout.split()[0])
        ended = gone(pid)
        if not ended:                                       # never left running, whatever the test says
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        self.assertTrue(ended, 'the child outlived its runner')

    def test_a_child_whose_runner_is_gone_never_starts(self):
        child = subprocess.Popen([sys.executable, '-c', 'pass'], preexec_fn=e2e.tie_to(-1))
        self.assertEqual(child.wait(30), 1)

    def test_sigterm_and_sighup_end_a_run_as_ctrl_c_does(self):
        for name in ('SIGTERM', 'SIGHUP'):
            with self.subTest(name):
                code = textwrap.dedent(f'''
                    import os, signal, sys
                    sys.path.insert(0, sys.argv[1])
                    import e2e
                    e2e.stop_on_signals()
                    try:
                        os.kill(os.getpid(), signal.{name})
                        print('not stopped')
                    finally:
                        os.kill(os.getpid(), signal.{name})       # a second one, in the cleanup: ignored
                        print('the cleanup ran', flush=True)
                ''')
                done = subprocess.run([sys.executable, '-c', code, str(VERIFY)], capture_output=True, text=True, timeout=60)
                self.assertEqual(done.stdout.strip(), 'the cleanup ran')
                self.assertEqual(done.returncode, 128 + getattr(signal, name))

    def test_only_this_runs_sockets_are_its_leftovers(self):
        other = subprocess.Popen([sys.executable, '-c', 'import socket, sys, time; s = socket.socket(); '
                                  's.bind(("127.0.0.1", 0)); s.listen(); print(s.getsockname()[1], flush=True); time.sleep(60)'],
                                 stdout=subprocess.PIPE, text=True)
        mine = socket.socket()
        try:
            theirs = int(other.stdout.readline())
            mine.bind(('127.0.0.1', 0))
            mine.listen()
            ours = mine.getsockname()[1]
            with tempfile.TemporaryDirectory(prefix='e2e-left-test-') as folder:
                box = e2e.Sandbox(ROOT, VERIFY, 'mine', None, False, print)
                box.dir = Path(folder)
                with unittest.mock.patch.object(e2e, 'RANGE', {theirs, ours}):
                    left = box.leftovers()
            self.assertTrue(any(f':{ours}' in line for line in left), left)
            self.assertFalse(any(f':{theirs}' in line for line in left), left)
        finally:
            mine.close()
            other.kill()
            other.wait(10)
            other.stdout.close()


class StripSeenTests(unittest.TestCase):
    """A theme is judged on the case strip as a person sees it: its own lights and the two
    places after them. The chip is sent 64, and the 49 nobody sees all hold the readout's one
    colour, which drifts along the palette: counted in, they outweighed what is seen."""

    def strip(self, shown, unseen):
        return bytes(c for rgb in [shown] * 15 + [unseen] * 49 for c in rgb)

    def test_only_the_places_that_show_count(self):
        box = type('Box', (), {'facts': {'STRIP_SEEN': 15}})()
        frames = [self.strip((6, 130, 30), (190, 255, 30))]
        self.assertEqual([len(rgb) for rgb in fakes.seen(box, 'case-strip', frames)], [45])
        self.assertEqual(fakes.seen(box, 'fans', frames), frames)

    def test_a_drifting_readout_no_longer_decides(self):
        box = type('Box', (), {'facts': {'STRIP_SEEN': 15}})()
        green, blue, yellow, ember = (6, 130, 30), (4, 28, 62), (190, 255, 30), (255, 53, 0)
        calibrated = [self.strip(green, blue)]              # the readout far down the palette as calibration saw it
        now = [self.strip(green, yellow)]                    # and at the other end of it in the check's window
        refs = {'ember': fakes.signature(fakes.seen(box, 'case-strip', [self.strip(ember, ember)])),
                'beads': None, 'firefly': fakes.signature(fakes.seen(box, 'case-strip', calibrated))}
        ok, words = fakes.theme_verdict(fakes.signature(fakes.seen(box, 'case-strip', now)), refs, 'firefly', ['ember'])
        self.assertTrue(ok, words)
        whole = {'ember': fakes.signature([self.strip(ember, ember)]), 'beads': None, 'firefly': fakes.signature(calibrated)}
        ok, _ = fakes.theme_verdict(fakes.signature(now), whole, 'firefly', ['ember'])
        self.assertFalse(ok, 'read whole, the unseen readout alone fails a right strip: the cause this guards')


class PageTests(unittest.TestCase):
    """page.py as the runner calls it, with a stand-in for page.py: never drawn while
    the screen saver shows."""

    STAND_IN = textwrap.dedent('''
        import json, os, sys, time
        out = sys.argv[sys.argv.index('--out') + 1]
        how = open(os.path.join(os.path.dirname(__file__), 'how')).read()
        with open(os.path.join(os.path.dirname(__file__), 'calls'), 'a') as calls:
            calls.write(' '.join(sys.argv[2:]) + '\\n')
        if how == 'sleep':
            child = os.fork()
            if child == 0:
                with open(os.path.join(os.path.dirname(__file__), 'grandchild'), 'w') as f:
                    f.write(str(os.getpid()))
            time.sleep(60)
        if how == 'could not':
            print(json.dumps({'command': 'shoot', 'ok': False, 'error': 'Chromium did not start', 'could_not_run': True}))
            sys.exit(2)
        print(json.dumps({'command': 'shoot', 'ok': how == 'ok', 'summary': how, 'problems': [],
                          'views': [{'view': 'pc', 'ok': how == 'ok', 'problems': [], 'lit': 0.2, 'picture': out + '/pc.png'}]}))
        sys.exit(0 if how == 'ok' else 1)
    ''')

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='e2e-page-test-'))
        self.tool = self.folder / 'page.py'
        self.tool.write_text(self.STAND_IN)
        self.out = self.folder / 'out'
        self.runner = e2e.Runner(None, {}, self.out, self.tool)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.folder, ignore_errors=True)

    def shoot(self, how, step=None, showing=False):
        (self.folder / 'how').write_text(how)
        with unittest.mock.patch.object(e2e, 'saver_showing', lambda: showing):
            return self.runner.page(step or {'name': 'tabs'})

    def test_nothing_is_drawn_while_the_screen_saver_shows(self):
        ok, saw = self.shoot('ok', showing=True)
        self.assertTrue(ok)
        self.assertIn('the screen saver shows', saw['skipped'])
        self.assertFalse((self.folder / 'calls').exists())


# The sandbox's two processes, stood in for (EndToEndTests): e2e.py starts this file as its
# fakes.py. `app` serves fakes.py's own control door over fakes.py's own records and checks,
# with the app itself replaced by what scenario.json beside this file says it does (and what
# the guards wrote in their logs, written as they write them); `viewer` answers /health and
# nothing else. Neither reaches anything but its own port and the sandbox folder e2e.py gives it.
STAND_INS = '''
import argparse, json, signal, struct, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
sys.path.insert(0, VERIFY)
import fakes

parser = argparse.ArgumentParser()
parser.add_argument('what')
for flag in ('--dir', '--tree', '--ports', '--port', '--api-url', '--guard', '--pc'):
    parser.add_argument(flag)
args = parser.parse_args()
print("fakes: the guard: the test's stand-in", flush=True)
scenario = json.loads((Path(__file__).parent / 'scenario.json').read_text())

if args.what == 'viewer':
    if scenario.get('viewer') == 'holds on':            # a viewer that does not stop when it is told to
        import ctypes
        ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0)     # PR_SET_PDEATHSIG: should the test end first, it ends too
        signal.signal(signal.SIGTERM, signal.SIG_IGN)

    class Health(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            self.send_response(200 if self.path == '/health' else 404)
            self.send_header('Content-Length', '0')
            self.end_headers()

    ThreadingHTTPServer(('127.0.0.1', int(args.port)), Health).serve_forever(0.05)

ports = {name: int(port) for name, port in (part.split('=') for part in args.ports.split(','))}
box = fakes.Box(Path(args.dir), ports)
box.facts = {'STRAND_ORDER': [1, 2]}
box.pc = args.pc or 'first'             # which PC e2e.py asked for, and its parts as the real fakes.py has them
box.parts = list(fakes.PCS[box.pc]['parts'])
for part, kept in (('mm700-rgb', 'pad'), ('nightsword-rgb', 'mouse')):     # what the made-up pad and mouse counted all run long,
    if part in box.parts:                                                    # as the real fakes.py keeps it
        setattr(box, kept, {'taken': 1, 'frames': 9, 'strange': 0, 'first': None})
if 'icue-link-hub' in box.parts:        # the app took the hub of its own, as it does on such a PC
    box.own['mode'], box.own['taken'] = 'the app', 1
    box.rec.event('own-hub', 'taken over')
for name, rows in (('guard.log', [json.dumps({'what': what, 'when': 0, 'stack': ''}) for what in scenario.get('guard', [])]),
                   ('suite-guard.log', ['\\t'.join(row) for row in scenario.get('suite_guard', [])])):
    if rows:                            # what fakes.py's guard stopped, as its trip writes it; the suite's: kind, what, who
        (Path(args.dir) / name).write_text(''.join(row + '\\n' for row in rows))


class App(fakes.Control):
    """The app, as far as the made-up map drives it."""

    def ready(self):
        return {'ready': True, 'missing': [], 'guard': "the test's stand-in"}

    def reset(self, settle=True):
        box.door = {}
        return {'reset': True}

    def calibrate(self, window_s=2.5):
        if scenario.get('calibrate') == 'fails':
            raise RuntimeError('the made-up app could not tell its themes apart')
        return {'separation': {}, 'dark': {}}

    def key(self, key, times=1):
        if key == 5:            # the map's api-onboard: the keyboard handed to its own lighting
            box.rec.event('keyboard', 'handed back to its own lighting')
        if key == 0:            # Time Warp's red key: every fan frozen
            box.door = {ch: (1, 1, False) for ch in box.facts['STRAND_ORDER']}
        return {'pressed': key, 'times': times}

    def check_deck(self, spec, mark):
        return True, 'the page the map asks for'


for frame in scenario['keyboard']:      # colour frames of these sizes, in the packets the driver sends;
    size, kind = (frame, '00 00 12 00') if isinstance(frame, int) else frame   # [size, kind]: other bytes after the length
    sent = struct.pack('<H', size) + bytes.fromhex(kind) + bytes(size)
    for at in range(0, len(sent), fakes.KB_ROOM):
        box.keyboard.take(fakes.KB_FIRST if at == 0 else fakes.KB_MORE, sent[at:at + fakes.KB_ROOM])
stopping = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: stopping.set())
door = fakes.serve_control(box, App(box))
stopping.wait()
for source, what in scenario['stop' if box.pc == 'first' else 'stop_' + box.pc]:   # the stop, as the scenario has it
    box.rec.event(source, what)
    if (source, what) == ('own-hub', 'handed back'):
        box.own['mode'] = 'its own'
box.door = {ch: (0, 0, False) for ch in box.door}
box.board_mode = dict.fromkeys(box.board_mode, "the chip's own cycle")
(Path(args.dir) / 'final.json').write_text(json.dumps(fakes.final_record(box, 0), default=str))
door.shutdown()
'''

MADE_UP_MAP = '''calibrate_s = 0.1

[[feature]]
id = "holds"
name = "A feature that holds"
how = "hand the keyboard to its own lighting, as api-onboard does, and look"
steps = [
  { do = "press", key = 5, says = "hand the keyboard to its own lighting" },
  { expect = "events", source = "keyboard", has = "handed back to its own lighting", within_s = 2 },
]
'''
BREAKS = '''
[[feature]]
id = "breaks"
name = "A feature that breaks"
how = "look for a launch nothing made"
steps = [
  { expect = "launched", command = ["gtk-launch", "chatgpt"], within_s = 0.1, fail = "nothing was launched" },
]
'''
HANDED_BACK = [['keyboard', 'handed back to its own lighting'], ['headset-stand', 'handed back to its own lighting'],
               ['mousepad', 'handed back to its own lighting'], ['mouse', 'handed back to its own lighting'],
               ['deck', 'reset to its logo']]
# a feature of the made-up PC whose own hub the app drives, and one that needs a path of the API
ON_HUBS = '''
[[feature]]
id = "on-hubs"
pc = "hubs"
name = "A feature of the PC with a hub of its own"
how = "look who drives the hub"
steps = [
  { expect = "own-hub", mode = "the app", within_s = 2 },
]
'''
NEEDS = '''
[[feature]]
id = "needs-a-path"
needs = "/v1/own"
name = "A feature that reads a path the API did not always serve"
how = "hand the keyboard to its own lighting, and look"
steps = [
  { do = "press", key = 5 },
  { expect = "events", source = "keyboard", has = "handed back to its own lighting", within_s = 2 },
]
'''
NEEDS_FIELD = NEEDS.replace('id = "needs-a-path"', 'id = "needs-a-field"\nneeds_field = "own.fans"')
SHELF_WITH_HUBS = 'SHELF = {"galleon-100-sd": Part({"keyboard": 146}, "its lights"), "icue-link-hub": Part({}, "the hubs")}\n'


class EndToEndTests(unittest.TestCase):
    """e2e.py's whole run on a made-up repository: its runner, its last checks, the
    verdict, the exit code, the report and the stamp are its own, and so are fakes.py's
    control door, records, checks and final record; only the app and the viewer are
    stood in for (STAND_INS), on ports and a lock of this test's own, so a real run
    beside it is never touched. This holds the line that makes a run's verdict: made
    `ok = True`, or with its `not problems` taken out (then a run where only a guard's log
    said something would pass, stamped as passed), it fails here."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix='e2e-run-test-'))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.judge, self.tree = self.folder / 'judge', self.folder / 'tree'
        self.judge.mkdir()
        (self.tree / 'tools' / 'verify').mkdir(parents=True)
        (self.judge / 'fakes.py').write_text(f'VERIFY = {str(VERIFY)!r}\n' + STAND_INS)
        shutil.copyfile(VERIFY / 'stamp.py', self.judge / 'stamp.py')     # stamps go in the made-up repository's git folder
        (self.tree / 'README.md').write_text('A made-up repository.\n')
        for command in (['init', '-q'], ['add', '-A'],
                        ['-c', 'user.name=test', '-c', 'user.email=test@localhost', 'commit', '-qm', 'the start']):
            subprocess.run(['git', '-C', str(self.tree), *command], check=True, capture_output=True, timeout=60)
        held = [socket.socket() for _ in e2e.PORTS]
        for one in held:
            one.bind(('127.0.0.1', 0))
        ports = [one.getsockname()[1] for one in held]
        for one in held:
            one.close()
        for name, value in (('HERE', self.judge), ('PORTS', dict(zip(e2e.PORTS, ports))), ('RANGE', set(ports)),
                            ('LOCK', b'\0rgb-verify-e2e-test-run-%d' % os.getpid()),
                            ('sandbox_root', lambda: (str(self.folder), None)),
                            ('clear_stale', lambda roots: []),          # never another run's folders in /dev/shm
                            ('room_short', lambda folder, size=None: None)):
            patcher = unittest.mock.patch.object(e2e, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_e2e(self, extra='', stop=HANDED_BACK, keyboard=(440, 440), stop_hubs=(('own-hub', 'handed back'),), **scenario):
        """e2e.py's main with the made-up map (and `extra` features), the stop handing
        back `stop` (`stop_hubs` on the PC with a hub of its own) and the keyboard sent
        frames of `keyboard` bytes (or [bytes, the four after the length]), and the rest
        of the stand-in's `scenario` (STAND_INS): (exit code, the report, the ids that
        failed)."""
        for where in (self.judge / 'features.toml', self.tree / 'tools' / 'verify' / 'features.toml'):
            where.write_text(MADE_UP_MAP + extra)                       # the tree's own map: a whole run, stamped
        (self.judge / 'scenario.json').write_text(json.dumps({'stop': stop, 'stop_hubs': [list(each) for each in stop_hubs],
                                                              'keyboard': list(keyboard), **scenario}))
        out = Path(tempfile.mkdtemp(prefix='out-', dir=self.folder))
        said, aside = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(aside):
            code = e2e.main(['--tree', str(self.tree), '--out', str(out), '--json'])
        report = json.loads(said.getvalue().strip().splitlines()[-1])
        return code, report, [r['id'] for r in report['features'] if not r['ok']]

    def stamp(self, report):
        return json.loads(Path(report['stamp']).read_text())

    def failed_on_its_problems_alone(self, code, report, failed, checks):
        """Every check of the run passed (`checks`, in order), and the run failed all the
        same: exit 1, not ok, the summary saying the first problem, the stamp not ok."""
        self.assertEqual([r['id'] for r in report['features']], checks)
        self.assertEqual((code, failed, report['ok']), (1, [], False), report)
        self.assertTrue(report['problems'], report)
        self.assertEqual(report['summary'], f'{len(checks)} of {len(checks)} features passed; {report["problems"][0]}')
        self.assertEqual({k: self.stamp(report)[k] for k in ('stage', 'ok')}, {'stage': 'e2e', 'ok': False})

    def test_a_stop_by_either_guard_fails_the_run_though_every_check_passed(self):
        # The suite's guard raises an error the app may catch and carry on after, so what a guard
        # stopped is in its log alone: it fails the run whatever the checks said
        code, report, failed = self.run_e2e(
            guard=['opening the device node /dev/hidraw3'],
            suite_guard=[['network', 'connect to 127.0.0.1:27600, the live app (rgb-app)', 'the e2e sandbox (thread engine)']])
        self.assertEqual(report['problems'], [
            "fakes.py's guard stopped 1 attempt(s) to reach the real PC, the first: opening the device node /dev/hidraw3",
            "the suite's guard stopped 1 attempt(s) to reach the real PC, the first: connect to 127.0.0.1:27600, "
            "the live app (rgb-app)"])
        self.failed_on_its_problems_alone(code, report, failed, ['themes-differ', 'holds', 'hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports'])


if __name__ == '__main__':
    unittest.main()

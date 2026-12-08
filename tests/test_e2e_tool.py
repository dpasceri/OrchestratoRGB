"""tools/verify/e2e.py, fakes.py and features.toml: the end-to-end check's own
parts, without standing the app up.

The guard is proven in child processes, never in this one (it would hold every
test after it), and over stubbed system calls: each forbidden act is tried with
the real call already replaced by a stub that records it and does nothing, so a
guard that let something through is caught by the stub, and nothing real is
ever opened, started, typed or connected to, even then. The fakes are checked
against the real drivers' own bytes (the deck's pages and reports, the board
chip's packets, the keyboard's frames), and the map against the press contract
it drives. A whole run of e2e.py, its verdict and its stamp, is checked on a
made-up repository with the app and the viewer stood in for (EndToEndTests)."""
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
import threading
import time
import tomllib
import unittest
import unittest.mock

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT / 'tools' / 'verify'
sys.path.insert(0, str(VERIFY))
import e2e  # noqa: E402
import fakes  # noqa: E402

from ledlab import deck_press, parts  # noqa: E402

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
        'ptyxis': lambda: subprocess.Popen(['ptyxis', '--new-window']),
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
        for name, program in (('systemd-run', "'systemd-run'"), ('systemctl', "'systemctl'"), ('ptyxis', "'ptyxis'"),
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


class SignatureTests(unittest.TestCase):
    """The colour signatures a theme is told by."""

    def test_unlit_leds_count_for_nothing(self):
        self.assertIsNone(fakes.signature([bytes(30)]))
        self.assertEqual(fakes.signature([bytes((255, 0, 0, 0, 0, 0))]), fakes.signature([bytes((255, 0, 0))]))

    def test_a_signature_adds_up_to_one_and_covers_itself(self):
        sig = fakes.signature([bytes((255, 64, 0, 0, 60, 255, 200, 200, 200))])
        self.assertAlmostEqual(sum(sig), 1.0)
        self.assertGreater(fakes.coverage(sig, sig), 0.99)      # shares under 1 % are left out, by design
        self.assertEqual(fakes.distance(sig, sig), 0.0)

    def test_coverage_does_not_care_for_shares(self):
        green, lime = (0, 200, 50), (140, 255, 0)            # firefly's RAM pair, the shape of it
        mostly_green = fakes.signature([bytes(green * 4 + lime)])
        mostly_lime = fakes.signature([bytes(green + lime * 4)])
        self.assertGreater(fakes.distance(mostly_green, mostly_lime), 0.5)
        self.assertAlmostEqual(fakes.coverage(mostly_lime, mostly_green), 1.0)

    def test_colours_of_another_theme_are_not_covered(self):
        ember = fakes.signature([bytes((255, 60, 0, 255, 140, 10))])
        beads = fakes.signature([bytes((0, 220, 255, 140, 30, 230))])
        self.assertLess(fakes.coverage(beads, ember), 0.05)
        self.assertEqual(fakes.distance(beads, ember), 1.0)

    def test_the_verdict_tells_a_switched_light_from_a_stuck_one(self):
        ember = fakes.signature([bytes((255, 60, 0, 255, 140, 10, 120, 10, 0))])
        beads = fakes.signature([bytes((0, 220, 255, 140, 30, 230, 255, 40, 150))])
        refs = {'ember': ember, 'beads': beads}
        switched = fakes.signature([bytes((250, 70, 0, 255, 120, 5))])         # ember's colours, other shares
        self.assertTrue(fakes.theme_verdict(switched, refs, 'ember', ['beads'])[0])
        self.assertFalse(fakes.theme_verdict(beads, refs, 'ember', ['beads'])[0])        # left in beads
        half = fakes.signature([bytes((250, 70, 0, 0, 220, 255))])            # half one, half the other
        self.assertFalse(fakes.theme_verdict(half, refs, 'ember', ['beads'])[0])
        ok, words = fakes.theme_verdict(None, refs, 'ember', ['beads'])
        self.assertFalse(ok)
        self.assertIn('dark', words)

    def test_rgbx_payloads_come_apart_into_rgb(self):
        payload = bytes(6) + bytes((1, 2, 3, 0, 4, 5, 6, 0))
        self.assertEqual(fakes.rgb_of_rgbx(payload, 6, 2), bytes((1, 2, 3, 4, 5, 6)))


class FakeDeviceTests(unittest.TestCase):
    """The fakes read the real drivers' own bytes as the devices would."""

    def box(self):
        class Box:
            rec = fakes.Records()
            strip = [(0, 0, 0)] * 64
            board = {6: (0, 0, 0), 2: (0, 0, 0), 3: (0, 0, 0)}
            board_mode = {6: None, 2: None, 3: None}
        return Box()

    def chip(self, box):
        from ledlab import it8297

        class Chip(it8297.IT8297):
            def __init__(self):
                self.fd, self.bo = None, (0, 1, 2)

            def _feature(self, payload):
                fakes.chip_packet(box, bytes(payload) + bytes(it8297.BUF - len(payload)))
        return Chip()

    def test_the_made_up_hub_answers_the_hub_files_own_words_and_keeps_what_it_is_told(self):
        """fakes.OwnHub behind the hub file's own Hub (ledlab/linkhub.py): the packets are the
        hub file's, the answers are written out in fakes.py from what the real hubs said."""
        from ledlab import linkhub
        box = fakes.Box(Path(tempfile.gettempdir()), {})
        events = lambda: [what for _, _, source, what in box.rec.events if source == 'own-hub']
        with unittest.mock.patch.object(fakes, 'OWN_PACKET_S', 0.0):
            asked = linkhub.Hub(fakes.OwnHub(box), listen=0, sleep=lambda seconds: None)
            self.assertEqual(asked.plugged(), [])                           # a hub that drives itself does not say what it has
            asked.door.close()
            self.assertEqual((box.own['mode'], box.own['opened']), ('its own', 1))
            with linkhub.Hub(fakes.OwnHub(box), pump=70, listen=0.05, sleep=lambda seconds: None) as hub:
                found = hub.start()
                self.assertEqual(box.own['mode'], 'the app')
                self.assertEqual({device.channel: device.lights for device in found},
                                 {channel: lights for channel, (_, _, lights) in fakes.OWN_PLUGGED.items()})
                self.assertEqual([device.channel for device in found if device.pump], [fakes.OWN_PUMP])
                self.assertEqual(box.own['speeds'], {fakes.OWN_PUMP: 70})    # the pump first, before any fan
                fans = [device.channel for device in found if not device.pump]
                hub.set_speeds(dict.fromkeys(fans, 20))
                self.assertEqual(box.own['speeds'], {**dict.fromkeys(fans, 20), fakes.OWN_PUMP: 70})
                self.assertEqual(box.own['taken'], 1)
                hub.set_speeds(dict.fromkeys(fans, 64))
                hub.set_speeds(dict.fromkeys(fans, 20))
                self.assertEqual(box.own['ever'], [20, 64])                 # every percent a fan was sent, each once; the pump's 70 is no fan's
                self.assertEqual(hub.table(linkhub.TEMPERATURES)[fakes.OWN_PUMP], fakes.OWN_COOLANT)
                self.assertTrue(hub.set_warp(dict.fromkeys(fans, None)))     # Time Warp off, as the keeper sends it at a take-over
                self.assertIn({'time warp': [[channel, linkhub.WARP_OFF] for channel in fans]}, events())     # each fan, and its mode
                self.assertEqual({channel for channel, rpm in hub.table(linkhub.SPEEDS).items() if rpm is not None}, set(fakes.OWN_PLUGGED))
                lights = sum(lights for _, _, lights in fakes.OWN_PLUGGED.values())
                self.assertGreater(3 * lights, 502)                         # a frame of two packets, put together whole
                frame = bytes(at % 251 for at in range(3 * lights))
                hub.show(frame)
                hub.paint((128, 112, 96))
                self.assertEqual([rgb for _, _, rgb in box.rec.frames['own-hub']], [frame, fakes.OWN_STILL * lights])
            self.assertEqual((box.own['mode'], box.own['closed']), ('its own', 2))
        said = events()
        self.assertEqual([what for what in said if isinstance(what, str)],
                         ['opened', 'closed', 'opened', 'taken over', 'handed back', 'closed'])
        self.assertIn({'speeds': {str(fakes.OWN_PUMP): 70}}, said)
        # the coolant it reads puts the keeper's curve above the least a fan is ever set, so a keeper that asked too
        # little would not pass for one that asked right
        from ledlab import keeper
        self.assertGreater(keeper.at(keeper.COOLER_CURVE, fakes.OWN_COOLANT), linkhub.FAN_FLOOR)
        self.assertEqual(keeper.at(keeper.COOLER_CURVE, fakes.OWN_COOLANT), 35)

    def test_the_made_up_hub_of_fans_alone_has_no_pump_and_no_coolant_to_read(self):
        from ledlab import keeper, linkhub
        box = fakes.Box(Path(tempfile.gettempdir()), {})
        box.plugged = fakes.OWN_FANS_ALONE
        self.assertEqual(fakes.OWN_HUBS['hubs-fans'], fakes.OWN_FANS_ALONE)
        self.assertEqual(set(fakes.OWN_HUBS), set(fakes.PCS) - {'first'})
        self.assertNotIn(fakes.OWN_PUMP, fakes.OWN_FANS_ALONE)
        with unittest.mock.patch.object(fakes, 'OWN_PACKET_S', 0.0), \
                linkhub.Hub(fakes.OwnHub(box), pump=70, listen=0, sleep=lambda seconds: None) as hub:
            found = hub.start()
            self.assertEqual(sorted(device.channel for device in found), sorted(fakes.OWN_FANS_ALONE))
            self.assertEqual([device for device in found if device.pump], [])
            self.assertEqual(box.own['speeds'], {})                         # no pump to set at the take-over
            kept = keeper.Kept(fakes.OWN_SERIAL, hub, found)
            self.assertEqual((kept.fans, kept.pumps), (sorted(fakes.OWN_FANS_ALONE), []))
            hub.set_speeds(dict.fromkeys(kept.fans, 50))
            self.assertEqual((box.own['speeds'], box.own['ever']), (dict.fromkeys(kept.fans, 50), [50]))
            self.assertEqual({channel for channel, rpm in hub.table(linkhub.SPEEDS).items() if rpm is not None}, set(fakes.OWN_FANS_ALONE))
            lights = sum(lights for _, _, lights in fakes.OWN_FANS_ALONE.values())
            hub.paint((128, 112, 96))
            self.assertEqual([rgb for _, _, rgb in box.rec.frames['own-hub']], [fakes.OWN_STILL * lights])

    def test_the_strip_reads_back_from_the_chips_own_packets(self):
        from ledlab import it8297
        box = self.box()
        colours = [(i, 2 * i, 255 - i) for i in range(64)]
        self.chip(box).strip_data(it8297.HDR_STRIP_DATA, colours)    # its own pacing: four packets, 0.1 s
        self.assertEqual(box.strip, colours)
        self.assertEqual(box.rec.counts['case-strip'], 4)          # 19 LEDs a packet

    def test_the_boards_sections_read_back_from_their_effects(self):
        from ledlab import it8297
        box = self.box()
        chip = self.chip(box)
        chip.effect(it8297.SLOT_COVER, it8297.EFFECT_STATIC, color=(10, 20, 30))
        chip.effect(it8297.SLOT_LEFT, it8297.EFFECT_PULSE, color=(40, 50, 60))
        chip.colorcycle(it8297.SLOT_RIGHT)
        self.assertEqual(box.board, {6: (10, 20, 30), 2: (40, 50, 60), 3: (0, 0, 0)})
        self.assertEqual(box.board_mode, {6: 'steady', 2: 'pulse', 3: "the chip's own cycle"})

    def test_the_deck_fake_takes_the_decks_own_writes_and_speaks_its_reports(self):
        # patch_app swaps classes inside ledlab for the fakes, so it runs in a child
        folder = tempfile.mkdtemp(prefix='e2e-deck-test-')
        try:
            done = subprocess.run([sys.executable, '-c', textwrap.dedent('''
                import io, json, os, sys
                from pathlib import Path
                sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
                os.environ['XDG_RUNTIME_DIR'] = sys.argv[3]
                import fakes
                fakes.install_guard(sys.argv[3], [], mode='exit')     # should the fake ever miss, nothing real is opened
                box = fakes.Box(Path(sys.argv[3]), {})
                fakes.patch_app(box, Path(sys.argv[2]))
                from ledlab import deck
                from PIL import Image
                d = deck.Deck()
                jpeg = deck.Deck.jpeg(Image.new('RGB', (160, 160), (200, 10, 10)))
                d.key_jpeg(4, jpeg)
                d.lcd_image(Image.new('RGB', (720, 384), (0, 0, 90)))
                d.key_color(1, 8, 16, 32)
                d.ring_colors(1, [(1, 1, 1), (2, 2, 2), (3, 3, 3), (4, 4, 4)])
                control = fakes.Control(box)
                control.key(5)
                control.dial(1, turn=-2)
                control.dial(1, press=True, double=True)
                events = list(d.events(0))
                lcd = Image.open(io.BytesIO(box.rec.lcd[-1][2]))
                from ledlab import monitor, shortcuts
                from ledlab.screensaver import control as saver
                launch = shortcuts.Shortcuts.__init__.__defaults__[0]
                desktop = monitor.MonitorSwitch.__init__.__defaults__[0]
                saver_call = saver.Switch.__init__.__defaults__[0]
                codes = [launch(fakes.LAUNCH + ['gtk-launch', 'chatgpt']).returncode,
                         launch(fakes.LAUNCH + ['gtk-launch', 'chatgpt', '--x']).returncode,
                         launch(['gtk-launch', 'chatgpt']).returncode,
                         desktop(fakes.BUS + ['org.freedesktop.DBus.Properties.Set'] + fakes.POWER_SAVE + ['<int32 3>']).returncode,
                         desktop(fakes.BUS + ['org.freedesktop.DBus.Properties.Set'] + fakes.POWER_SAVE + ['<int32 1>']).returncode,
                         saver_call(['systemctl', '--user', 'stop', 'rgb-screensaver']).returncode,
                         saver_call(fakes.SAVER_STOP).returncode]
                told = [[source, what] for _, _, source, what in box.rec.events if source in ('launcher', 'monitor', 'screensaver')]
                print(json.dumps({'picture': box.rec.pictures[4][-1][2] == jpeg, 'firmware': d.firmware(),
                                  'lcd': lcd.size, 'keys': box.deck_keys[1], 'rings': box.rings[4:],
                                  'events': events, 'codes': codes, 'told': told, 'mode': box.monitor_mode}))
            '''), str(VERIFY), str(ROOT), folder], capture_output=True, text=True, timeout=60,
                env={**CHILD_ENV, 'HOME': folder})
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            said = json.loads(done.stdout.strip().splitlines()[-1])
        finally:
            import shutil
            shutil.rmtree(folder, ignore_errors=True)
        self.assertTrue(said['picture'])                     # a key's pages put back together, byte for byte
        self.assertEqual(said['firmware'], fakes.FIRMWARE.decode())
        self.assertEqual(said['lcd'], [720, 384])
        self.assertEqual(said['keys'], [8, 16, 32])
        self.assertEqual(said['rings'], [[1, 1, 1], [2, 2, 2], [3, 3, 3], [4, 4, 4]])   # in the ring's own order
        self.assertEqual(said['events'], [['key', 5, True], ['key', 5, False], ['rotate', 1, -1], ['rotate', 1, -1],
                                          ['enc', 1, True], ['enc', 1, False], ['enc', 1, True], ['enc', 1, False]])
        # the desktop's fakes: the whole command or a refusal, and a refusal is recorded
        self.assertEqual(said['codes'], [0, 1, 1, 0, 1, 1, 0])
        self.assertEqual(said['told'][0], ['launcher', fakes.LAUNCH + ['gtk-launch', 'chatgpt']])
        self.assertEqual([what[0] for source, what in said['told'][1:3]], ['refused', 'refused'])
        self.assertEqual(said['told'][3], ['monitor', ['set', 3]])
        self.assertEqual(said['told'][4][1][0], 'refused')
        self.assertEqual(said['mode'], 3)                   # a refused call changes nothing
        self.assertEqual(said['told'][5][1][:2], ['refused', 'systemctl'])
        self.assertEqual(said['told'][6], ['screensaver', fakes.SAVER_STOP])

    def test_the_keyboard_fake_takes_each_frame_off_the_drivers_own_packets(self):
        # A fake that records the colours it is handed lets a planted 438-byte frame pass every
        # feature. Here the real driver's write_raw sends through the fake (patch_app swaps classes
        # inside ledlab, so it runs in a child), once whole, once cut to the 146 slots, and once with
        # 13 00 where a colour frame has 12 00 (a fake that takes such a frame's colours as the
        # keyboard's light lets a run pass).
        folder = tempfile.mkdtemp(prefix='e2e-keyboard-test-')
        try:
            done = subprocess.run([sys.executable, '-c', textwrap.dedent('''
                import json, os, sys
                from pathlib import Path
                sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
                os.environ['XDG_RUNTIME_DIR'] = sys.argv[3]
                import fakes
                fakes.install_guard(sys.argv[3], [], mode='exit')     # should the fake ever miss, nothing real is opened
                box = fakes.Box(Path(sys.argv[3]), {})
                fakes.patch_app(box, Path(sys.argv[2]))
                from ledlab import galleon
                kb = galleon.Galleon()
                colours = bytes((7 * n) % 256 for n in range(3 * galleon.LED_COUNT))
                kb.write_raw(colours)                       # the driver's own frame
                kb.keepalive()                              # a command, not a colour frame
                galleon.MAX_DATA = 438                      # the driver cut to the 146 slots, a planted break
                kb.write_raw(colours)
                galleon.MAX_DATA = 440
                kept = galleon.DATA_SET_COLOR
                galleon.DATA_SET_COLOR = bytes((0x13, 0x00))    # what says the frame is colours, changed as the check planted it
                kb.write_raw(colours)
                galleon.DATA_SET_COLOR = kept
                begun = bytes((0xB8, 0x01, 0, 0, 0x12, 0))  # a frame of 440 bytes begun ...
                kb.transfer(galleon.CMD_WRITE_COLOR, begun)
                kb.write_raw(colours)                       # ... and another begun before it ended
                kb.transfer(galleon.CMD_WRITE_COLOR, begun)
                kb.close(restore=True)                      # and one the close cuts short
                final = json.loads(json.dumps(fakes.final_record(box, 0), default=str))
                print(json.dumps({'colours': [rgb == colours for _, _, rgb in box.rec.frames['keyboard']],
                                  'sizes': final['keyboard_frames'],
                                  'told': [what for _, source, what in final['events'] if source == 'keyboard']}))
            '''), str(VERIFY), str(ROOT), folder], capture_output=True, text=True, timeout=60,
                env={**CHILD_ENV, 'HOME': folder})
            self.assertEqual(done.returncode, 0, done.stderr[-2000:])
            said = json.loads(done.stdout.strip().splitlines()[-1])
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        self.assertEqual(said['colours'], [True, True, True])     # each colour frame's 146 slots, as the driver was handed them
        wrong_kind = 'with 00 00 13 00 after its length, where a colour frame has 00 00 12 00'
        self.assertEqual(said['sizes'], {'440': 2, '438': 1, wrong_kind: 1, 'cut short': 2})
        self.assertEqual(said['told'], ['opened', 'handed back to its own lighting', 'closed'])
        self.assertEqual(e2e.whole_frames({'keyboard_frames': said['sizes']}),
                         [f'4 of 6 were not (1 of 438 bytes, 2 cut short, 1 {wrong_kind})'])


class MapTests(unittest.TestCase):
    """The feature map is whole, and drives only what the press contract allows."""

    @classmethod
    def setUpClass(cls):
        cls.data, cls.features = e2e.load_map(VERIFY / 'features.toml')

    def steps(self):
        for feature in self.features:
            for step in feature['steps']:
                for one in e2e.expand(step, self.data['lists']) if 'expect' in step else [step]:
                    yield feature['id'], one

    def test_it_covers_what_the_brief_asks_for(self):
        ids = {f['id'] for f in self.features}
        for wanted in ('theme-ember', 'theme-beads', 'theme-firefly', 'brightness-knob', 'fans-knob-three-ways',
                       'timewarp-colour', 'timewarp-off', 'timewarp-theme', 'timewarp-back', 'numberpad-types',
                       'numberpad-drawn-cannot-type', 'screensaver-key', 'monitor-key', 'app-keys',
                       'app-keys-drawn-deck', 'api-scene', 'api-brightness', 'api-one-light', 'api-batch',
                       'page-tabs', 'the-beat-is-silent', 'theme-firefly-from-beads', 'brightness-knob-drawn-deck',
                       'monitor-rest'):
            self.assertIn(wanted, ids)
        self.assertIn('deck-free-keys', self.data['lists']['every-light'])

    def test_every_step_is_one_the_runner_knows(self):
        actions = {'press', 'presses', 'turn', 'push', 'double', 'tap', 'tap-dial', 'tap-raw', 'api', 'second',
                   'pause', 'mark'}
        checks = e2e.SANDBOX_KINDS | {'api', 'viewer', 'stream', 'page'}
        for feature, step in self.steps():
            with self.subTest(feature=feature, step=step):
                if 'do' in step:
                    self.assertIn(step['do'], actions)
                else:
                    self.assertIn(step['expect'], checks)
                    self.assertTrue(hasattr(fakes.Control, 'check_' + step['expect'].replace('-', '_'))
                                    or step['expect'] not in e2e.SANDBOX_KINDS)

    def test_keys_and_lights_are_real_ones(self):
        from ledlab.state import LIGHTS
        for feature, step in self.steps():
            for key in [step.get('key')] + list(step.get('keys', ())):
                if key is not None:
                    self.assertIn(key, range(12), feature)
            if 'light' in step:         # the API's own ids, every fan together, the deck's keys 1 and 2, a hub the app drives itself
                self.assertIn(step['light'], set(LIGHTS) | {'fans', 'deck-free-keys', 'own-hub'}, feature)

    def test_a_feature_of_another_pc_names_one_the_fakes_can_make_up_with_the_parts_it_needs(self):
        self.assertEqual(list(e2e.PCS), list(fakes.PCS))
        self.assertEqual((next(iter(e2e.PCS)), e2e.PCS['first']), ('first', ()))    # `first` first, on any tree
        for pc, needs in e2e.PCS.items():
            self.assertLessEqual(set(needs), set(fakes.PCS[pc]['parts']), pc)
        self.assertNotIn('hubs', fakes.PCS['first']['parts'])               # one hub is never driven two ways
        named = {feature.get('pc', 'first') for feature in self.features}
        self.assertEqual(named, set(e2e.PCS))                                # and each of them has a feature
        for feature in self.features:
            if feature.get('pc', 'first') != 'first':                       # another PC's lights are that PC's
                lights = {step['light'] for step in feature['steps'] if 'light' in step}
                self.assertLessEqual(lights, {'own-hub', 'keyboard'}, feature['id'])

    def test_a_feature_that_names_a_pc_nobody_can_make_up_is_refused(self):
        with tempfile.TemporaryDirectory(prefix='e2e-map-test-') as folder:
            wrong = Path(folder) / 'features.toml'
            wrong.write_text('[[feature]]\nid = "a"\nname = "A"\nhow = "so"\npc = "third"\nsteps = []\n')
            with self.assertRaisesRegex(ValueError, 'a: no such made-up PC: third'):
                e2e.load_map(wrong)
            wrong.write_text('[[feature]]\nid = "a"\nname = "A"\nhow = "so"\nneeds_field = "own.fans"\nsteps = []\n')
            with self.assertRaisesRegex(ValueError, 'a: needs_field says a field of the answer of `needs`'):
                e2e.load_map(wrong)

    def test_a_feature_of_the_new_rule_for_the_fans_says_the_field_it_needs(self):
        """The two features of the fans' rule read GET /v1/own's `fans`: a tree from before the
        rule serves the path and has not the field, and must skip them, not fail them."""
        for feature in self.features:
            if feature['id'].startswith('own-hub-fans-'):
                self.assertEqual((feature.get('needs'), feature.get('needs_field')), ('/v1/own', 'own.fans'), feature['id'])
        self.assertEqual({feature.get('pc') for feature in self.features if feature['id'].startswith('own-hub-fans-')}, {'hubs', 'hubs-fans'})

    def test_a_tap_that_must_go_through_names_a_key_of_the_contract(self):
        for feature, step in self.steps():
            if step.get('do') == 'tap':
                allowed = step['name'] in deck_press.KEYS
                self.assertEqual(allowed, step.get('status', 200) == 200, f"{feature}: {step['name']}")

    def test_a_theme_check_comes_from_a_theme_that_shares_no_colour(self):
        apart = set(self.data['lists']['beads-firefly-apart'])
        for feature, step in self.steps():
            if step.get('expect') == 'theme':
                self.assertIn('from', step, feature)
                if 'ember' not in (step['theme'], step['from']):    # beads and firefly: only where they share nothing
                    self.assertEqual({step['theme'], step['from']}, {'beads', 'firefly'}, feature)
                    self.assertIn(step['light'], apart, feature)

    def test_firefly_is_checked_from_beads_where_they_share_nothing(self):
        checked = {step['light'] for feature, step in self.steps()
                   if step.get('expect') == 'theme' and (step['theme'], step['from']) == ('firefly', 'beads')}
        self.assertEqual(checked, set(self.data['lists']['beads-firefly-apart']))
        self.assertIn('board', checked)                     # it takes firefly's palette (the strip does too, but blurs)

    def test_the_stills_judged_whole_wait_out_their_time(self):
        for feature, step in self.steps():
            if step.get('expect') in fakes.WHOLE:
                self.assertLessEqual(float(step.get('within_s', 3)), 10, feature)      # judged at the end: keep it short

    def test_every_check_has_plain_words(self):
        for feature, step in self.steps():
            if 'expect' in step:
                words = e2e.described(step)
                self.assertNotIn('{', words, f'{feature}: {words}')

    def test_the_map_is_toml_with_one_line_steps(self):
        with open(VERIFY / 'features.toml', 'rb') as stream:
            self.assertEqual(tomllib.load(stream)['feature'][0]['id'], self.features[0]['id'])


class RunnerTests(unittest.TestCase):
    """The runner's plain parts: words, the hand-back, the trace a failure leaves."""

    def test_lights_and_fans_are_said_in_plain_words(self):
        self.assertEqual(e2e.light_words('fan-16'), 'the front middle fan')
        self.assertEqual(e2e.light_words('ram-0'), 'the near RAM stick')

    def test_a_clean_stop_hands_everything_back(self):
        final = {'code': 0, 'events': [[5, 'keyboard', 'handed back to its own lighting'],
                                       [6, 'headset-stand', 'handed back to its own lighting'], [7, 'deck', 'reset to its logo'],
                                       [8, 'mousepad', 'handed back to its own lighting'], [9, 'mouse', 'handed back to its own lighting']],
                 'integrated': {'fans': False}, 'door': {'1': [0, 0, False]},
                 'board_mode': {'6': "the chip's own cycle", '2': "the chip's own cycle", '3': "the chip's own cycle"}}
        self.assertEqual(e2e.handed_back(final, None, 4), [])

    def test_a_pc_with_a_hub_of_its_own_hands_back_what_it_has_and_its_hub_must_drive_itself_again(self):
        clean = {'code': 0, 'events': [[5, 'own-hub', 'handed back'], [6, 'own-hub', 'closed']], 'integrated': {}, 'door': {},
                 'board_mode': {'6': None, '2': None, '3': None}, 'own': {'mode': 'its own'}}
        self.assertEqual(e2e.handed_back(clean, None, 4, ['hubs']), [])     # no keyboard, deck, stand or board is asked of it
        self.assertEqual(e2e.handed_back(clean, None, 5, ['hubs']), ['own-hub not handed back'])    # before the stop began: not the stop's
        left = dict(clean, events=[[6, 'own-hub', 'closed']], own={'mode': 'the app'})
        self.assertEqual(e2e.handed_back(left, None, 4, ['hubs']),
                         ['own-hub not handed back', "the PC's own hub was left taken: it does not drive itself again"])
        self.assertEqual(e2e.handed_back(dict(clean, own={'mode': 'the app'}), None, 4, ['hubs']),
                         ["the PC's own hub was left taken: it does not drive itself again"])
        self.assertEqual(e2e.handed_back(dict(clean, own=None), None, 4, ['hubs'])[-1],
                         "the PC's own hub was left taken: it does not drive itself again")
        with_keyboard = e2e.handed_back(clean, None, 4, ['keyboard', 'hubs'])
        self.assertEqual(with_keyboard, ['keyboard not handed back to its own lighting'])
        self.assertEqual(e2e.handed_back(dict(clean, code=1), None, 4, ['hubs']), ["the app's main ended with 1"])
        # `first`, as ever: its parts are not named, and no hub of its own is asked of it
        first = {'code': 0, 'events': [[5, 'keyboard', 'handed back to its own lighting'], [6, 'headset-stand', 'handed back to its own lighting'],
                                       [7, 'deck', 'reset to its logo'], [8, 'mousepad', 'handed back to its own lighting'],
                                       [9, 'mouse', 'handed back to its own lighting']], 'integrated': {}, 'door': {'1': [0, 0, False]},
                 'board_mode': {'6': "the chip's own cycle"}, 'own': {'mode': 'its own'}}
        self.assertEqual(e2e.handed_back(first, None, 4), [])
        self.assertEqual(e2e.handed_back(dict(first, board_mode={'6': 'steady'}), None, 4), ["the board's lights left as ['steady']"])
        self.assertEqual(e2e.handed_back(dict(first, board_mode={'6': 'steady'}), None, 4, ['keyboard', 'deck', 'headset-stand']), [])

    def test_the_parts_on_a_trees_shelf_are_read_from_its_text_and_never_loaded(self):
        with tempfile.TemporaryDirectory(prefix='e2e-shelf-test-') as folder:
            tree = Path(folder)
            self.assertEqual(e2e.shelf(tree), ())                           # a tree from before the shelf
            (tree / 'ledlab').mkdir()
            (tree / 'ledlab' / 'parts.py').write_text(
                'raise SystemExit("loaded")\nSHELF = {\n    "keyboard": Part({"keyboard": 146}, "its lights"),\n'
                '    "hubs": Part({}, "the hubs"),\n}\nNAMES = tuple(SHELF)\n')
            self.assertEqual(e2e.shelf(tree), ('keyboard', 'hubs'))
            (tree / 'ledlab' / 'parts.py').write_text('NAMES = ("keyboard",)\n')
            self.assertEqual(e2e.shelf(tree), ())
            (tree / 'ledlab' / 'parts.py').write_text('SHELF = {"keyboard": \n')
            self.assertEqual(e2e.shelf(tree), ())
        # the repository's own, as it stands: were the shelf written another way, every other PC's features would
        # be skipped, in words, and a run would pass without them
        self.assertEqual(e2e.shelf(ROOT), parts.NAMES)

    def test_a_feature_that_was_not_run_counts_for_nothing_either_way(self):
        said = e2e.not_run({'id': 'a', 'name': 'A', 'how': 'so', 'steps': [{'do': 'pause', 's': 1}]}, 'no such part')
        self.assertEqual((said['id'], said['ok'], said['skipped'], said['steps'], said['sentence']), ('a', True, 'no such part', [], None))

    def test_the_new_checks_are_said_in_plain_words(self):
        self.assertEqual(e2e.light_words('own-hub'), "the lights on the PC's own hub")
        self.assertEqual(e2e.described({'expect': 'level', 'light': 'own-hub', 'most': 30, 'least': 10}),
                         "the lights on the PC's own hub are no brighter than 30 % of full and at least 10 % of full at their brightest")
        self.assertEqual(e2e.described({'expect': 'own-hub', 'mode': 'the app', 'taken': 1, 'fans': 20, 'pump': 70}),
                         "the PC's own hub is driven by the app, taken over once, every fan of it at 20 %, its pump at 70 %")
        self.assertEqual(e2e.described({'expect': 'own-hub', 'mode': 'its own'}), "the PC's own hub drives itself")
        self.assertEqual(e2e.described({'expect': 'own-hub', 'fans': 50, 'never': 70}),
                         "the PC's own hub every fan of it at 50 %, no fan of it ever sent 70 %")
        self.assertEqual(e2e.described({'expect': 'stream', 'event': 'own', 'has': '"theme":"beads"'}),
                         'the app\'s stream carries an own event that has "theme":"beads"')
        self.assertEqual(e2e.described({'expect': 'stream', 'event': 'beat', 'data': 'null'}),
                         "the app's stream carries a beat event saying null")
        self.assertEqual(e2e.described({'expect': 'api', 'path': '/v1/lighting', 'equals': {}}), 'GET /v1/lighting is empty')
        self.assertEqual(e2e.described({'expect': 'api', 'path': '/v1/machines', 'field': 'machines', 'equals': []}),
                         'GET /v1/machines: machines is []')

    def test_a_field_that_is_not_there_is_nothing_and_never_a_fault_of_the_check(self):
        answer = {'own': {'live': True, 'map': {'devices': [], 'case': '7000d'}}}
        with unittest.mock.patch.object(e2e, 'request', lambda *args, **more: (200, answer)):
            for field, equals, holds in (('own.map.devices.0.name', '7A00-1', False), ('own.map.case.0', '7', False),
                                         ('own.standing.settings.theme', 'beads', False), ('own.map.case', '7000d', True),
                                         ('own.map.devices', [], True)):
                ok, saw = e2e.Runner.api_holds({'path': '/v1/own', 'field': field, 'equals': equals})
                self.assertEqual(ok, holds, field)
            # a tree from before the field: the answer is whole, `own` is there, and it has no such name
            self.assertEqual((e2e.answers('/v1/own', 'own.live'), e2e.answers('/v1/own', 'own.fans'), e2e.answers('/v1/own', 'own.map.case')),
                             (True, False, True))
            self.assertEqual((e2e.answers('/v1/own', 'own.map.devices.0'), e2e.answers('/v1/own', 'own')), (False, True))
        # a tree that has the field is never skipped for it: not when nothing stands at it, not when the thing it is
        # in is not there, not when the path answers an error (a 500 read as "no such field" would skip the one
        # feature that meets the fault, and the run would be stamped as passed)
        for status, answer, said in ((200, {'own': {'live': False, 'fans': None}}, True), (200, {'own': None}, None),
                                     (500, {'error': 'Internal error; see the app journal'}, None),
                                     (404, {'error': 'Unknown endpoint'}, None), (200, 'no object at all', None)):
            with unittest.mock.patch.object(e2e, 'request', lambda *args, **more: (status, answer)):
                self.assertIs(e2e.answers('/v1/own', 'own.fans'), said, (status, answer))
        with unittest.mock.patch.object(e2e, 'request', unittest.mock.Mock(side_effect=OSError('refused'))):
            self.assertIsNone(e2e.answers('/v1/own', 'own.fans'))           # could not be asked: no word either way
        self.assertEqual(e2e.dig({'a': [{'b': 0}]}, 'a.0.b'), 0)             # a nought is something
        self.assertEqual(e2e.dig({'a': 1}, None), {'a': 1})

    def test_what_was_not_handed_back_is_said(self):
        final = {'code': 1, 'events': [], 'integrated': {'fans': True}, 'door': {'1': [1, 1, False]},
                 'board_mode': {'6': 'steady'}}
        said = e2e.handed_back(final, None, 0)
        self.assertTrue(any('keyboard' in s for s in said))
        self.assertIn('the hub of the fans was left taken: the app still drives it', said)
        self.assertTrue(any('Time Warp' in s for s in said))
        self.assertEqual(e2e.handed_back(None), ['the sandbox app wrote no final record (it did not stop cleanly)'])

    def stopped(self, feature_hands_back, stop_hands_back):
        """final.json as fakes.py writes it, and Sandbox.stop's mark, for a run where a
        feature hands the keyboard back (as api-onboard does, five features before the
        end) or not, and the stop hands back the devices named."""
        box = fakes.Box(Path(tempfile.gettempdir()), {})
        if feature_hands_back:
            box.rec.event('keyboard', 'handed back to its own lighting')
            box.rec.event('keyboard', 'closed')
            box.rec.event('keyboard', 'opened')                 # and taken back
        box.rec.event('hub', ['speeds', {'1': 60}])             # the features after it
        since = fakes.Control(box).mark()['seq']                # the moment the stop begins
        for source, what in (('keyboard', 'handed back to its own lighting'), ('headset-stand', 'handed back to its own lighting'),
                             ('mousepad', 'handed back to its own lighting'), ('mouse', 'handed back to its own lighting'),
                             ('deck', 'reset to its logo')):
            if source in stop_hands_back:
                box.rec.event(source, what)
        box.rec.event('keyboard', 'closed')
        box.board_mode = dict.fromkeys(box.board_mode, "the chip's own cycle")
        return json.loads(json.dumps(fakes.final_record(box, 0), default=str)), since

    def test_only_what_the_stop_itself_did_is_its_hand_back(self):
        # With the keyboard closed unrestored at the stop, the whole map would pass if api-onboard's
        # earlier hand-back still counted
        final, since = self.stopped(True, ('headset-stand', 'mousepad', 'mouse', 'deck'))
        self.assertEqual(e2e.handed_back(final, None, since), ['keyboard not handed back to its own lighting'])
        final, since = self.stopped(True, ('keyboard', 'headset-stand', 'mousepad', 'mouse', 'deck'))
        self.assertEqual(e2e.handed_back(final, None, since), [])
        final, since = self.stopped(False, ('keyboard', 'headset-stand', 'mousepad', 'mouse'))
        self.assertEqual(e2e.handed_back(final, None, since), ['deck not reset to its logo'])

    def test_the_stop_must_hand_the_mousepad_itself_back(self):
        # the app lights the pad itself (ledlab/mm700.py), so the pad's own report is what says it was handed back
        own, since = self.stopped(False, ('keyboard', 'headset-stand', 'mouse', 'deck'))
        self.assertEqual(e2e.handed_back(own, None, since), ['mousepad not handed back to its own lighting'])
        own['events'].append([since + 9, 'mousepad', 'handed back to its own lighting'])
        self.assertEqual(e2e.handed_back(own, None, since), [])
        self.assertEqual(e2e.handed_back(own, None, since + 9), ['keyboard not handed back to its own lighting',
                                                                 'headset-stand not handed back to its own lighting',
                                                                 'mousepad not handed back to its own lighting',
                                                                 'mouse not handed back to its own lighting', 'deck not reset to its logo'])
        final, since = self.stopped(False, ('keyboard', 'headset-stand', 'mouse', 'deck'))
        self.assertEqual(e2e.handed_back(final, None, since, ['hubs', 'keyboard'])[-1:],
                         ['own-hub not handed back'], 'a PC without the pad is asked nothing of it')

    def test_every_report_the_made_up_pad_took_must_be_one_of_its_five(self):
        self.assertEqual(e2e.pad_reports({'pad': {'taken': 2, 'frames': 900, 'strange': 0, 'first': None}}), [])
        self.assertEqual(e2e.pad_reports({'pad': {'taken': 1, 'frames': 9, 'strange': 3, 'first': '65 bytes, 00 08 13'}}),
                         ['3 were not, the first: 65 bytes, 00 08 13'])
        self.assertEqual(e2e.pad_reports({'pad': {'taken': 0, 'frames': 0, 'strange': 0, 'first': None}}),
                         ['the mouse pad was taken 0 times and sent 0 frames'])
        self.assertEqual(e2e.pad_reports({'pad': None}), ["the fakes did not count the mouse pad's reports"])
        self.assertEqual(e2e.described({'expect': 'pad', 'is': 'handed back'}), 'the mouse pad is handed back to its own lighting')
        self.assertEqual(e2e.described({'expect': 'pad', 'is': 'taken'}), 'the mouse pad is taken again')

    @unittest.skipUnless(sys.platform.startswith('linux'), 'the made-up pad is a pipe with a name')
    def test_the_made_up_pad_records_frames_light_by_light_and_counts_what_is_no_report_of_the_pads(self):
        """fakes.MadeUpPad's own reading of a node, with the reports written out here: a frame
        is every red, every green, every blue, and is recorded as red, green and blue for each
        light; the four other reports are said; anything else, and anything at all on the
        first interface, is counted as strange. One node is written and read to its end
        before the other, so which strange report came first is not left to which of the
        two readers is quicker (otherwise one run in four says the other one)."""
        def read_to_its_end(reports, lights):
            reader, writer = os.pipe()
            thread = threading.Thread(target=pad.read, args=(reader, lights))
            thread.start()
            for body in reports:
                os.write(writer, bytes((0, 8, *body)).ljust(65, b'\0'))
            os.close(writer)                # the reader ends at the end of what was written
            thread.join(60)
            os.close(reader)
            self.assertFalse(thread.is_alive())

        with tempfile.TemporaryDirectory(prefix='e2e-pad-test-') as folder:
            box = fakes.Box(Path(folder), {})
            pad = fakes.MadeUpPad(box, None)
            read_to_its_end(((1, 3, 0, 2), (0x0D, 0, 1), (6, 0, 9, 0, 0, 0, 10, 20, 30, 11, 21, 31, 12, 22, 32), (0x12,), (1, 3, 0, 1),
                             (0x13, 7), (6, 0, 9, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 99)), True)
            self.assertEqual([entry[2] for entry in box.rec.frames['mousepad']], [bytes((10, 11, 12, 20, 21, 22, 30, 31, 32))])
            self.assertEqual([what for _, _, source, what in box.rec.events if source == 'mousepad'],
                             ['taken', 'its lights opened', 'keep-alive', 'handed back to its own lighting'])
            self.assertEqual(box.pad, {'taken': 1, 'frames': 1, 'strange': 2, 'first': '65 bytes, 00 08 13 07 00 00 00 00 00 00 00 00 00 00 00 00 00'})
            read_to_its_end(((1, 3, 0, 2),), False)              # the same report, on the interface that is not for lighting
            self.assertEqual((box.pad['taken'], box.pad['frames'], box.pad['strange']), (1, 1, 3))
            self.assertEqual(len(box.rec.frames['mousepad']), 1)
            fresh = fakes.Box(Path(folder), {})
            pad = fakes.MadeUpPad(fresh, None)
            read_to_its_end(((1, 3, 0, 2),), False)
            self.assertEqual(fresh.pad, {'taken': 0, 'frames': 0, 'strange': 1, 'first': 'its first interface was written 00 08 01 03 00 02 00 00'})

    def test_the_stop_must_hand_the_mouse_itself_back(self):
        # the app lights the mouse itself (ledlab/nightsword.py), so the mouse's own report is what says it was handed back
        own, since = self.stopped(False, ('keyboard', 'headset-stand', 'mousepad', 'deck'))
        self.assertEqual(e2e.handed_back(own, None, since), ['mouse not handed back to its own lighting'])
        self.assertEqual(e2e.handed_back(own, None, since, ['hubs', 'keyboard'])[-1:],
                         ['own-hub not handed back'], 'a PC without the mouse is asked nothing of it')
        self.assertIn('mouse not handed back to its own lighting', e2e.handed_back(own, None, since, ['mouse', 'keyboard']))
        own['events'].append([since - 1, 'mouse', 'handed back to its own lighting'])     # a feature's, before the stop: not the stop's
        self.assertEqual(e2e.handed_back(own, None, since), ['mouse not handed back to its own lighting'])
        own['events'].append([since + 9, 'mouse', 'handed back to its own lighting'])
        self.assertEqual(e2e.handed_back(own, None, since), [])
        self.assertEqual(e2e.handed_back(own, None, since, ['mouse', 'keyboard']), [])

    def test_every_report_the_made_up_mouse_took_must_be_one_of_its_three(self):
        self.assertEqual(e2e.mouse_reports({'mouse': {'taken': 2, 'frames': 900, 'strange': 0, 'first': None}}), [])
        self.assertEqual(e2e.mouse_reports({'mouse': {'taken': 1, 'frames': 9, 'strange': 3, 'first': '65 bytes, 00 07 13'}}),
                         ['3 were not, the first: 65 bytes, 00 07 13'])
        self.assertEqual(e2e.mouse_reports({'mouse': {'taken': 1, 'frames': 9, 'strange': 1,
                                                      'first': 'its first interface was written 00 07 04 02 00 00 00 00'}}),
                         ['1 were not, the first: its first interface was written 00 07 04 02 00 00 00 00'])
        self.assertEqual(e2e.mouse_reports({'mouse': {'taken': 0, 'frames': 0, 'strange': 0, 'first': None}}),
                         ['the mouse was taken 0 times and sent 0 frames'])
        self.assertEqual(e2e.mouse_reports({'mouse': None}), ["the fakes did not count the mouse's reports"])
        self.assertEqual(e2e.described({'expect': 'mouse', 'is': 'handed back'}), 'the mouse is handed back to its own lighting')
        self.assertEqual(e2e.described({'expect': 'mouse', 'is': 'taken'}), 'the mouse is taken again')
        self.assertIn('mouse', e2e.SANDBOX_KINDS)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'the made-up mouse is a pipe with a name')
    def test_the_made_up_mouse_records_frames_in_the_apps_order_and_counts_what_is_no_report_of_the_mouses(self):
        """fakes.MadeUpMouse's own reading of a node, with the reports written out here: a
        frame names each light by the mouse's own number (front 1, logo 2, wheel 4, back 6)
        and is recorded as red, green and blue for the front, the wheel, the logo and the
        back; taking the mouse and handing it back are said; anything else is counted as
        strange: a DPI step, a frame that names another light or the lights in another
        order, a report cut short, and anything at all on the first interface, the one the
        mouse's movement and buttons come from. One node is written and read to its end
        before the other."""
        def read_to_its_end(reports, lights, size=65):
            reader, writer = os.pipe()
            thread = threading.Thread(target=mouse.read, args=(reader, lights))
            thread.start()
            for body in reports:
                os.write(writer, bytes((0, 7, *body)).ljust(size, b'\0')[:size])
            os.close(writer)                # the reader ends at the end of what was written
            thread.join(60)
            os.close(reader)
            self.assertFalse(thread.is_alive())

        frame = (0x22, 4, 1, 1, 10, 11, 12, 2, 20, 21, 22, 4, 30, 31, 32, 6, 40, 41, 42)
        with tempfile.TemporaryDirectory(prefix='e2e-mouse-test-') as folder:
            box = fakes.Box(Path(folder), {})
            mouse = fakes.MadeUpMouse(box, None)
            read_to_its_end(((4, 2), frame, (4, 1),
                             (0x13, 2, 0, 1),                                                       # a DPI step: never the app's
                             (0x22, 4, 1, 1, 1, 2, 3, 2, 4, 5, 6, 3, 7, 8, 9, 6, 1, 1, 1),          # light 3, the DPI lamp
                             (0x22, 4, 1, 1, 1, 2, 3, 4, 4, 5, 6, 2, 7, 8, 9, 6, 1, 1, 1),          # the wheel before the logo
                             frame + (99,)), True)                                                  # a byte past the fourth light
            self.assertEqual([entry[2] for entry in box.rec.frames['mouse']],
                             [bytes((10, 11, 12, 30, 31, 32, 20, 21, 22, 40, 41, 42))])             # front, wheel, logo, back
            self.assertEqual([what for _, _, source, what in box.rec.events if source == 'mouse'],
                             ['taken', 'handed back to its own lighting'])
            self.assertEqual(box.mouse, {'taken': 1, 'frames': 1, 'strange': 4,
                                         'first': '65 bytes, 00 07 13 02 00 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00'})
            read_to_its_end(((4, 2),), True, size=64)            # a report cut short is none of the three
            self.assertEqual((box.mouse['taken'], box.mouse['strange']), (1, 5))
            read_to_its_end(((4, 2),), False)                    # the same report, on the interface that is the mouse itself
            self.assertEqual((box.mouse['taken'], box.mouse['frames'], box.mouse['strange']), (1, 1, 6))
            self.assertEqual(len(box.rec.frames['mouse']), 1)
            fresh = fakes.Box(Path(folder), {})
            mouse = fakes.MadeUpMouse(fresh, None)
            read_to_its_end(((4, 2),), False)
            self.assertEqual(fresh.mouse, {'taken': 0, 'frames': 0, 'strange': 1,
                                           'first': 'its first interface was written 00 07 04 02 00 00 00 00'})

    def test_a_stop_whose_start_was_not_marked_is_not_taken_as_a_hand_back(self):
        final, _ = self.stopped(False, ('keyboard', 'headset-stand', 'deck'))
        said = e2e.handed_back(final, None, None)
        self.assertEqual(len(said), 1)
        self.assertIn('the moment the stop began was not marked', said[0])

    def test_every_frame_the_keyboard_is_sent_must_be_its_whole_440_bytes(self):
        self.assertEqual(e2e.whole_frames({'keyboard_frames': {'440': 5120}}), [])
        self.assertEqual(e2e.whole_frames({'keyboard_frames': {'440': 7, '438': 2, 'cut short': 1}}),
                         ['3 of 10 were not (2 of 438 bytes, 1 cut short)'])
        self.assertEqual(e2e.whole_frames({'keyboard_frames': {'441': 1}}),
                         ['1 of 1 were not (1 of 441 bytes)'])
        self.assertEqual(e2e.whole_frames({'keyboard_frames': {}}), ['the keyboard was sent no colour frame at all'])
        self.assertEqual(e2e.whole_frames({}), ["the fakes did not count the keyboard's frames"])

    def test_a_failure_leaves_a_trace_that_starts_with_what_broke(self):
        class Box:
            def control(self, method, path, body=None, timeout=60):
                return (200, b'\x89PNG fake') if path == '/deck.png' else (200, {'state': {}})
        with tempfile.TemporaryDirectory(prefix='e2e-trace-test-') as out:
            runner = e2e.Runner(Box(), {}, Path(out), None)
            result = {'id': 'theme-ember', 'name': 'The ember key', 'how': 'press it', 'ok': False,
                      'sentence': 'The ember key: the fans stayed beads',
                      'steps': [{'n': 1, 'did': 'press the key', 'saw': 'pressed', 'ok': True},
                                {'n': 2, 'expected': 'the fans show ember', 'saw': 'beads', 'ok': False}]}
            runner.evidence(result)
            text = (Path(out) / 'theme-ember' / 'trace.txt').read_text()
            self.assertTrue(text.startswith('The ember key: the fans stayed beads\n'))
            self.assertIn('FAIL  2. expected: the fans show ember', text)
            self.assertEqual((Path(out) / 'theme-ember' / 'deck.png').read_bytes(), b'\x89PNG fake')
            self.assertEqual(json.loads((Path(out) / 'theme-ember' / 'trace.json').read_text())['ok'], False)

    def test_a_light_that_does_not_follow_the_themes_is_said_first(self):
        healthy = {'fans': {'beads-ember': 0.97, 'beads-firefly': 0.68, 'ember-firefly': 1.0},
                   'deck-lcd': {'beads-ember': 0.86, 'beads-firefly': 0.51, 'ember-firefly': 0.84}}
        self.assertTrue(e2e.themes_differ(healthy)['ok'])
        stuck = dict(healthy, **{'headset-stand': {'beads-ember': 0.12, 'beads-firefly': 0.1, 'ember-firefly': 0.15}})
        said = e2e.themes_differ(stuck)
        self.assertFalse(said['ok'])
        self.assertIn('the headset stand looked alike in ember and beads (0.12 apart)', said['sentence'])
        self.assertTrue(said['sentence'].endswith('it does not follow the theme'))

    def test_beads_and_firefly_are_held_apart_light_by_light(self):
        healthy = {'case-strip': {'beads-ember': 0.99, 'beads-firefly': 0.17, 'ember-firefly': 1.0},     # its least
                   'board': {'beads-ember': 1.0, 'beads-firefly': 0.96, 'ember-firefly': 1.0},
                   'deck-lcd': {'beads-ember': 0.86, 'beads-firefly': 0.505, 'ember-firefly': 0.84},
                   'fans': {'beads-ember': 0.96, 'beads-firefly': 0.65, 'ember-firefly': 1.0}}
        self.assertTrue(e2e.themes_differ(healthy)['ok'])
        # firefly's palette taken away: beads' look in firefly (as measured)
        broken = dict(healthy, **{'case-strip': {'beads-ember': 0.99, 'beads-firefly': 0.28, 'ember-firefly': 1.0},
                                  'board': {'beads-ember': 1.0, 'beads-firefly': 0.41, 'ember-firefly': 1.0},
                                  'deck-lcd': {'beads-ember': 0.86, 'beads-firefly': 0.35, 'ember-firefly': 0.84}})
        said = e2e.themes_differ(broken)
        self.assertFalse(said['ok'])
        self.assertIn("the board's three lights looked alike in beads and firefly (0.41 apart", said['sentence'])
        self.assertIn("the deck's screen looked alike in beads and firefly (0.35 apart", said['sentence'])
        self.assertNotIn("light strip", said['sentence'])          # the strip blurs the two either way: not judged

    def test_a_light_dark_all_through_a_theme_is_said(self):
        healthy = {'deck-free-keys': {'beads-ember': 1.0, 'beads-firefly': 1.0, 'ember-firefly': 1.0}}
        said = e2e.themes_differ(healthy, {'ember': ['deck-free-keys']})
        self.assertFalse(said['ok'])
        self.assertIn("the deck's two keys with no picture (second and third of the top row) showed nothing at all in ember",
                      said['sentence'])

    def test_a_stop_with_nothing_to_let_go_is_not_a_hand_back(self):
        final = {'code': 0, 'events': [[1, 'keyboard', 'handed back to its own lighting'],
                                       [2, 'headset-stand', 'handed back to its own lighting'], [3, 'deck', 'reset to its logo'],
                                       [4, 'mousepad', 'handed back to its own lighting'], [5, 'mouse', 'handed back to its own lighting']],
                 'integrated': {}, 'door': {'1': [0, 0, False]},
                 'board_mode': {'6': "the chip's own cycle", '2': "the chip's own cycle", '3': "the chip's own cycle"}}
        said = e2e.handed_back(final, 'red did not freeze them', 0)
        self.assertEqual(said, ['the fans could not be frozen before the stop, so their let-go was not tried '
                                '(red did not freeze them)'])
        final['door'] = {'1': [1, 1, False]}
        self.assertEqual(e2e.handed_back(final, None, 0), ['a fan was left in Time Warp'])

    def test_only_a_run_of_the_trees_whole_map_is_stamped(self):
        with tempfile.TemporaryDirectory(prefix='e2e-stamp-test-') as folder:
            tree = Path(folder)
            (tree / 'tools/verify').mkdir(parents=True)
            own = tree / 'tools/verify/features.toml'
            own.write_text('calibrate_s = 3.0\n')
            other = tree / 'other.toml'
            other.write_text('calibrate_s = 2.0\n')
            self.assertIsNone(e2e.unstamped(None, None, tree, own))
            self.assertEqual(e2e.unstamped('theme-ember', None, tree, own), 'not stamped: only part of the map ran')
            self.assertEqual(e2e.unstamped(None, other, tree, other), 'not stamped: only part of the map ran')
            self.assertIn("is not the tree's own", e2e.unstamped(None, None, tree, other))

    def test_a_full_temp_folder_is_said_plainly(self):
        with tempfile.TemporaryDirectory(prefix='e2e-room-test-') as folder:
            self.assertIsNone(e2e.out_of_room(folder))
            Path(folder, 'app.log').write_text('deck: theme -> ember\nOSError: [Errno 122] Disk quota exceeded\n')
            self.assertEqual(e2e.out_of_room(folder), 'OSError: [Errno 122] Disk quota exceeded')
            self.assertIn('has no room for a run', e2e.room_short(os.path.join(folder, 'not-there')))

    def test_the_ports_are_the_sandboxs_own(self):
        self.assertTrue(all(port in e2e.RANGE for port in e2e.PORTS.values()))
        self.assertFalse(set(e2e.PORTS.values()) & set(fakes.LIVE_PORTS))


class ControlTests(unittest.TestCase):
    """The sandbox's checks over records made up here (no app): what each holds, and
    what it catches."""

    def setUp(self):
        from ledlab.linkmap import FAN_LEDS, STRAND_ORDER
        box = type('Box', (), {})()
        box.rec, box.door = fakes.Records(), {}
        box.facts = {'FAN_LEDS': FAN_LEDS, 'STRAND_ORDER': STRAND_ORDER}
        self.box, self.control = box, fakes.Control(box)
        self.leds = 1 + max(led.i for leds in FAN_LEDS.values() for led in leds)
        self.mark = {'seq': 0, 'at': 0.0}

    def hub(self, t, level):
        frames = self.box.rec.frames.setdefault('hub', fakes.deque())
        frames.append((self.box.rec._next(), t, bytes(6) + bytes((level, 0, 0, 0)) * self.leds))

    def freeze(self, t, answered=True):
        fans = [{'channel': ch, 'mode': 1, 'speed': 1, 'double': False} for ch in self.box.facts['STRAND_ORDER']]
        self.box.rec.events.append((self.box.rec._next(), t, 'door', {'fans': fans}))
        if answered:                                        # the app has the hub's answer
            self.box.rec.events.append((self.box.rec._next(), t + 0.004, 'door-answered', {'ok': True, 'fans': []}))

    def held(self, level, change_at=None, until=13.0):
        self.hub(9.9, 40)                                   # the theme moving before the freeze
        self.freeze(10.0)
        self.hub(10.005, 41)                                # the engine's frame in flight at the answer
        self.hub(10.015, 60)                                # the make-up coming in
        t = 10.03
        while t < until:
            self.hub(t, level - 1 if change_at is not None and abs(t - change_at) < 0.005 else level)
            t += 0.0105

    def test_the_level_is_the_brightest_byte_of_the_newest_frames(self):
        for at, level in enumerate([255] * 5 + [76] * 20):                  # full, then dimmed to 30 %
            self.box.rec.frame('own-hub', bytes((level, level // 2, 0)) * 174)
        ok, saw = self.control.check_level({'light': 'own-hub', 'most': 30, 'least': 10, 'frames': 20}, self.mark)
        self.assertTrue(ok, saw)
        self.assertFalse(self.control.check_level({'light': 'own-hub', 'most': 30, 'frames': 25}, self.mark)[0])   # a full one among them
        self.assertFalse(self.control.check_level({'light': 'own-hub', 'least': 60, 'frames': 20}, self.mark)[0])
        self.assertEqual(self.control.check_level({'light': 'own-hub', 'most': 30, 'frames': 40}, self.mark),
                         (False, 'only 25 frames so far'))
        self.assertEqual(self.control.check_level({'light': 'keyboard', 'most': 30}, self.mark)[0], False)   # no frame at all

    def test_the_hub_of_its_own_is_judged_by_who_drives_it_and_what_its_fans_and_pump_were_set_to(self):
        box = self.box
        box.plugged = fakes.OWN_PLUGGED
        fans = [channel for channel in fakes.OWN_PLUGGED if channel != fakes.OWN_PUMP]
        box.own = {'mode': 'the app', 'taken': 1, 'speeds': {**dict.fromkeys(fans, 20), fakes.OWN_PUMP: 70}, 'ever': [20],
                   'opened': 1, 'closed': 0}
        check = self.control.check_own_hub
        self.assertEqual(check({'mode': 'the app', 'taken': 1, 'fans': 20, 'pump': 70}, self.mark)[0], True)
        self.assertEqual(check({'mode': 'its own'}, self.mark)[0], False)
        self.assertEqual(check({'fans': 70}, self.mark)[0], False)          # the pump's percent is no fan's
        self.assertEqual(check({'pump': 20}, self.mark)[0], False)
        self.assertEqual(check({'taken': 2}, self.mark)[0], False)
        box.own['speeds'][fans[1]] = 100
        ok, saw = check({'mode': 'the app', 'fans': 20, 'pump': 70}, self.mark)
        self.assertEqual((ok, saw['fans'][str(fans[1])]), (False, 100))     # every fan, not most of them
        del box.own['speeds'][fans[1]]
        ok, saw = check({'mode': 'the app', 'fans': 20, 'pump': 70}, self.mark)
        self.assertEqual((ok, saw['fans'][str(fans[1])]), (False, None))    # a fan that was never set is not at 20
        box.own = {'mode': 'the app', 'taken': 2, 'speeds': {**dict.fromkeys(fans, 20), fakes.OWN_PUMP: 70}, 'ever': [20],
                   'opened': 2, 'closed': 1}
        self.assertEqual(check({'mode': 'the app', 'taken': 1, 'fans': 20, 'pump': 70}, self.mark)[0], False)   # let go and taken again
        box.own = {'mode': 'the app', 'taken': 1, 'speeds': {}, 'ever': [], 'opened': 1, 'closed': 0}
        self.assertEqual(check({'mode': 'the app', 'fans': 20}, self.mark)[0], False)      # taken, and no fan set yet

    def test_a_percent_no_fan_was_ever_sent_is_judged_over_the_whole_run_and_a_hub_of_fans_alone_by_its_own_fans(self):
        box = self.box
        box.plugged = fakes.OWN_FANS_ALONE
        fans = sorted(fakes.OWN_FANS_ALONE)
        box.own = {'mode': 'the app', 'taken': 1, 'speeds': dict.fromkeys(fans, 50), 'ever': [50], 'opened': 1, 'closed': 0}
        check = self.control.check_own_hub
        ok, saw = check({'mode': 'the app', 'taken': 1, 'fans': 50, 'never': 70}, self.mark)
        self.assertEqual((ok, saw['pump'], sorted(saw['fans'])), (True, None, sorted(map(str, fans))))     # no pump is asked of it
        box.own['ever'] = [50, 70]                                          # at 50 now, and 70 on the way there
        ok, saw = check({'fans': 50, 'never': 70}, self.mark)
        self.assertEqual((ok, saw['ever']), (False, [50, 70]))
        self.assertEqual(check({'fans': 50, 'never': 80}, self.mark)[0], True)

    def test_the_lights_looked_at_are_those_of_the_parts_the_made_up_pc_has(self):
        box = self.box
        box.parts = list(fakes.PCS['hubs']['parts'])
        self.assertEqual(self.control.lights(), ['own-hub'])
        box.parts = list(fakes.PCS['hubs-keyboard']['parts'])
        self.assertEqual(self.control.lights(), ['keyboard', 'own-hub'])
        box.parts = list(fakes.PCS['first']['parts'])
        first = self.control.lights()
        self.assertEqual(first[:2], ['fans', f"fan-{box.facts['STRAND_ORDER'][0]}"])
        self.assertEqual(len(first), 1 + len(box.facts['STRAND_ORDER']) + 11)
        self.assertNotIn('own-hub', first)

    def test_still_takes_every_frame_from_the_freeze_on(self):
        self.held(200)
        ok, saw = self.control.check_still({'light': 'fans', 'frames': 60}, self.mark)
        self.assertTrue(ok, saw)
        self.setUp()
        self.held(200, change_at=12.5)                      # one step off once, late in the hold: a flash
        ok, saw = self.control.check_still({'light': 'fans', 'frames': 60}, self.mark)
        self.assertFalse(ok)
        self.assertIn('2 changes among', saw)

    def test_still_needs_the_freeze_to_have_been_asked_and_answered(self):
        self.hub(1.0, 200)
        ok, saw = self.control.check_still({'light': 'fans', 'frames': 1}, self.mark)
        self.assertFalse(ok)
        self.assertIn('never asked', saw)
        self.freeze(2.0, answered=False)
        for n in range(10):
            self.hub(2.1 + n / 100, 200)
        ok, saw = self.control.check_still({'light': 'fans', 'frames': 1}, self.mark)
        self.assertFalse(ok)
        self.assertIn('never answered', saw)

    def test_a_change_right_after_the_hub_took_the_fans_is_a_flash(self):
        self.hub(9.9, 40)
        self.freeze(10.0)
        for n, level in enumerate([41, 60, 200, 201, 202] + [200] * 100):    # still moving once settled
            self.hub(10.005 + n * 0.0105, level)
        ok, saw = self.control.check_still({'light': 'fans', 'frames': 60}, self.mark)
        self.assertFalse(ok)
        self.assertIn('3 changes among', saw)

    def test_still_is_judged_only_when_its_time_has_run_out(self):
        now = fakes.time.monotonic()
        self.hub(now - 2.0, 40)
        self.freeze(now - 1.9)
        for n in range(120):
            self.hub(now - 1.7 + n * 0.01, 200)
        started = fakes.time.monotonic()
        answer = self.control.expect({'kind': 'still', 'light': 'fans', 'frames': 60, 'within_s': 0.4,
                                      'mark': {'seq': 0, 'at': started}})
        self.assertTrue(answer['ok'], answer)
        self.assertGreaterEqual(fakes.time.monotonic() - started, 0.4)

    def test_the_make_up_lifts_a_frozen_fan(self):
        self.held(200)                                      # 40 before, 200 held: five times
        self.assertTrue(self.control.check_made_up({}, self.mark)[0])
        self.setUp()
        self.held(41)                                       # held as it was: no make-up
        ok, saw = self.control.check_made_up({}, self.mark)
        self.assertFalse(ok)
        self.assertIn('not made up', saw)

    def test_the_door_wants_single_blades_unless_told(self):
        for ch in self.box.facts['STRAND_ORDER']:
            self.box.door[ch] = (1, 1, False)
        self.assertTrue(self.control.check_door({'mode': 1, 'speed': 1}, self.mark)[0])
        self.assertFalse(self.control.check_door({'mode': 1, 'double': True}, self.mark)[0])
        self.assertTrue(self.control.check_door({'mode': 1, 'double': None}, self.mark)[0])      # either
        self.box.door[1] = (1, 1, True)
        ok, saw = self.control.check_door({'mode': 1}, self.mark)
        self.assertFalse(ok)
        self.assertIn('fans [1]', saw)

    def test_a_launch_is_the_whole_command_and_a_refused_try_counts(self):
        self.box.rec.event('launcher', fakes.LAUNCH + ['gtk-launch', 'chatgpt'])
        self.assertTrue(self.control.check_launched({'command': ['gtk-launch', 'chatgpt']}, self.mark)[0])
        self.assertFalse(self.control.check_launched({'command': ['chatgpt']}, self.mark)[0])
        self.assertFalse(self.control.check_launched({}, self.mark)[0])
        self.setUp()
        self.box.rec.event('launcher', ['refused', 'ptyxis', '--new-window'])
        self.assertFalse(self.control.check_launched({}, self.mark)[0])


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


class PageTests(unittest.TestCase):
    """page.py as the runner calls it, with a stand-in for page.py: never drawn while
    the screen saver shows, stopped with all it started when it overstays, one picture
    of the page a run for a failure's evidence."""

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

    def test_its_verdict_is_taken(self):
        self.assertTrue(self.shoot('ok')[0])
        ok, saw = self.shoot('broken')
        self.assertFalse(ok)
        self.assertEqual(saw['summary'], 'broken')

    def test_nothing_is_drawn_while_the_screen_saver_shows(self):
        ok, saw = self.shoot('ok', showing=True)
        self.assertTrue(ok)
        self.assertIn('the screen saver shows', saw['skipped'])
        self.assertFalse((self.folder / 'calls').exists())

    def test_a_page_py_that_could_not_run_is_no_verdict(self):
        ok, saw = self.shoot('could not')
        self.assertTrue(ok)
        self.assertIn('Chromium did not start', saw['skipped'])

    def test_one_that_overstays_is_stopped_with_all_it_started(self):
        started = time.monotonic()
        ok, saw = self.shoot('sleep', {'name': 'tabs', 'within_s': 1.5})
        self.assertFalse(ok)
        self.assertIn('did not finish in 2 s', saw)
        self.assertLess(time.monotonic() - started, 20)
        pid = int((self.folder / 'grandchild').read_text())
        ended = gone(pid)
        if not ended:                                       # never left running, whatever the test says
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        self.assertTrue(ended, "page.py's own child outlived it")

    def test_a_run_takes_one_picture_for_its_failures_of_one_tab_under_a_short_limit(self):
        class Box:
            def control(self, method, path, body=None, timeout=60):
                return (200, b'png') if path == '/deck.png' else (200, {})
        self.runner.box = Box()
        (self.folder / 'how').write_text('ok')
        with unittest.mock.patch.object(e2e, 'saver_showing', lambda: False):
            for name in ('first', 'second'):
                self.runner.evidence({'id': name, 'name': name, 'how': '', 'ok': False, 'sentence': name, 'steps': []})
        calls = (self.folder / 'calls').read_text().splitlines()
        self.assertEqual(len(calls), 1)
        self.assertIn('--views pc', calls[0])
        self.assertIn('first', calls[0])
        said = json.loads((self.out / 'second' / 'trace.json').read_text())['page_picture']
        self.assertIn("first's failure has it", said)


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
for part in ('mousepad', 'mouse'):      # what the made-up pad and mouse counted all run long, as the real fakes.py keeps it
    if part in box.parts:
        setattr(box, 'pad' if part == 'mousepad' else 'mouse', {'taken': 1, 'frames': 9, 'strange': 0, 'first': None})
if 'hubs' in box.parts:                 # the app took the hub of its own, as it does on such a PC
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
SHELF_WITH_HUBS = 'SHELF = {"keyboard": Part({"keyboard": 146}, "its lights"), "hubs": Part({}, "the hubs")}\n'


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

    def sentence(self, report, which):
        return next(r['sentence'] for r in report['features'] if r['id'] == which)

    def failed_on_its_problems_alone(self, code, report, failed, checks):
        """Every check of the run passed (`checks`, in order), and the run failed all the
        same: exit 1, not ok, the summary saying the first problem, the stamp not ok."""
        self.assertEqual([r['id'] for r in report['features']], checks)
        self.assertEqual((code, failed, report['ok']), (1, [], False), report)
        self.assertTrue(report['problems'], report)
        self.assertEqual(report['summary'], f'{len(checks)} of {len(checks)} features passed; {report["problems"][0]}')
        self.assertEqual({k: self.stamp(report)[k] for k in ('stage', 'ok')}, {'stage': 'e2e', 'ok': False})

    def test_a_run_where_everything_holds_passes_and_is_stamped_so(self):
        code, report, failed = self.run_e2e()
        self.assertEqual((code, failed, report['problems']), (0, [], []), report)
        self.assertTrue(report['ok'])
        self.assertEqual([r['id'] for r in report['features']], ['themes-differ', 'holds', 'hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports'])
        self.assertEqual(report['summary'], '6 features passed')
        self.assertEqual({k: self.stamp(report)[k] for k in ('stage', 'ok')}, {'stage': 'e2e', 'ok': True})

    def with_hubs_on_the_shelf(self):
        (self.tree / 'ledlab').mkdir()
        (self.tree / 'ledlab' / 'parts.py').write_text(SHELF_WITH_HUBS)

    def test_a_feature_of_another_pc_is_not_run_on_a_tree_whose_shelf_has_not_its_part_and_the_run_says_so(self):
        """A tree from before the part `hubs`: the features of `first` are judged as ever, and
        no other PC is stood up."""
        code, report, failed = self.run_e2e(ON_HUBS)
        self.assertEqual((code, failed, report['problems']), (0, [], []), report)
        self.assertEqual([r['id'] for r in report['features']], ['themes-differ', 'holds', 'hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports', 'on-hubs'])
        self.assertEqual(report['features'][-1]['skipped'], "this tree's shelf has no part named hubs")
        self.assertEqual(report['summary'], '6 features passed, 1 skipped (on-hubs)')
        self.assertTrue(self.stamp(report)['ok'])

    def test_a_feature_of_another_pc_runs_on_that_pc_stood_up_after_the_first_with_its_own_last_checks(self):
        self.with_hubs_on_the_shelf()
        code, report, failed = self.run_e2e(ON_HUBS)
        self.assertEqual((code, failed, report['problems']), (0, [], []), report)
        self.assertEqual([r['id'] for r in report['features']],
                         ['themes-differ', 'holds', 'hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports', 'themes-differ-hubs', 'on-hubs', 'hand-back-hubs'])
        self.assertEqual(report['summary'], '9 features passed')            # no keyboard on that PC: no frames of one to judge
        self.assertEqual(len([note for note in report['notes'] if note.startswith('the sandbox app runs under')]), 1)
        self.assertTrue(self.stamp(report)['ok'])

    def test_a_hub_left_taken_when_the_app_stops_fails_the_run(self):
        self.with_hubs_on_the_shelf()
        code, report, failed = self.run_e2e(ON_HUBS, stop_hubs=(('own-hub', 'closed'),))
        self.assertEqual((code, failed), (1, ['hand-back-hubs']), report)
        self.assertEqual(self.sentence(report, 'hand-back-hubs'), "When the app stops: own-hub not handed back; the PC's own hub "
                                                                  'was left taken: it does not drive itself again')
        self.assertFalse(self.stamp(report)['ok'])

    def test_one_pcs_failure_fails_a_run_whose_other_pc_held_and_the_other_way_round(self):
        self.with_hubs_on_the_shelf()
        code, report, failed = self.run_e2e(ON_HUBS + BREAKS)
        self.assertEqual((code, failed), (1, ['breaks']), report)
        self.assertEqual(report['summary'], '9 of 10 features passed')
        wrong = ON_HUBS.replace('mode = "the app"', 'mode = "its own"')
        code, report, failed = self.run_e2e(wrong)
        self.assertEqual((code, failed), (1, ['on-hubs']), report)
        self.assertIn("the PC's own hub drives itself: not so", self.sentence(report, 'on-hubs'))

    def test_a_feature_that_needs_a_path_is_run_where_the_api_serves_it_and_skipped_in_words_where_not(self):
        with unittest.mock.patch.object(e2e, 'served_paths', lambda: {'/v1/state', '/v1/own'}):
            code, report, failed = self.run_e2e(NEEDS)
        self.assertEqual((code, failed, report['summary']), (0, [], '7 features passed'), report)
        with unittest.mock.patch.object(e2e, 'served_paths', lambda: {'/v1/state'}):
            code, report, failed = self.run_e2e(NEEDS)
        self.assertEqual((code, failed, report['summary']), (0, [], '6 features passed, 1 skipped (needs-a-path)'), report)
        self.assertEqual(next(r for r in report['features'] if r['id'] == 'needs-a-path')['skipped'], "this tree's API has no /v1/own")
        with unittest.mock.patch.object(e2e, 'served_paths', lambda: None):  # an API that could not be asked: the feature says what it finds
            code, report, failed = self.run_e2e(NEEDS)
        self.assertEqual((code, failed, report['summary']), (0, [], '7 features passed'), report)

    def test_a_feature_that_needs_a_field_is_run_where_the_answer_has_it_and_skipped_in_words_where_not(self):
        """A tree that serves the path and has not the field yet: the feature is skipped, by
        name, and nothing else of the run changes."""
        served = unittest.mock.patch.object(e2e, 'served_paths', lambda: {'/v1/state', '/v1/own'})
        asked = []

        def answers(has):
            return lambda path, field: asked.append((path, field)) or has
        with served, unittest.mock.patch.object(e2e, 'answers', answers(True)):
            code, report, failed = self.run_e2e(NEEDS_FIELD)
        self.assertEqual((code, failed, report['summary']), (0, [], '7 features passed'), report)
        self.assertEqual(asked, [('/v1/own', 'own.fans')])
        with served, unittest.mock.patch.object(e2e, 'answers', answers(False)):
            code, report, failed = self.run_e2e(NEEDS_FIELD)
        self.assertEqual((code, failed, report['summary']), (0, [], '6 features passed, 1 skipped (needs-a-field)'), report)
        self.assertEqual(next(r for r in report['features'] if r['id'] == 'needs-a-field')['skipped'], "this tree's /v1/own has no own.fans")
        with served, unittest.mock.patch.object(e2e, 'answers', answers(None)):      # could not be asked: the feature says what it finds
            code, report, failed = self.run_e2e(NEEDS_FIELD)
        self.assertEqual((code, failed, report['summary']), (0, [], '7 features passed'), report)
        with unittest.mock.patch.object(e2e, 'served_paths', lambda: {'/v1/state'}), \
                unittest.mock.patch.object(e2e, 'answers', unittest.mock.Mock(side_effect=AssertionError('asked of a path not served'))):
            code, report, failed = self.run_e2e(NEEDS_FIELD)                 # no such path: that is said, and the field is not asked for
        self.assertEqual(next(r for r in report['features'] if r['id'] == 'needs-a-field')['skipped'], "this tree's API has no /v1/own")

    def test_a_feature_that_fails_fails_the_run_its_exit_code_and_its_stamp(self):
        code, report, failed = self.run_e2e(BREAKS)
        self.assertEqual((code, failed), (1, ['breaks']), report)
        self.assertFalse(report['ok'])
        self.assertEqual(report['summary'], '6 of 7 features passed')
        self.assertEqual(self.sentence(report, 'breaks'), 'A feature that breaks: nothing was launched')
        self.assertTrue((Path(report['out']) / 'breaks' / 'trace.txt').is_file())
        self.assertEqual({k: self.stamp(report)[k] for k in ('stage', 'ok')}, {'stage': 'e2e', 'ok': False})

    def test_a_stop_that_does_not_hand_the_keyboard_back_fails_though_a_feature_did(self):
        code, report, failed = self.run_e2e(stop=HANDED_BACK[1:])
        self.assertEqual((code, failed), (1, ['hand-back']), report)
        self.assertEqual(self.sentence(report, 'hand-back'), 'When the app stops: keyboard not handed back to its own lighting')
        self.assertFalse(self.stamp(report)['ok'])

    def test_a_keyboard_frame_short_of_its_440_bytes_fails_the_run(self):
        code, report, failed = self.run_e2e(keyboard=(440, 438, 440))
        self.assertEqual((code, failed), (1, ['keyboard-frames']), report)
        self.assertEqual(self.sentence(report, 'keyboard-frames'), 'Every frame the keyboard is sent is a colour frame of its '
                                                                    'whole 440 bytes: 1 of 3 were not (1 of 438 bytes)')
        self.assertFalse(self.stamp(report)['ok'])

    def test_a_keyboard_frame_with_other_bytes_where_a_colour_frame_says_so_fails_the_run(self):
        # With the driver's 12 00 made 13 00, a fake could take the frames' colours as the keyboard's light and
        # count them whole, and a run pass. All four bytes are held, one frame for each (with two, a fake that let
        # the second or the fourth byte go would pass it)
        code, report, failed = self.run_e2e(keyboard=(440, [440, '01 00 12 00'], [440, '00 01 12 00'], [440, '00 00 13 00'],
                                                      [440, '00 00 12 01'], 440))
        self.assertEqual((code, failed), (1, ['keyboard-frames']), report)
        self.assertEqual(self.sentence(report, 'keyboard-frames'),
                         'Every frame the keyboard is sent is a colour frame of its whole 440 bytes: 4 of 6 were not '
                         '(1 with 00 00 12 01 after its length, where a colour frame has 00 00 12 00, '
                         '1 with 00 00 13 00 after its length, where a colour frame has 00 00 12 00, '
                         '1 with 00 01 12 00 after its length, where a colour frame has 00 00 12 00, '
                         '1 with 01 00 12 00 after its length, where a colour frame has 00 00 12 00)')
        self.assertFalse(self.stamp(report)['ok'])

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

    def test_a_process_left_running_fails_the_run_though_every_check_passed(self):
        stop, left = e2e.Sandbox.stop, []

        def stop_and_leave_one(box):            # the stop, and a process that names the sandbox's folder still running
            said = stop(box)
            left.append(subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()', str(box.dir)],
                                         stdin=subprocess.PIPE, env=CHILD_ENV))
            return said

        try:
            with unittest.mock.patch.object(e2e.Sandbox, 'stop', stop_and_leave_one):
                code, report, failed = self.run_e2e()
        finally:
            for one in left:
                one.kill()
                one.wait(60)
                one.stdin.close()
        self.assertEqual(report['problems'], [f'left behind: process {left[0].pid} still runs'])
        self.failed_on_its_problems_alone(code, report, failed, ['themes-differ', 'holds', 'hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports'])

    def test_a_process_that_overstays_its_sigterm_fails_the_run_though_every_check_passed(self):
        with unittest.mock.patch.object(e2e, 'STOP_S', {'viewer': 0.2, 'app': 40}):     # it never stops: no 10 s waited
            code, report, failed = self.run_e2e(viewer='holds on')
        self.assertEqual(report['problems'], ['the sandbox viewer did not stop within 0.2 s of SIGTERM'])
        self.failed_on_its_problems_alone(code, report, failed, ['themes-differ', 'holds', 'hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports'])

    def test_a_calibration_that_failed_fails_the_run_though_the_checks_after_it_passed(self):
        code, report, failed = self.run_e2e(calibrate='fails')
        self.assertEqual(len(report['problems']), 1, report)
        self.assertTrue(report['problems'][0].startswith('calibration failed: '), report['problems'])
        self.assertIn('the made-up app could not tell its themes apart', report['problems'][0])
        self.failed_on_its_problems_alone(code, report, failed, ['hand-back', 'keyboard-frames', 'mousepad-reports', 'mouse-reports'])


if __name__ == '__main__':
    unittest.main()

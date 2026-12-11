"""The graphics cards' fans for Tornado Mode: the helper root installs
(deploy/cardfans/rgb_cardfans.py), its fences, and this app's side of it
(orchestratorgb/devices/cardfans.py).

No card is touched: the helper is run against made-up card files that behave as the
kernel's do (a floor in a range, a number and then 'c' to take it, anything else
refused), and against a socket pair."""
import errno
import importlib.util
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import unittest
from unittest import mock

from orchestratorgb.devices import cardfans
from orchestratorgb.engine.state import State

ROOT = Path(__file__).resolve().parents[1]
S = 1_000_000_000
LINUX = sys.platform.startswith('linux')        # the helper and its door are Linux's and systemd's


def helper():
    """The helper's module, loaded from where the installer takes it."""
    spec = importlib.util.spec_from_file_location('rgb_cardfans', ROOT / 'deploy/cardfans/rgb_cardfans.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Kernel:
    """The cards' floor files as the kernel keeps them, by descriptor: read whole from
    the start; a write is one line, a whole percent inside the card's range (waiting
    until 'c') or 'c' or 'r', and anything else is refused, as amdgpu refuses it."""

    def __init__(self, **cards):
        self.cards = {fd: {'floor': floor, 'least': least, 'most': most, 'waiting': None, 'default': floor}
                      for fd, (floor, least, most) in enumerate(cards.values(), 10)}
        self.names = dict(zip(cards, self.cards))
        self.writes = []
        self.broken = set()

    def pread(self, fd, size, offset):
        card = self.cards[fd]
        assert offset == 0
        return f"FAN_MINIMUM_PWM:\n{card['floor']}\nOD_RANGE:\nMINIMUM_PWM: {card['least']} {card['most']}\n".encode()

    def pwrite(self, fd, data, offset):
        card = self.cards[fd]
        self.writes.append((fd, data))
        if fd in self.broken:
            raise OSError(errno.EINVAL, 'Invalid argument')
        text = data.decode().strip()
        if text == 'c':
            if card['waiting'] is not None:
                card['floor'], card['waiting'] = card['waiting'], None
        elif text == 'r':
            card['waiting'] = card['default']
        elif text.isdigit() and card['least'] <= int(text) <= card['most']:
            card['waiting'] = int(text)
        else:
            raise OSError(errno.EINVAL, 'Invalid argument')
        return len(data)

    def floors(self):
        return [card['floor'] for card in self.cards.values()]


@unittest.skipUnless(LINUX, "the graphics cards' fan helper is for Linux")
class HelperTests(unittest.TestCase):
    def setUp(self):
        self.h = helper()
        self.kernel = Kernel(a=(20, 20, 100), b=(30, 30, 100), c=(45, 30, 100))
        for patcher in (mock.patch.object(self.h.os, 'pread', self.kernel.pread),
                        mock.patch.object(self.h.os, 'pwrite', self.kernel.pwrite)):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.cards = [self.h.Card(name, fd) for name, fd in self.kernel.names.items()]
        self.now = 50 * S
        self.said = []
        self.seen = []

    def look(self):
        """A step of serve(): the floors as they stand at that moment are kept in `seen`."""
        self.seen.append(self.kernel.floors())

    def serve(self, *steps):
        """One run of the helper. Each step is (what, seconds): `what` is handed over
        (BLOW, REST or any other byte as a fresh message; bytes as they are; None for
        a wait that ends with nothing; self.look to note the floors and then nothing),
        and then the test's clock moves on by `seconds`."""
        test, steps = self, list(steps)
        waited = [0.0]

        class Door:
            def settimeout(self, seconds):
                pass

            def recv(self, size):
                test.now += round(waited[0] * S)
                what, waited[0] = steps.pop(0)
                if callable(what):
                    what()
                    what = None
                if what is None:
                    raise TimeoutError
                return what if isinstance(what, bytes) else test.h.MESSAGE.pack(what, test.now)

        count = len(steps)
        return self.h.serve(Door(), self.cards, lambda: self.now, lambda *said, **_: self.said.append(said[0]), turns=count)

    def test_a_cards_file_reads_as_its_floor_and_its_range(self):
        self.assertEqual(self.h.stands('FAN_MINIMUM_PWM:\n20\nOD_RANGE:\nMINIMUM_PWM: 20 100\n'), (20, 20, 100))
        for text in ('', 'FAN_MINIMUM_PWM:\n', 'FAN_MINIMUM_PWM:\nx\nOD_RANGE:\nMINIMUM_PWM: 20 100\n',
                     'FAN_MINIMUM_PWM:\n20\n', 'FAN_MINIMUM_PWM:\n10\nOD_RANGE:\nMINIMUM_PWM: 20 100\n',
                     'FAN_MINIMUM_PWM:\n20\nOD_RANGE:\nMINIMUM_PWM: 20 300\n'):
            self.assertIsNone(self.h.stands(text), text)

    def test_blow_puts_every_floor_at_the_cards_own_top_and_rest_puts_it_back(self):
        until = self.serve((self.h.BLOW, 0.1), (self.look, 0.1), (self.h.REST, 0.1))
        self.assertEqual(self.seen, [[100, 100, 100]])
        self.assertEqual(self.kernel.floors(), [20, 30, 45])        # each where it was, not at a default
        self.assertIsNone(until)

    def test_only_a_floor_and_the_cards_word_to_take_it_are_ever_written(self):
        self.serve((self.h.BLOW, 1.0), (self.h.BLOW, 1.0), (self.h.BLOW, 1.0), (self.h.REST, 0.1))
        written = {data for _, data in self.kernel.writes}
        self.assertEqual(written, {b'100\n', b'c\n', b'20\n', b'30\n', b'45\n'})
        self.assertEqual(len(self.kernel.writes), 12)               # raised once, not again with every BLOW

    def test_the_floors_go_back_by_themselves_when_blow_stops_coming(self):
        hold = self.h.HOLD_NS / S
        self.serve((self.h.BLOW, hold - 0.1), (self.look, 0.2), (None, 0.1))    # the app is gone: nothing more comes
        self.assertEqual(self.seen, [[100, 100, 100]])              # still up just before the time is out
        self.assertEqual(self.kernel.floors(), [20, 30, 45])
        self.assertIn('their own again', self.said[-1])

    def test_a_blow_that_keeps_coming_keeps_them_up(self):
        self.serve(*[(self.h.BLOW, 1.0)] * 60, (self.look, 0.0))    # one a second, for a minute
        self.assertEqual(self.seen, [[100, 100, 100]])

    def test_a_message_that_is_not_fresh_or_not_one_moves_nothing(self):
        stale = self.h.MESSAGE.pack(self.h.BLOW, self.now - self.h.FRESH_NS - 1)
        ahead = self.h.MESSAGE.pack(self.h.BLOW, self.now + S)
        fresh = self.h.MESSAGE.pack(self.h.BLOW, self.now)
        for message in (stale, ahead, b'', b'!', fresh + b'x', fresh[:-1], self.h.WAKE, ord('r'), 100, os.urandom(9)):
            self.assertIsNone(self.serve((message, 0.0)), message)
        self.assertEqual((self.kernel.floors(), self.kernel.writes), ([20, 30, 45], []))

    def test_no_message_carries_a_number(self):
        self.assertEqual(self.h.MESSAGE.size, 9)                    # one byte of what, and the sender's clock
        for what in range(256):
            self.kernel.writes.clear()
            self.serve((what, 0.1), (self.h.REST, 2.0))
            self.assertLessEqual({data for _, data in self.kernel.writes}, {b'100\n', b'c\n', b'20\n', b'30\n', b'45\n'})
            self.now += 2 * S
        self.assertEqual(self.kernel.floors(), [20, 30, 45])

    def test_blowing_again_waits_a_moment_after_a_rest(self):
        apart = self.h.APART_NS / S
        self.serve((self.h.BLOW, 0.2), (self.h.REST, 0.2), (self.h.BLOW, 0.1), (self.look, apart), (self.h.BLOW, 0.1),
                   (self.look, 0.0))
        self.assertEqual(self.seen, [[20, 30, 45], [100, 100, 100]])

    def test_a_card_left_at_its_top_by_a_helper_that_was_killed_goes_back_to_its_least(self):
        self.serve((self.h.BLOW, 0.1))
        self.cards = [self.h.Card(name, fd) for name, fd in self.kernel.names.items()]     # a new helper: it remembers nothing
        self.now += 2 * S
        self.serve((self.h.BLOW, 0.1), (self.h.REST, 0.1))
        self.assertEqual(self.kernel.floors(), [20, 30, 30])        # never left blowing for good

    def test_a_card_that_refuses_does_not_stop_the_others(self):
        self.kernel.broken.add(self.kernel.names['b'])
        self.serve((self.h.BLOW, 0.1), (self.look, 0.1), (self.kernel.broken.clear, 0.1), (self.h.REST, 0.1))
        self.assertEqual(self.seen, [[100, 30, 100]])
        self.assertIn('2 of 3', self.said[0])
        self.assertEqual(self.kernel.floors(), [20, 30, 45])

    def test_a_card_can_never_be_asked_for_less_than_its_own_least(self):
        card = self.cards[2]
        card.blow()
        self.kernel.cards[card.fd]['least'] = 60                    # the card's range moved under it meanwhile
        card.rest()
        self.assertGreaterEqual(self.kernel.floors()[2], 60)

    def test_it_takes_the_socket_and_the_cards_files_from_systemd_and_opens_nothing_itself(self):
        made = mock.Mock()                      # no descriptor of this test's own is ever wrapped
        self.h.socket = mock.Mock(socket=made)
        with mock.patch.dict(os.environ, {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '3',
                                          'LISTEN_FDNAMES': 'card-0000-0c-00.0:rgb-cardfans.socket:card-0000-2a-00.0'}):
            sock, cards = self.h.handed()
        made.assert_called_once_with(fileno=4)
        self.assertEqual((sock, cards), (made.return_value, {'card-0000-0c-00.0': 3, 'card-0000-2a-00.0': 5}))
        made.reset_mock()
        for env in ({'LISTEN_PID': '1', 'LISTEN_FDS': '2', 'LISTEN_FDNAMES': 'card-a:door'},        # not for this process
                    {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '2', 'LISTEN_FDNAMES': 'card-a:card-b'},     # no socket
                    {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '3', 'LISTEN_FDNAMES': 'a:b:card-c'},        # two sockets
                    {'LISTEN_PID': str(os.getpid()), 'LISTEN_FDS': '3', 'LISTEN_FDNAMES': 'door:card-a:card-a'}):
            with mock.patch.dict(os.environ, env), self.assertRaises(SystemExit):
                self.h.handed()
        made.assert_not_called()
        source = (ROOT / 'deploy/cardfans/rgb_cardfans.py').read_text(encoding='utf-8')
        code = source.split('"""', 2)[2]
        self.assertNotIn('open(', code)                             # it opens no file itself
        self.assertNotIn('/sys', code)
        self.assertNotIn('orchestratorgb', code)                            # and leans on nothing in the checkout
        self.assertNotIn('import subprocess', code)

    def test_the_service_is_handed_the_cards_floors_and_nothing_else(self):
        service = (ROOT / 'deploy/cardfans/rgb-cardfans.service').read_text(encoding='utf-8').splitlines()
        door = (ROOT / 'deploy/cardfans/rgb-cardfans.socket').read_text(encoding='utf-8').splitlines()
        for line in ('@CARDS@', 'DynamicUser=yes', 'NoNewPrivileges=yes', 'CapabilityBoundingSet=', 'PrivateDevices=yes',
                     'PrivateNetwork=yes', 'ProtectSystem=strict', 'ProtectHome=yes', 'ProtectKernelTunables=yes',
                     'ExecStart=/usr/bin/python3 -I /usr/local/lib/rgb-cardfans/rgb_cardfans.py'):
            self.assertIn(line, service)
        self.assertFalse([line for line in service if line.startswith(('OpenFile=', 'SupplementaryGroups', 'Group=', 'User=',
                                                                         'ReadWritePaths', 'DeviceAllow'))])
        for line in ('ListenDatagram=/run/rgb-cardfans.sock', 'SocketUser=@USER@', 'SocketMode=0600'):
            self.assertIn(line, door)
        installer = (ROOT / 'deploy/install-cardfans.sh').read_text(encoding='utf-8')
        self.assertIn('install -o root -g root -m 0644 "$RGB_SETUP_DIR/rgb_cardfans.py" "$RGB_LIB/rgb_cardfans.py"', installer)
        self.assertIn('install -o root -g root -m 0644 /dev/stdin "$RGB_UNITS/rgb-cardfans.socket"', installer)
        self.assertNotIn('> "$RGB_UNITS', installer)                # never a redirect: it would write through a link
        self.assertIn('/gpu_od/fan_ctrl/fan_minimum_pwm', installer)

    def test_the_unit_the_installer_would_write_opens_only_fan_floors(self):
        """--print-unit needs no root and changes nothing: whatever cards this machine
        has (none, on a machine without such a card), each line it adds is one card's
        fan floor, handed over under a name that begins with card-."""
        out = subprocess.run(['bash', str(ROOT / 'deploy/install-cardfans.sh'), '--print-unit'],
                             capture_output=True, text=True, timeout=30, check=True).stdout
        self.assertNotIn('@CARDS@\n', out)
        for line in (line for line in out.splitlines() if line.startswith('OpenFile=')):
            self.assertRegex(line, r'^OpenFile=/sys/bus/pci/devices/[0-9a-f]{4}\\x3a[0-9a-f]{2}\\x3a[0-9a-f]{2}\.[0-7]'
                                   r'/gpu_od/fan_ctrl/fan_minimum_pwm:card-[0-9a-f.-]+:graceful$')
        self.assertIn('DynamicUser=yes', out)


class Kept:
    """Cards that keep what they were asked, for a test to read."""

    def __init__(self):
        self.asked = []

    def blow(self):
        self.asked.append('blow')

    def rest(self):
        self.asked.append('rest')


@unittest.skipUnless(LINUX, "the graphics cards' fan helper is for Linux")
class AppSideTests(unittest.TestCase):
    def test_a_message_is_what_the_helper_reads(self):
        h = helper()
        self.assertEqual((cardfans.MESSAGE.format, cardfans.BLOW, cardfans.REST, cardfans.WAKE),
                         (h.MESSAGE.format, h.BLOW, h.REST, h.WAKE))
        self.assertEqual(cardfans.SOCKET, '/run/rgb-cardfans.sock')
        self.assertLess(cardfans.EVERY_S * S * 2, h.HOLD_NS)        # two may be lost before the cards let go
        left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
        self.addCleanup(left.close)
        self.addCleanup(right.close)
        cards = cardfans.Cards('unused')
        cards.sock = mock.Mock(sendto=lambda data, path: left.send(data))
        self.assertTrue(cards.blow() and cards.rest())
        now = cardfans.clock()
        self.assertEqual([h.asked(right.recv(64), now) for _ in range(2)], [h.BLOW, h.REST])

    def test_without_the_helper_nothing_is_sent_and_nothing_breaks(self):
        import tempfile
        folder = tempfile.TemporaryDirectory()                      # a door that is not there, in a folder of the test's own
        self.addCleanup(folder.cleanup)
        cards = cardfans.Cards(os.path.join(folder.name, 'rgb-cardfans.sock'))
        self.assertFalse(cards.blow() or cards.rest() or cards.ready())
        cards.sock.close()
        none = cardfans.NoCards()
        self.assertFalse(none.blow() or none.rest() or none.ready())

    def test_the_worker_blows_once_a_second_while_tornado_mode_does_and_rests_after(self):
        state, cards, stop = State(None), Kept(), threading.Event()
        now = [0.0]
        looks = iter([None] * 3 + ['on'] + [None] * 24 + ['off'] + [None] * 5 + ['on'] + [None] * 4 + ['stop'])

        def wait(seconds):                                          # each look, the test's clock moves on by it
            now[0] += seconds
            what = next(looks)
            if what in ('on', 'off'):
                state.blow(what == 'on')
            elif what == 'stop':
                stop.set()
        stop.wait = wait
        cardfans.run(stop, state, cards, stopwatch=lambda: now[0])
        self.assertEqual(cards.asked, ['blow'] * 3 + ['rest'] + ['blow'] + ['rest'])     # 2.5 s of it; then again; rest on the way out


if __name__ == '__main__':
    unittest.main()

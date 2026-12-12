"""orchestratorgb/devices/ram.py writes to a board's memory bus: the one part of the project that could harm
a stranger's PC. What holds (its own checks, before anything is opened):

- no bus's device file is opened and not one ioctl goes out unless this PC's own config says
  its sticks are the kind the file speaks to, and what the kernel says does not take that
  permission away (GateTests);
- with the config naming the sticks, the worker runs from its start to its stop over a
  made-up bus: after a cold start and after a warm one, with one stick moved and one not,
  through a bus that fails, and with nothing there (WorkerTests);
- the sticks follow the main brightness: sent darker colours as it goes down, black at
  nothing, a turn of the dial painted at the worker's next tick (BrightnessTests);
- every write, the move at 0x77 among them, goes to the config's two places or to 0x77 and
  nowhere else (PlacesTests);
- what the config may say of the sticks (PartTests), what is read of the kernel
  (KernelTests), what `python3 -m orchestratorgb.devices.ram` says (CommandTests);
- the controller's own name can be read, by a function nothing calls (NameTests).

No test here opens a real bus. ram.py's `os` and `fcntl` are stand-ins in every one of them
(Bus), and what it reads of the kernel is a made-up /sys in a temporary folder. Where a test
is about nothing being touched, or runs the worker or the command whole, WATCH, an audit hook
of this file's own, keeps Python's own account of every device file opened, every ioctl made
and every program started meanwhile: a gate that let something through by another way than
`os` and `fcntl` would be seen there.
"""
import contextlib
import errno
import io
import itertools
import json
import os
from pathlib import Path
import random
import re
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from orchestratorgb.pc import config
from orchestratorgb.devices import ram
from orchestratorgb.map import kinds
from orchestratorgb.engine.state import State
from orchestratorgb.engine.telemetry import Telemetry
from tests.sample import CONFIG_RAM, RAM

ROOT = Path(__file__).resolve().parents[1]
BUS_NAME = 'SMBus PIIX4 adapter port 0 at 0b00'         # as a real PC's kernel names its memory bus
PARK, NEAR, FAR = 0x77, 0x73, 0x74
READ, WRITE = ram.SMBUS_READ, ram.SMBUS_WRITE


class Watch:
    """Python's own account of what a test did to the PC: every device file opened, every
    ioctl made and every program started, by whatever way (the interpreter's audit events)."""
    STARTS = ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn', 'os.spawn', 'os.fork', 'os.forkpty')

    def __init__(self):
        self.seen = None

    def __call__(self, event, args):
        if self.seen is None:
            return
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = os.fsdecode(args[0])
            if path.startswith('/dev/') and not path.startswith('/dev/shm/'):
                self.seen.append((event, path))
        elif event == 'fcntl.ioctl' or event in self.STARTS:
            self.seen.append((event, *map(repr, args)))

    @contextlib.contextmanager
    def watching(self):
        self.seen = seen = []
        try:
            yield seen
        finally:
            self.seen = None


WATCH = Watch()
sys.addaudithook(WATCH)


class Clock:
    """The time as a worker under test sees it: it passes only while the worker sleeps or
    waits, so nothing here waits on the real one. `at`: (the moment, what happens then), each
    done once, the earliest first."""

    def __init__(self):
        self.now, self.at = 1000.0, []
        self.time = SimpleNamespace(sleep=self.sleep, monotonic=lambda: self.now)

    def sleep(self, seconds):
        self.now += seconds
        for due in sorted((entry for entry in self.at if entry[0] <= self.now), key=lambda entry: entry[0]):
            self.at.remove(due)
            due[1]()


class Stop:
    """The worker's stop, set at a moment of the made-up clock."""

    def __init__(self, clock, after):
        self.clock, self.at = clock, clock.now + after

    def __bool__(self):
        return self.clock.now >= self.at

    def wait(self, timeout=None):
        left = max(0.0, self.at - self.clock.now)
        self.clock.sleep(left if timeout is None else min(timeout, left))
        return bool(self)


class Stick:
    """One stick's light controller as ram.py's map has it. A word on command 0 points at a
    register, its high byte first on the wire; a byte on command 1 writes the register
    pointed at; a byte read on command 0x81 reads it. Told a slot's number at 0x80F8 and
    then a place at 0x80F9, the controller in that slot moves there. It wakes at 0x77."""

    def __init__(self, slot, place=PARK, name=b'MADE-UP STICK 01'):
        self.slot, self.place = slot, place
        self.pointer, self.told, self.registers, self.taken = None, None, dict(enumerate(name, ram.NAME)), []

    def write(self, command, size, value):
        self.taken.append((command, size, value))
        if (command, size) == (0x00, ram.SMBUS_WORD_DATA):
            self.pointer = (value & 0xFF) << 8 | value >> 8
        elif (command, size) == (0x01, ram.SMBUS_BYTE_DATA):
            if self.pointer == ram.ENEDirect.SLOT_INDEX:
                self.told = value
            elif self.pointer == ram.ENEDirect.I2C_ADDRESS:
                if self.told == self.slot:
                    self.place = value >> 1
            else:
                self.registers[self.pointer] = value
        else:
            raise AssertionError(f'a write no stick was ever sent: command {command:#04x}, size {size}')

    def read(self, command, size):
        if size == ram.SMBUS_BYTE:
            return 0
        if (command, size) == (ram.READ_COMMAND, ram.SMBUS_BYTE_DATA):
            return self.registers.get(self.pointer, 0)
        raise AssertionError(f'a read no stick was ever sent: command {command:#04x}, size {size}')

    def lights(self):
        """Its five lights as last written: (red, green, blue) each, None where never written."""
        at = ram.ENEDirect.COLORS
        return [(self.registers.get(at + 3 * i), self.registers.get(at + 3 * i + 2), self.registers.get(at + 3 * i + 1))
                for i in range(ram.RAM_LEDS_PER)]


class Stranger:
    """Something else on a memory bus (another maker's light controller, a bus switch, a
    stick's own data): it answers where it sits, and keeps every write it is sent."""

    def __init__(self, place):
        self.place, self.taken = place, []

    def write(self, command, size, value):
        self.taken.append((command, size, value))

    def read(self, command, size):
        return 0


class Bus:
    """A made-up memory bus and its device file: what answers at each place, and every call a
    program makes on it, in order, each with the made-up clock's time. It is `os` (open,
    close) and `fcntl` (ioctl) to the file under test."""

    def __init__(self, things, clock=None, number=0, fails=()):
        self.things, self.clock, self.path = list(things), clock or Clock(), f'/dev/i2c-{number}'
        self.fails = set(fails)                 # the transfers, counted from 1, at which the bus fails once
        self.record, self.files, self.last, self.transfers = [], {}, 40, 0

    def note(self, *what):
        self.record.append((round(self.clock.now, 6), *what))

    def open(self, path, flags, *more):
        self.note('open', path, flags, *more)
        if path != self.path:
            raise FileNotFoundError(errno.ENOENT, 'no such file on the made-up PC', path)
        self.last += 1
        self.files[self.last] = None
        return self.last

    def close(self, fd):
        self.note('close', fd)
        if fd not in self.files:
            raise OSError(errno.EBADF, 'not an open file of the made-up bus')
        del self.files[fd]

    def ioctl(self, fd, request, arg=0, *more):
        if request == ram.I2C_SLAVE:
            self.note('place', fd, arg)
            self.files[fd] = arg
            return 0
        if request != ram.I2C_SMBUS:
            raise AssertionError(f'an ioctl the file was never seen to make: {request:#06x}')
        place, data = self.files[fd], arg.data.contents
        value = None if arg.read_write == READ else data.word if arg.size == ram.SMBUS_WORD_DATA else data.byte
        self.note('transfer', fd, place, arg.read_write, arg.command, arg.size, value)
        self.transfers += 1
        if self.transfers in self.fails:
            raise OSError(errno.EIO, 'the made-up bus failed once')
        there = [thing for thing in self.things if thing.place == place]
        if not there:
            raise OSError(errno.ENXIO, 'nothing answers there')
        if arg.read_write == READ:
            answers = [thing.read(arg.command, arg.size) for thing in there]
            data.byte = answers[0] if len(set(answers)) == 1 else 0xFF      # two that differ: no clean answer
        else:
            for thing in there:
                thing.write(arg.command, arg.size, value)
        return 0

    def places(self):
        """Every place a file was pointed at."""
        return {entry[3] for entry in self.record if entry[1] == 'place'}

    def writes(self):
        """(place, command, size, value) of every write sent."""
        return [entry[3:4] + entry[5:] for entry in self.record if entry[1] == 'transfer' and entry[4] == WRITE]


class Os:
    """`os` as the file under test has it: open and close are the made-up bus's, whatever
    path is asked for; the rest is the real one's."""

    def __init__(self, bus):
        self.open, self.close = bus.open, bus.close

    def __getattr__(self, name):
        return getattr(os, name)


def make_sys(root, buses=((0, BUS_NAME, 'piix4_smbus'),), board=RAM['board'], kernel=((0, 0x18, 'jc42'), (0, 0x50, 'ee1004'))):
    """A made-up /sys under `root`, laid out as a real PC's is: each bus under the device
    it is part of, with that device's driver, the kernel's own devices on a bus beside its
    name, and the board's name. buses: (number, name, driver or None); kernel: (bus, place,
    name, or None for a device whose name cannot be read)."""
    root = Path(root)
    (root / 'bus/i2c/devices').mkdir(parents=True)
    for at, (number, name, driver) in enumerate(buses):
        owner = root / f'devices/pci0000:00/0000:00:14.{at}'
        (owner / f'i2c-{number}').mkdir(parents=True)
        (owner / f'i2c-{number}/name').write_text(name + '\n')
        (root / f'bus/i2c/devices/i2c-{number}').symlink_to(owner / f'i2c-{number}')
        if driver is not None:
            (root / f'bus/pci/drivers/{driver}').mkdir(parents=True, exist_ok=True)
            (owner / 'driver').symlink_to(root / f'bus/pci/drivers/{driver}')
    for number, place, name in kernel:
        device = (root / f'bus/i2c/devices/i2c-{number}').resolve() / f'{number}-{place:04x}'
        device.mkdir()
        if name is not None:
            (device / 'name').write_text(name + '\n')
        (root / f'bus/i2c/devices/{number}-{place:04x}').symlink_to(device)
    if board is not None:
        (root / 'class/dmi/id').mkdir(parents=True)
        (root / 'class/dmi/id/board_name').write_text(board + '\n')
    return str(root)


def parked():
    """Two lit sticks after a cold start, both answering at 0x77: in the second and the fourth
    of the eight slots the move goes through. Which numbers real sticks answer to is not
    known here: these two are the made-up PC's own."""
    return [Stick(1), Stick(3)]


def moved():
    """The same two after a warm start: where the last run left them, as on a real PC."""
    return [Stick(1, NEAR), Stick(3, FAR)]


class MadeUpPC(unittest.TestCase):
    """A PC of the test's own: a folder for its config, a /sys, and ram.py's own names for
    the bus put on a made-up one for as long as something runs (on)."""

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.own = self.folder / 'own'
        self.own.mkdir(mode=0o700)
        self.addCleanup(config.use, None)
        self.sys = None

    def config(self, text=None, part=CONFIG_RAM, mode=0o600, folder=0o700):
        """Write the PC's config.json: `text` as it is, or a file whose `ram` part is `part`."""
        path = self.own / 'config.json'
        os.chmod(self.own, 0o700)
        path.write_text(json.dumps({'ram': part}) if text is None else text)
        os.chmod(path, mode)
        os.chmod(self.own, folder)
        self.addCleanup(os.chmod, self.own, 0o700)
        config.use(self.own)

    def kernel(self, **said):
        self.sys = make_sys(Path(tempfile.mkdtemp(dir=self.folder)) / 'sys', **said)
        return self.sys

    @contextlib.contextmanager
    def on(self, bus, seed=20261202):
        """ram.py on the made-up bus, clock and /sys."""
        with patch.object(ram, 'SYS', self.sys or self.kernel()), patch.object(ram, 'os', Os(bus)), \
                patch.object(ram, 'fcntl', bus), patch.object(ram, 'time', bus.clock.time), \
                patch.object(ram, 'rng', random.Random(seed)):
            yield

    def work(self, bus, seconds, changes=(), **how):
        """The worker from its start to its stop `seconds` later: (what it printed, what it
        reported of the two sticks). changes: (seconds after the start, a theme chosen then)."""
        state, telemetry, said = State(None), Telemetry(), io.StringIO()
        state.controls({'scene': 'ember'})
        stop = Stop(bus.clock, seconds)
        for after, scene in changes:
            bus.clock.at.append((bus.clock.now + after, lambda scene=scene: state.controls({'scene': scene})))
        with self.on(bus, **how), contextlib.redirect_stdout(said):
            ram.run(stop, state, telemetry)
        self.assertTrue(stop, 'the worker came back before its stop')
        outputs = telemetry.outputs()
        return said.getvalue().splitlines(), [outputs.get(f'ram-{dev}') for dev in (0, 1)]


WRONG_PARTS = (
    True, 2, 'trident-z-rgb-ddr4', [], {}, ['0x73', '0x74'],
    {'kind': 'trident-z-rgb-ddr4'},                                                      # no board, no places
    {'kind': 'trident-z-rgb-ddr4', 'addresses': ['0x73', '0x74']},                       # no board
    {'board': RAM['board'], 'addresses': ['0x73', '0x74']},                              # no kind
    {**CONFIG_RAM, 'bus': 0},                                                            # a word nobody knows
    {**CONFIG_RAM, 'kind': 'trident-z5-rgb'}, {**CONFIG_RAM, 'kind': 'ene'},             # kinds not on the shelf
    {**CONFIG_RAM, 'kind': ['trident-z-rgb-ddr4']}, {**CONFIG_RAM, 'kind': True},
    {**CONFIG_RAM, 'board': ''}, {**CONFIG_RAM, 'board': ' ' + RAM['board']}, {**CONFIG_RAM, 'board': 'A\nB'},
    {**CONFIG_RAM, 'board': 7}, {**CONFIG_RAM, 'board': 'x' * 300}, {**CONFIG_RAM, 'board': None},
    {**CONFIG_RAM, 'addresses': '0x73 0x74'}, {**CONFIG_RAM, 'addresses': [0x73, 0x74]},  # numbers, not words
    {**CONFIG_RAM, 'addresses': ['0x73']}, {**CONFIG_RAM, 'addresses': ['0x72', '0x73', '0x74']},
    {**CONFIG_RAM, 'addresses': ['0x73', '0x73']},                                       # the same place twice
    {**CONFIG_RAM, 'addresses': ['0x73', '0x77']},                                       # the place they all wake at
    {**CONFIG_RAM, 'addresses': ['0x50', '0x51']},                                       # two sticks' own data
    {**CONFIG_RAM, 'addresses': ['0x36', '0x37']}, {**CONFIG_RAM, 'addresses': ['0x18', '0x19']},
    {**CONFIG_RAM, 'addresses': ['0x73', '0x78']}, {**CONFIG_RAM, 'addresses': ['73', '74']},
    {**CONFIG_RAM, 'addresses': ['0x073', '0x074']}, {**CONFIG_RAM, 'addresses': ['0x73', ' 0x74']},
    {**CONFIG_RAM, 'addresses': ['115', '116']}, {**CONFIG_RAM, 'addresses': {'near': '0x73', 'far': '0x74'}},
    {**CONFIG_RAM, 'addresses': ['0x73', None]},
)


class PartTests(unittest.TestCase):
    """What a config may say of the sticks (config.py, `ram`)."""

    def test_nothing_said_is_no_word(self):
        self.assertEqual(config.check({})[0]['ram'], None)
        for no in (None, False):
            said, faults = config.check({'ram': no})
            self.assertEqual((said['ram'], faults), (None, []))

    def test_the_made_up_pcs_word_is_read(self):
        said, faults = config.check({'ram': CONFIG_RAM})
        self.assertEqual((said['ram'], faults), (RAM, []))

    def test_any_two_places_a_stick_may_stand_at_are_taken_the_near_sticks_first(self):
        may = kinds.STICKS[ram.KIND].places
        for near, far in itertools.permutations(may, 2):
            said, faults = config.check({'ram': {**CONFIG_RAM, 'addresses': [f'{near:#04x}', f'0x{far:02X}']}})
            self.assertEqual((said['ram']['addresses'], faults), ((near, far), []))

    def test_a_wrong_part_is_said_in_words_and_is_no_word(self):
        for wrong in WRONG_PARTS:
            said, faults = config.check({'ram': wrong})
            self.assertIsNone(said['ram'], wrong)
            self.assertEqual(len(faults), 1, wrong)
            self.assertTrue(faults[0].startswith('ram: '), faults)
            self.assertTrue(faults[0].endswith('nothing is written to the memory bus'), faults)

    def test_a_kind_that_is_not_on_the_shelf_is_told_the_shelf(self):
        _, faults = config.check({'ram': {**CONFIG_RAM, 'kind': 'trident-z5-rgb'}})
        self.assertIn('trident-z-rgb-ddr4', faults[0])

    def test_the_shelf_keeps_clear_of_everything_else_a_memory_bus_carries(self):
        self.assertEqual(set(kinds.STICKS), {ram.KIND})
        for stick in kinds.STICKS.values():
            self.assertNotIn(ram.ENEDirect.PARK, stick.places)
            for place in stick.places:
                self.assertTrue(0x70 <= place <= 0x76, hex(place))

    def test_windows_has_no_such_part(self):
        with patch.object(config.os, 'name', 'nt'):
            said, faults = config.check({'ram': CONFIG_RAM})
            self.assertEqual((said['ram'], len(faults)), (None, 1))
            self.assertEqual(config.check({'ram': None}), config.check({}))


class PartFileTests(MadeUpPC):
    def test_the_word_is_taken_only_from_a_file_and_a_folder_nobody_else_may_write(self):
        self.config()
        self.assertEqual(config.read(self.own), ({**config.check({})[0], 'ram': RAM}, []))
        for mode, folder in ((0o606, 0o700), (0o602, 0o700), (0o600, 0o707), (0o600, 0o777)):
            self.config(mode=mode, folder=folder)
            said, faults = config.read(self.own)
            self.assertIsNone(said['ram'], (oct(mode), oct(folder)))
            self.assertEqual(len(faults), 1)
            self.assertTrue(faults[0].startswith('ram: '), faults)
        self.config()
        mine = os.getuid()
        with patch.object(config.os, 'getuid', lambda: mine + 1):                   # another user's file
            self.assertIsNone(config.read(self.own)[0]['ram'])

    def test_the_command_shows_the_part_and_judges_it(self):
        with patch.object(config.pair, 'state_dir', lambda: self.own):
            config.use(None)
            lines = []
            self.assertEqual(config.main([], lines.append), 0)
            self.assertIn('ram: no word: nothing is written to the memory bus', lines)
            self.config()
            config.use(None)
            lines.clear()
            self.assertEqual(config.main([], lines.append), 0)
            self.assertIn(f"ram: G.Skill Trident Z RGB (DDR4), in the board {RAM['board']}, at 0x73 and 0x74", lines)
            self.assertEqual(config.main(['check'], lines.append), 0)
            self.config(part={**CONFIG_RAM, 'addresses': ['0x50', '0x51']})
            config.use(None)
            lines.clear()
            self.assertEqual(config.main(['check'], lines.append), 1)
            self.assertTrue(lines[0].startswith('ram: "addresses" '), lines)
            self.assertIn('1 wrong', lines[-1])


class KernelTests(MadeUpPC):
    """What is read of the kernel, with no bus touched."""

    def reading(self, **said):
        return patch.object(ram, 'SYS', self.kernel(**said))

    def test_the_bus_is_found_by_its_name_whatever_its_number(self):
        for number in (0, 3, 12):
            with self.reading(buses=((7, 'AMDGPU DM i2c hw bus 0', 'amdgpu'), (number, BUS_NAME, 'piix4_smbus'),
                                     (number + 1, 'SMBus PIIX4 adapter port 2 at 0b00', 'piix4_smbus')), kernel=()):
                self.assertEqual(ram.find_bus(), number)
                self.assertEqual(ram.bus_driver(number), 'piix4_smbus')
                self.assertEqual(ram.bus_driver(7), 'amdgpu')

    def test_no_bus_of_that_name_is_an_error_the_worker_looks_again_after(self):
        with self.reading(buses=((0, 'SMBus I801 adapter at efa0', 'i801_smbus'),), kernel=()):
            with self.assertRaises(OSError):
                ram.find_bus()

    def test_two_buses_of_that_name_are_refused(self):
        with self.reading(buses=((0, BUS_NAME, 'piix4_smbus'), (4, BUS_NAME, 'piix4_smbus')), kernel=()):
            with self.assertRaises(ram.Refused) as refused:
                ram.find_bus()
            self.assertIn('i2c-0, i2c-4', str(refused.exception))

    def test_a_bus_with_no_driver_named_has_none(self):
        with self.reading(buses=((0, BUS_NAME, None),), kernel=()):
            self.assertIsNone(ram.bus_driver(0))

    def test_the_kernels_own_devices_on_a_bus_are_read_from_their_names(self):
        with self.reading(buses=((1, BUS_NAME, 'piix4_smbus'), (10, 'another', 'amdgpu')),
                          kernel=((1, 0x18, 'jc42'), (1, 0x50, 'ee1004'), (1, 0x77, 'pca9548'), (10, 0x73, 'other'))):
            self.assertEqual(ram.kernel_devices(1), {0x18: 'jc42', 0x50: 'ee1004', 0x77: 'pca9548'})
            self.assertEqual(ram.kernel_devices(10), {0x73: 'other'})
            self.assertEqual(ram.kernel_devices(0), {})

    def test_a_device_of_the_kernels_whose_name_cannot_be_read_is_there_all_the_same(self):
        with self.reading(kernel=((0, 0x50, 'ee1004'), (0, 0x77, None))):
            self.assertEqual(ram.kernel_devices(0), {0x50: 'ee1004', 0x77: 'its name cannot be read'})

    def test_the_board_is_the_name_the_pc_gives_it_or_none(self):
        with self.reading(board='X99 SOMETHING'):
            self.assertEqual(ram.board(), 'X99 SOMETHING')
        with self.reading(board=None):
            self.assertIsNone(ram.board())

    def test_a_board_name_that_is_no_text_is_another_board_and_stops_no_worker(self):
        self.config()
        with self.reading():
            Path(ram.SYS, 'class/dmi/id/board_name').write_bytes(b'\xff\xfe ' + RAM['board'].encode() + b'\n')
            self.assertIsInstance(ram.board(), str)
            with self.assertRaises(ram.Refused):
                ram.allowed()

    def test_with_the_word_and_nothing_against_it_the_two_places_of_the_named_bus_are_allowed(self):
        self.config()
        with self.reading(buses=((5, BUS_NAME, 'piix4_smbus'),), kernel=((5, 0x50, 'ee1004'),)):
            self.assertEqual(ram.allowed(), (5, (NEAR, FAR)))


class GateTests(MadeUpPC):
    """Without the word, or with the kernel against it, the bus is not opened and nothing is
    sent: whatever sits at the places the file would write to is left alone."""

    def refused(self, why):
        """The worker over a bus with strangers at every place it would write to: it touches
        nothing, says once why, reports both sticks as not there and waits for its stop."""
        strangers = [Stranger(place) for place in (PARK, NEAR, FAR)]
        bus = Bus(strangers)
        began = bus.clock.now
        with WATCH.watching() as seen:
            said, sticks = self.work(bus, 20)
            with self.on(bus), self.assertRaises(ram.Refused):
                ram.ENEDirect()
        self.assertEqual(bus.record, [], why)
        self.assertEqual([stranger.taken for stranger in strangers], [[], [], []], why)
        self.assertEqual(seen, [], why)
        self.assertEqual(bus.clock.now, began + 20, why)
        left = [line for line in said if line.startswith("the RAM's lights are left alone: ")]
        self.assertEqual(len(left), 1, (why, said))
        self.assertEqual([line for line in said if not line.startswith('config: ')], left, why)
        for stick in sticks:
            self.assertEqual(stick['status'], 'unavailable', why)
            self.assertEqual(left[0], f"the RAM's lights are left alone: {stick['reason']}", why)
            self.assertIsNone(stick['rendered_colors'])
        return left[0]

    def test_the_test_would_see_a_write(self):
        self.config()
        bus = Bus(parked())
        with WATCH.watching() as seen:
            self.work(bus, 5)
        self.assertEqual(seen, [])                      # nothing real, with the word either
        self.assertIn(PARK, bus.places())
        self.assertGreater(len(bus.writes()), 50)
        import fcntl                                    # and the watch sees the real thing when it happens
        with WATCH.watching() as seen:
            fd = os.open('/dev/null', os.O_RDONLY)
            with contextlib.suppress(OSError):
                fcntl.ioctl(fd, 0x5401)                 # "are you a terminal?": no
            os.close(fd)
        self.assertEqual([entry[:2] for entry in seen], [('open', '/dev/null'), ('fcntl.ioctl', str(fd))])

    def test_a_pc_with_no_config_file(self):
        config.use(self.own)
        self.assertIn('does not say that its memory sticks', self.refused('no file'))

    def test_a_config_that_says_nothing_of_the_sticks(self):
        for text in ('{}', '{"parts": ["trident-z-rgb-ddr4"]}', '{"ram": null}', '{"ram": false}', 'not JSON at all', ''):
            self.config(text=text)
            self.refused(text)

    def test_each_wrong_word(self):
        for wrong in WRONG_PARTS:
            self.config(part=wrong)
            self.refused(wrong)

    def test_the_right_word_in_a_file_or_a_folder_others_may_write(self):
        for mode, folder in ((0o606, 0o700), (0o666, 0o700), (0o600, 0o777), (0o600, 0o707)):
            self.config(mode=mode, folder=folder)
            self.refused((oct(mode), oct(folder)))

    def test_the_right_word_said_for_another_board(self):
        self.config()
        self.kernel(board='ANOTHER BOARD')
        why = self.refused('another board')
        self.assertIn(json.dumps(RAM['board']), why)
        self.assertIn('"ANOTHER BOARD"', why)

    def test_the_right_word_on_a_pc_that_does_not_name_its_board(self):
        self.config()
        self.kernel(board=None)
        self.assertIn('does not name its board', self.refused('no board name'))

    def test_the_right_word_and_a_bus_that_is_not_its_drivers(self):
        self.config()
        for driver in ('i801_smbus', None):
            self.kernel(buses=((0, BUS_NAME, driver),))
            self.assertIn('piix4_smbus', self.refused(driver))

    def test_the_right_word_and_two_buses_of_the_name(self):
        self.config()
        self.kernel(buses=((0, BUS_NAME, 'piix4_smbus'), (1, BUS_NAME, 'piix4_smbus')), kernel=())
        self.refused('two buses')

    def test_the_right_word_and_a_device_of_the_kernels_own_at_a_place_it_would_write_to(self):
        self.config()
        for place in (PARK, NEAR, FAR):
            for name in ('pca9548', None):                          # None: one whose name cannot be read
                self.kernel(kernel=((0, 0x50, 'ee1004'), (0, place, name)))
                self.assertIn(f'{place:#04x}', self.refused((hex(place), name)))

    def test_a_kind_this_file_does_not_speak_to(self):
        other = {**RAM, 'kind': 'a kind of another file'}
        with patch.object(ram.config, 'get', lambda: {'ram': other}):
            self.assertIn('does not speak to', self.refused('another kind'))

    def test_a_stand_in_for_the_sticks_is_made_no_sooner_than_the_sticks_would_be_written(self):
        """The worker asks for the word itself, before it makes its client: the checks' stand-in
        for the sticks (tools/verify/fakes.py) is not lit on a made-up PC that has not said it."""
        made = []
        config.use(self.own)
        with patch.object(ram, 'ENEDirect', lambda: made.append('a stand-in')):
            said, sticks = self.work(Bus([]), 10)
        self.assertEqual(made, [])
        self.assertEqual(len(said), 1)
        self.assertEqual([stick['status'] for stick in sticks], ['unavailable'] * 2)

    def test_the_right_word_and_no_bus_of_the_name_opens_nothing_and_looks_again(self):
        self.config()
        self.kernel(buses=((0, 'SMBus I801 adapter at efa0', 'i801_smbus'),), kernel=())
        bus = Bus([Stranger(place) for place in (PARK, NEAR, FAR)])
        with WATCH.watching() as seen:
            said, sticks = self.work(bus, 20)
        self.assertEqual((bus.record, seen), ([], []))
        self.assertEqual(said[:4], ['i2c error (PIIX4 SMBus port 0 not found) — retrying in 5s'] * 4)
        self.assertEqual([stick['status'] for stick in sticks], ['unavailable'] * 2)

    def test_a_word_taken_away_while_the_worker_runs_ends_its_writes_at_the_next_opening(self):
        self.config()
        bus = Bus(moved(), fails=(400,))
        bus.clock.at.append((bus.clock.now + 1, lambda: self.config(text='{}')))
        said, sticks = self.work(bus, 60)
        self.assertEqual(sum(entry[1] == 'transfer' for entry in bus.record), 400)
        self.assertEqual(bus.files, {})                             # and every file it had opened is closed
        self.assertEqual(said[-1][:33], "the RAM's lights are left alone: ")
        self.assertEqual([stick['status'] for stick in sticks], ['unavailable'] * 2)

    def test_a_word_taken_away_while_the_worker_runs_leaves_the_sticks_as_they_stand_at_the_stop(self):
        """The worker's last act is to open the bus once more and put the standing colours
        back: that opening asks too."""
        self.config()
        bus = Bus(moved())
        began = bus.clock.now
        bus.clock.at.append((began + 1, lambda: self.config(text='{}')))
        said, sticks = self.work(bus, 30)
        self.assertEqual({entry[0] for entry in bus.record if entry[1] == 'open'}, {began})    # no opening at the stop
        self.assertEqual(bus.files, {})
        self.assertEqual(said[-1][:45], 'stopped — the sticks are left as they stand: ')


class WorkerTests(MadeUpPC):
    """Sticks the config names, from the worker's start to its stop over a made-up bus, with
    the test's own dice and clock: what the worker says, and where it writes."""

    def worked(self, sticks, seconds=45, changes=((9.05, 'firefly'), (21.0, 'beads')), fails=(), **how):
        self.config()                                               # the config's word: its two places
        bus = Bus(sticks(), fails=fails)
        with WATCH.watching() as seen:
            said, _ = self.work(bus, seconds, changes, **how)
        self.assertEqual(seen, [])
        self.assertEqual(bus.files, {}, 'a file of the bus was left open')
        return bus, said

    def test_after_a_cold_start_with_both_sticks_parked(self):
        bus, said = self.worked(parked)
        self.assertEqual(said[:3], ['remapped parked ENE (slot 1) to 0x73', 'remapped parked ENE (slot 3) to 0x74',
                                    'standing colors on — passes begin'])
        self.assertEqual(said[-1], 'stopped — standing colors restored')
        self.assertEqual([thing.place for thing in bus.things], [NEAR, FAR])
        self.assertEqual(bus.places(), {PARK, NEAR, FAR})
        self.assertGreater(len(bus.record), 2000)
        self.assertEqual(bus.record[0][1:], ('open', '/dev/i2c-0', os.O_RDWR))
        for stick in bus.things:
            self.assertNotIn(None, [part for light in stick.lights() for part in light])

    def test_after_a_warm_start_with_both_sticks_already_moved(self):
        bus, said = self.worked(moved)
        self.assertEqual(said[0], 'standing colors on — passes begin')
        self.assertEqual(bus.places(), {NEAR, FAR})                 # nothing is sent to the place they wake at
        self.assertGreater(len(bus.record), 2000)

    def test_through_a_bus_that_fails_twice(self):
        for sticks in (parked, moved):
            bus, said = self.worked(sticks, fails=(150, 900), seed=7)
            self.assertEqual(sum(line.startswith('i2c error (') for line in said), 2)
            self.assertEqual(said[-1], 'stopped — standing colors restored')

    def test_with_one_stick_moved_and_one_still_parked(self):
        bus, said = self.worked(lambda: [Stick(1, NEAR), Stick(3)])
        self.assertEqual(said[0], 'remapped parked ENE (slot 3) to 0x74')

    def test_with_nothing_there_at_all(self):
        bus, said = self.worked(lambda: [], seconds=12)
        self.assertEqual(said[0], 'i2c error (no ENE controllers found (neither mapped nor parked)) — retrying in 5s')
        self.assertEqual(bus.writes(), [])


def playing(level):
    """What the engine says it plays (telemetry.playing) with every light at the brightness
    `level`: the theme, when it was chosen, that brightness, Time Warp's choice, the blades'
    way, the picture the fans are held on."""
    return ('beads', 0.0, level, None, 0, None)


GRID = [[(0, 168, 255)] * ram.RAM_LEDS_PER, [(38, 56, 255)] * ram.RAM_LEDS_PER]     # the two sticks, each in one colour
BLACK = [[(0, 0, 0)] * ram.RAM_LEDS_PER] * 2


class BrightnessTests(MadeUpPC):
    """The main brightness on the sticks: they are sent their colours dimmed by the brightness
    the engine says every light is at, black at nothing, over whatever is set for a stick
    itself, and a turn of the dial is painted at the worker's next tick, while the sticks
    trade as well."""

    def lit(self):
        """(a RamOutput over two moved sticks on a made-up bus, the bus, the state and the
        telemetry it reads)."""
        self.config()
        bus, state, telemetry = Bus(moved()), State(None), Telemetry()
        self.enterContext(self.on(bus))
        out = ram.RamOutput(ram.ENEDirect(), state, telemetry)
        self.addCleanup(out.close)
        return out, bus, state, telemetry

    @staticmethod
    def shown(bus):
        """The two sticks' lights as their registers hold them."""
        return [stick.lights() for stick in bus.things]

    def test_the_sticks_are_dimmed_by_the_brightness_the_engine_says_it_plays(self):
        out, bus, state, telemetry = self.lit()
        telemetry.playing = playing(1.0)
        ram.paint(out, GRID)
        self.assertEqual(self.shown(bus), GRID)
        self.assertFalse(out.due(), 'standing: nothing to paint')
        telemetry.playing = playing(0.5)
        self.assertTrue(out.due(), 'a turn of the dial is painted at the next tick')
        ram.paint(out, GRID)
        half = [[(0, 84, 127)] * ram.RAM_LEDS_PER, [(19, 28, 127)] * ram.RAM_LEDS_PER]
        self.assertEqual(self.shown(bus), half)
        self.assertFalse(out.due())
        self.assertEqual([telemetry.outputs()[f'ram-{dev}']['rendered_colors'] for dev in (0, 1)],
                         [[list(light) for light in stick] for stick in half], 'and reported as they are sent')

    def test_at_nothing_every_light_is_black_and_full_brings_them_back(self):
        out, bus, state, telemetry = self.lit()
        telemetry.playing = playing(0.0)
        ram.paint(out, GRID)
        self.assertEqual(self.shown(bus), BLACK)
        telemetry.playing = playing(1.0)
        self.assertTrue(out.due())
        ram.paint(out, GRID)
        self.assertEqual(self.shown(bus), GRID)

    def test_before_the_engines_first_frame_the_settings_own_brightness_holds(self):
        out, bus, state, telemetry = self.lit()
        self.assertIsNone(telemetry.playing)
        state.controls({'brightness_percent': 0})
        ram.paint(out, GRID)
        self.assertEqual(self.shown(bus), BLACK, 'a start at nothing lights no stick for a moment')

    def test_a_stick_set_through_the_api_is_dimmed_over_its_own_setting(self):
        out, bus, state, telemetry = self.lit()
        state.lighting({'ram-0': {'mode': 'solid', 'color': [200, 200, 40]},
                        'ram-1': {'mode': 'scene', 'brightness_percent': 50}})
        telemetry.playing = playing(0.5)
        ram.paint(out, GRID)
        self.assertEqual(self.shown(bus), [[(100, 100, 20)] * ram.RAM_LEDS_PER, [(9, 14, 63)] * ram.RAM_LEDS_PER])

    def worked(self, levels, looks, seconds=20):
        """The worker from its start to its stop over two moved sticks, the engine saying it
        plays every light at full and then as `levels` has it: ((seconds after the start, the
        brightness from then on), ...). What the sticks' lights held at each moment of `looks`."""
        self.config()
        bus, state, telemetry, seen = Bus(moved()), State(None), Telemetry(), []
        telemetry.playing = playing(1.0)
        for after, level in levels:
            bus.clock.at.append((bus.clock.now + after, lambda level=level: setattr(telemetry, 'playing', playing(level))))
        for after in looks:
            bus.clock.at.append((bus.clock.now + after, lambda: seen.append(self.shown(bus))))
        with self.on(bus), WATCH.watching() as touched, contextlib.redirect_stdout(io.StringIO()):
            ram.run(Stop(bus.clock, seconds), state, telemetry)
        self.assertEqual(touched, [])
        return seen

    def test_the_worker_follows_the_dial_within_a_quarter_of_a_second_while_the_sticks_trade(self):
        looks = (4.75, 5.25, 10.25, 15.25)
        full = self.worked((), looks)               # the same dice and the same clock: the same trades
        turned = self.worked(((5.0, 0.5), (10.0, 0.0), (15.0, 1.0)), looks)
        self.assertEqual(len(full), len(looks))
        self.assertNotIn(BLACK, full)
        self.assertEqual(turned[0], full[0], 'at full, as ever')
        self.assertEqual(turned[1], [[tuple(part // 2 for part in light) for light in stick] for stick in full[1]])
        self.assertEqual(turned[2], BLACK)
        self.assertEqual(turned[3], full[3], 'and back where the trade has got to')


class PlacesTests(MadeUpPC):
    """Every write goes to the config's two places, or to the place the sticks wake at, on
    the one bus the kernel names: the move too."""

    def lit(self, sticks, near, far, number=0):
        self.config(part={**CONFIG_RAM, 'addresses': [f'{near:#04x}', f'{far:#04x}']})
        self.kernel(buses=((number, BUS_NAME, 'piix4_smbus'),), kernel=())
        strangers = [Stranger(place) for place in range(0x08, 0x78) if place not in (PARK, near, far)]
        bus = Bus(sticks + strangers, number=number)
        with self.on(bus), contextlib.redirect_stdout(io.StringIO()):
            client = ram.ENEDirect()
            for dev, colour in ((0, (1, 2, 3)), (1, (4, 5, 6))):
                client.update_leds(dev, [colour] * ram.RAM_LEDS_PER)
            client.close()
        self.assertEqual([stranger.taken for stranger in strangers], [[]] * len(strangers))
        self.assertEqual({entry[2] for entry in bus.record if entry[1] == 'open'}, {f'/dev/i2c-{number}'})
        self.assertEqual(bus.files, {})
        return bus

    def test_parked_sticks_are_moved_to_the_configs_places_the_lower_slot_to_the_first(self):
        for near, far in itertools.permutations(kinds.STICKS[ram.KIND].places, 2):
            sticks = [Stick(0), Stick(2)]
            bus = self.lit(sticks, near, far, number=3)
            self.assertEqual([stick.place for stick in sticks], [near, far])
            self.assertEqual(bus.places(), {PARK, near, far})
            self.assertEqual([stick.lights() for stick in sticks], [[(1, 2, 3)] * 5, [(4, 5, 6)] * 5])

    def test_moved_sticks_are_written_where_the_config_says_and_the_shared_place_is_left_alone(self):
        for near, far in itertools.permutations(kinds.STICKS[ram.KIND].places, 2):
            sticks = [Stick(1, near), Stick(3, far)]
            bus = self.lit(sticks, near, far)
            self.assertEqual(bus.places(), {near, far})
            self.assertEqual([stick.lights() for stick in sticks], [[(1, 2, 3)] * 5, [(4, 5, 6)] * 5])

    def test_the_move_goes_slot_by_slot_through_the_two_registers(self):
        """Slot by slot from 0: the slot's number to 0x80F8, then the place, shifted up a bit,
        to 0x80F9, each a pointer and a byte, until both places answer."""
        bus = self.lit(parked(), NEAR, FAR)
        to_park = [write[1:] for write in bus.writes() if write[0] == PARK]

        def register(at, value):
            return [(0x00, ram.SMBUS_WORD_DATA, (at & 0xFF) << 8 | at >> 8), (0x01, ram.SMBUS_BYTE_DATA, value)]
        self.assertEqual(to_park, [*register(0x80F8, 0), *register(0x80F9, NEAR << 1), *register(0x80F8, 1), *register(0x80F9, NEAR << 1),
                                   *register(0x80F8, 2), *register(0x80F9, FAR << 1), *register(0x80F8, 3), *register(0x80F9, FAR << 1)])


class CommandTests(MadeUpPC):
    """python3 -m orchestratorgb.devices.ram: what the PC and its config say, and nothing touched."""

    def said(self):
        bus, lines = Bus([Stranger(place) for place in (PARK, NEAR, FAR)]), []
        with WATCH.watching() as seen, self.on(bus), contextlib.redirect_stdout(io.StringIO()):
            code = ram.main(lines.append)
        self.assertEqual((bus.record, seen), ([], []))
        self.assertEqual(lines[-1], 'This command opened no bus and wrote nothing.')
        return code, lines

    def test_with_the_word_it_says_where_the_app_writes(self):
        self.config()
        self.kernel(buses=((2, BUS_NAME, 'piix4_smbus'),), kernel=((2, 0x18, 'jc42'), (2, 0x50, 'ee1004')))
        code, lines = self.said()
        self.assertEqual(code, 0)
        self.assertEqual(lines[:-1], [
            f"this PC's board, as a config's `ram` part names it: {json.dumps(RAM['board'])}",
            f'the memory bus: i2c-2, "{BUS_NAME}", driver piix4_smbus',
            "the kernel's own devices on it: 0x18 jc42, 0x50 ee1004",
            f"the config's word: G.Skill Trident Z RGB (DDR4), in the board {json.dumps(RAM['board'])}, at 0x73 and 0x74",
            'the app writes the lights of two sticks at 0x73 and 0x74 of i2c-2; after a cold start it first writes '
            'to 0x77, to move the sticks there'])

    def test_without_the_word_it_says_why_nothing_is_written(self):
        config.use(self.own)
        code, lines = self.said()
        self.assertEqual(code, 1)
        self.assertEqual(lines[3], "the config's word: none")
        self.assertTrue(lines[4].startswith('nothing is written to the memory bus: '), lines)

    def test_on_a_pc_with_no_such_bus_and_no_board_name(self):
        self.config()
        self.kernel(buses=((0, 'SMBus I801 adapter at efa0', 'i801_smbus'),), kernel=(), board=None)
        code, lines = self.said()
        self.assertEqual(code, 1)
        self.assertEqual(lines[0], "this PC's board, as a config's `ram` part names it: the PC does not name it")
        self.assertEqual(lines[1], 'the memory bus: PIIX4 SMBus port 0 not found')


class NameTests(MadeUpPC):
    """ram.ene_name: built for a first try on the real sticks, and called by nothing."""

    def test_it_reads_what_the_controller_calls_itself_by_single_byte_reads(self):
        bus = Bus([Stick(1, NEAR, name=b'A NAME OF 16 BYT'), Stick(3, FAR, name=b'ANOTHER\0\0\0\0\0\0\0\0\0')])
        with self.on(bus):
            for place, name in ((NEAR, b'A NAME OF 16 BYT'), (FAR, b'ANOTHER' + bytes(9))):
                bus.record.clear()
                fd = bus.open('/dev/i2c-0', os.O_RDWR)
                bus.ioctl(fd, ram.I2C_SLAVE, place)
                self.assertEqual(ram.ene_name(fd), name)
                transfers = [entry[3:] for entry in bus.record if entry[1] == 'transfer']
                self.assertEqual(transfers, [step for at in range(0x1000, 0x1010) for step in (
                    (place, WRITE, 0x00, ram.SMBUS_WORD_DATA, (at & 0xFF) << 8 | at >> 8),
                    (place, READ, 0x81, ram.SMBUS_BYTE_DATA, None))])
        for stick in bus.things:
            self.assertEqual([step for step in stick.taken if step[0] != 0x00], [])     # no register was written

    def test_nothing_calls_it(self):
        uses = {str(path.relative_to(ROOT)): len(re.findall(r'\bene_name\b', path.read_text(encoding='utf-8')))
                for path in sorted((ROOT / 'orchestratorgb').rglob('*.py')) + sorted((ROOT / 'tools').rglob('*.py'))}
        self.assertGreater(len(uses), 100)                          # every file, each under its own path
        self.assertEqual({name: count for name, count in uses.items() if count}, {'orchestratorgb/devices/ram.py': 1})


if __name__ == '__main__':
    unittest.main()

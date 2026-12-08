"""ledlab/mm700.py, the MM700 RGB mousepad lit by the app itself, on a made-up PC: no
pad, no node of /dev.

What is made up, and the driver pointed at it (its SYS and DEV, and the hub file's own
account of what runs on a PC, linkhub.LinuxDoor's SYS, PROC and UNITS):

- what a PC says of itself: a /sys and a /proc of plain folders and files. The pad's
  two interfaces are laid out as /sys lays a USB device's out. READ on a real PC,
  opening nothing: the NIGHTSWORD's own layout (an input interface 0 that describes a
  mouse, a keyboard and a media control, a command interface 1 on a maker's own page).
  What the pad's own two interfaces say of themselves is BUILT here: a keyboard's start
  for interface 0, the keyboard's and the fan hub's command page (06 42 FF) for
  interface 1. That it is interface 1 that takes the pad's commands is how the pad is lit.
- a node: a pipe with a name, which keeps every write in order across openings. The
  test holds the reading end; the driver opens the pipe for writing alone, as it opens
  a node. A pipe is no device, so its device number is 0:0, and the made-up /sys says
  0:0 of a node unless a test wants them apart.

On a real pad the driver has been seen in part (docs/HARDWARE.md, "What a first real try
of the mousepad must see").
"""
import errno
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import unittest
from unittest import mock

from ledlab import engine, linkhub, mm700
from ledlab.state import LIGHTS
from tests.props import forall, lists
from tests.test_prop_wire import Clock, float_colours, levels, plain_pack

LINUX = sys.platform.startswith('linux')
ONLY_LINUX = 'the made-up node is a named pipe and the lock on it is a file lock: Linux has both'
ROOT = Path(__file__).resolve().parents[1]

# How each interface says what it is (the start of its report description).
A_KEYBOARD = bytes.fromhex('05010906a101')          # BUILT: a standard page, a keyboard
OWN_PAGE = bytes.fromhex('0642ff0901a101')          # BUILT: a maker's own page, as the keyboard's command interface has
A_MOUSE = bytes.fromhex('05010902a101')             # READ: how the NIGHTSWORD's interface 0 starts
# The five reports, written out here and never taken from the driver: 65 bytes, the report
# number 0, then 08 and the command.
SOFTWARE = bytes((0, 8, 1, 3, 0, 2)).ljust(65, b'\0')
OPEN_LIGHTS = bytes((0, 8, 0x0D, 0, 1)).ljust(65, b'\0')
KEEPALIVE = bytes((0, 8, 0x12)).ljust(65, b'\0')
HARDWARE = bytes((0, 8, 1, 3, 0, 1)).ljust(65, b'\0')


def colours(edge, right, logo):
    """A frame as the pad takes it: after 08 06 00 and the count of 9 in four bytes, every
    red, every green, every blue, each in the order edge, right end, logo."""
    return bytes((0, 8, 6, 0, 9, 0, 0, 0, edge[0], right[0], logo[0], edge[1], right[1], logo[1],
                  edge[2], right[2], logo[2])).ljust(65, b'\0')


class MadeUpPC:
    """What a PC says of itself, in a folder, and the pad's nodes in it."""

    def __init__(self, folder):
        self.sys, self.proc, self.dev, self.units = (Path(folder) / name for name in ('sys', 'proc', 'dev', 'units'))
        for each in (self.sys / 'class' / 'hidraw', self.proc / 'net', self.dev, self.units):
            each.mkdir(parents=True)
        self.readers = {}
        self.run(1, 'systemd')

    def plug(self, number=7, vendor='1b1c', product='1bc9', interfaces=((0, A_KEYBOARD), (1, OWN_PAGE)), devnum='9',
             at='1-6.4.1', says='0:0'):
        """A USB device: a node for each of its interfaces, hidraw<number> the first. Its
        `device` is its HID device, above that the USB interface with its number, above
        that the USB device with the ids and its devnum. The nodes' names come back."""
        usb = self.sys / 'devices' / 'usb1' / at
        usb.mkdir(parents=True)
        (usb / 'idVendor').write_text(vendor + '\n')
        (usb / 'idProduct').write_text(product + '\n')
        if devnum is not None:
            (usb / 'devnum').write_text(devnum + '\n')
        names = []
        for step, (interface, start) in enumerate(interfaces):
            name = f'hidraw{number + step}'
            described = usb / f'{at}:1.{interface}' / f'0003:{vendor.upper()}:{product.upper()}.{number + step:04X}'
            (described / 'hidraw' / name).mkdir(parents=True)
            (described.parent / 'bInterfaceNumber').write_text(f'{interface:02x}\n')
            if start is not None:
                (described / 'report_descriptor').write_bytes(start)
            (described / 'hidraw' / name / 'dev').write_text(says + '\n')
            os.symlink(described, described / 'hidraw' / name / 'device')
            os.symlink(described / 'hidraw' / name, self.sys / 'class' / 'hidraw' / name)
            if name not in self.readers:            # a name given again keeps its pipe: what was written under it stays readable
                os.mkfifo(self.dev / name, 0o600)
                self.readers[name] = os.open(self.dev / name, os.O_RDWR | os.O_NONBLOCK)
            names.append(name)
        return names

    def unplug(self, at='1-6.4.1'):
        """The device gone from /sys, as after its plug is pulled. Its nodes' pipes stay, as a
        program's open handle on a pulled device stays."""
        usb = self.sys / 'devices' / 'usb1' / at
        for name in os.listdir(self.sys / 'class' / 'hidraw'):
            if str(usb) in os.path.realpath(self.sys / 'class' / 'hidraw' / name):
                os.unlink(self.sys / 'class' / 'hidraw' / name)
        for folder, folders, files in os.walk(usb, topdown=False):
            for each in files + folders:
                path = os.path.join(folder, each)
                os.rmdir(path) if os.path.isdir(path) and not os.path.islink(path) else os.unlink(path)
        os.rmdir(usb)

    def written(self, name):
        """Every report a node was written since this was last asked, each whole."""
        reports = []
        while True:
            try:
                data = os.read(self.readers[name], 65)
            except BlockingIOError:
                return reports
            reports.append(data)

    def run(self, pid, name, opened=()):
        """A running program: its name, and the files it has open, each (path, flags)."""
        folder = self.proc / str(pid)
        (folder / 'fd').mkdir(parents=True)
        (folder / 'fdinfo').mkdir()
        (folder / 'comm').write_text(name + '\n')
        (folder / 'cmdline').write_bytes(name.encode() + b'\0')
        for at, (path, flags) in enumerate(opened, 3):
            os.symlink(path, folder / 'fd' / str(at))
            (folder / 'fdinfo' / str(at)).write_text(f'pos:\t0\nflags:\t0{flags:o}\nmnt_id:\t26\nino:\t614\n')

    def unit_starts_with_the_pc(self):
        (self.units / 'multi-user.target.wants').mkdir()
        os.symlink('/etc/systemd/system/OpenLinkHub.service', self.units / 'multi-user.target.wants' / 'OpenLinkHub.service')

    def close(self):
        for reader in self.readers.values():
            os.close(reader)


class OnAMadeUpPC(unittest.TestCase):
    def setUp(self):
        self.pc = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(self.pc.close)
        self.clock = Clock()
        self.opened = []
        real_open = mm700.MM700._open

        def opening(node):
            self.opened.append(node)
            return real_open(node)
        for holder, name, value in ((mm700.MM700, 'SYS', str(self.pc.sys)), (mm700.MM700, 'DEV', str(self.pc.dev)),
                                    (mm700.MM700, '_open', staticmethod(opening)),
                                    (linkhub.LinuxDoor, 'SYS', str(self.pc.sys)), (linkhub.LinuxDoor, 'PROC', str(self.pc.proc)),
                                    (linkhub.LinuxDoor, 'UNITS', (str(self.pc.units),)), (mm700, 'time', self.clock)):
            self.enterContext(mock.patch.object(holder, name, value))
        self.enterContext(mock.patch('builtins.print'))

    def pad(self):
        pad = mm700.MM700()
        self.addCleanup(pad.close, False)
        return pad


@unittest.skipUnless(LINUX, ONLY_LINUX)
class FindingTests(OnAMadeUpPC):
    def test_the_lighting_interface_is_interface_1_of_the_pads_two_ids_and_no_other_node(self):
        self.pc.plug(3, product='1b5c', interfaces=((0, A_MOUSE), (1, OWN_PAGE)), at='1-6.4.3')     # the mouse on the pad's hub
        self.pc.plug(5, vendor='1b1d', at='1-2')                                                    # the pad's product, another maker
        self.assertIsNone(mm700.MM700.find())
        self.pc.plug(7)
        name, described, usb = mm700.MM700.find()
        self.assertEqual(name, 'hidraw8')
        self.assertEqual(Path(described).parent.name, '1-6.4.1:1.1')
        self.assertEqual(Path(usb).name, '1-6.4.1')
        self.assertEqual([(number, node) for number, node, _, _ in mm700.MM700.nodes()], [(0, 'hidraw7'), (1, 'hidraw8')])

    def test_with_no_pad_it_says_so_and_opens_nothing(self):
        with self.assertRaisesRegex(OSError, 'MM700 RGB mousepad not plugged in'):
            mm700.MM700()
        self.pc.plug(interfaces=((0, A_KEYBOARD),))          # a pad that shows no interface 1
        with self.assertRaisesRegex(OSError, 'not plugged in'):
            mm700.MM700()
        self.assertEqual(self.opened, [])

    def test_where_there_is_no_sys_it_says_that(self):
        with mock.patch.object(mm700.MM700, 'SYS', str(self.pc.sys / 'nowhere')), self.assertRaisesRegex(OSError, 'no .* on this system'):
            mm700.MM700()
        self.assertEqual(self.opened, [])

    def test_an_interface_1_that_is_not_a_makers_own_page_is_never_opened(self):
        # a mouse, a keyboard or a media control starts with a standard page: whatever sits at
        # interface 1 of these ids, the app has no way to a key or a button through this file
        for start in (A_MOUSE, A_KEYBOARD, bytes.fromhex('050c0901a101'), b'\x06\x42', b'', None):
            with self.subTest(start=start):
                self.pc.plug(interfaces=((0, A_KEYBOARD), (1, start)))
                with self.assertRaisesRegex(OSError, "does not describe itself as a maker's own page"):
                    mm700.MM700()
                self.assertEqual(self.opened, [])
                self.pc.unplug()


@unittest.skipUnless(LINUX, ONLY_LINUX)
class TakingTests(OnAMadeUpPC):
    def test_it_is_taken_with_two_reports_a_pause_after_each_and_its_input_interface_is_never_opened(self):
        keys, lights = self.pc.plug()
        pad = self.pad()
        self.assertEqual(self.opened, [str(self.pc.dev / lights)])
        self.assertEqual(self.pc.written(lights), [SOFTWARE, OPEN_LIGHTS])
        self.assertEqual(self.pc.written(keys), [])
        self.assertEqual(self.clock.now, 1000.0 + 0.05 + 0.05)       # written out: a change to the pauses fails here
        self.assertEqual(pad.path, str(self.pc.dev / lights))

    def test_the_handle_it_holds_cannot_read(self):
        import fcntl
        _, lights = self.pc.plug()
        pad = self.pad()
        self.assertEqual(fcntl.fcntl(pad.fd, fcntl.F_GETFL) & os.O_ACCMODE, os.O_WRONLY)
        os.write(self.pc.readers[lights], b'a report the pad sent')
        with self.assertRaises(OSError) as refused:
            os.read(pad.fd, 64)
        self.assertEqual(refused.exception.errno, errno.EBADF)

    def test_the_file_has_no_way_to_read_a_node(self):
        # read as text: nothing in it reads a node, asks one a control call or waits on one
        source = (ROOT / 'ledlab' / 'mm700.py').read_text()
        outside_the_words = source.split('"""')[2::2]           # what is code: every second piece after the top's words
        code = '\n'.join(line.split('#')[0] for piece in outside_the_words for line in piece.splitlines())
        for word in ('os.read', 'O_RDWR', 'O_RDONLY', 'select', 'ioctl', '.recv', 'os.pread', 'os.readv'):
            self.assertNotIn(word, code)
        self.assertEqual(re.findall(r'os\.open\(([^)]*)\)', code), ['node, os.O_WRONLY'])
        opens = [line.strip() for line in code.splitlines() if re.search(r'(?<![\w.])open\(', line)]
        self.assertEqual(opens, ["with open(os.path.join(described, 'report_descriptor'), 'rb') as file:"])

    @forall(lists(float_colours(), min_size=3, max_size=3), levels())
    def test_three_colours_go_in_one_report_every_red_then_every_green_then_every_blue(self, lights, k):
        with tempfile.TemporaryDirectory() as folder:
            pc = MadeUpPC(folder)
            try:
                _, node = pc.plug()
                with mock.patch.object(mm700.MM700, 'SYS', str(pc.sys)), mock.patch.object(mm700.MM700, 'DEV', str(pc.dev)), \
                        mock.patch.object(linkhub.LinuxDoor, 'PROC', str(pc.proc)), mock.patch.object(linkhub.LinuxDoor, 'SYS', str(pc.sys)), \
                        mock.patch.object(linkhub.LinuxDoor, 'UNITS', (str(pc.units),)):
                    pad = mm700.MM700()
                    pc.written(node)
                    pad.send(engine.pack_colors(lights, k))             # as engine.run packs frame.pad
                    pad.close(restore=False)
                rgb = plain_pack(lights, k)
                self.assertEqual(pc.written(node), [colours(rgb[0:3], rgb[3:6], rgb[6:9])])
            finally:
                pc.close()

    def test_each_light_is_the_one_seen_on_a_real_pad(self):
        # seen by eye on a real pad, one bright red at a time: the long edge run, the right end, the logo
        self.assertEqual((mm700.EDGE, mm700.RIGHT, mm700.LOGO), (0, 1, 2))
        self.assertEqual(mm700.LED_NAMES, ('edge', 'right-end', 'logo'))
        self.assertEqual(LIGHTS['mousepad'], mm700.LED_COUNT)
        _, node = self.pc.plug()
        pad = self.pad()
        self.pc.written(node)
        for light, at in ((mm700.EDGE, 8), (mm700.RIGHT, 9), (mm700.LOGO, 10)):
            frame = [(0, 0, 0)] * 3
            frame[light] = (255, 0, 0)
            pad.send(bytes(part for colour in frame for part in colour))
            report, = self.pc.written(node)
            self.assertEqual([n for n, byte in enumerate(report) if byte == 255], [at])

    def test_a_frame_that_is_not_three_colours_is_not_written(self):
        _, node = self.pc.plug()
        pad = self.pad()
        self.pc.written(node)
        for size in (0, 8, 10, 18):
            with self.assertRaises(ValueError):
                pad.send(bytes(size))
        self.assertEqual(self.pc.written(node), [])

    def test_a_keep_alive_follows_a_frame_once_fifteen_seconds_have_passed_and_no_sooner(self):
        # 15 s is written out here, not read from mm700.KEEPALIVE_S: a change to it fails this test
        _, node = self.pc.plug()
        pad = self.pad()
        self.pc.written(node)
        alive = [self.clock.now]
        for step in range(225):                              # a frame every 0.4 s for a minute and a half
            self.clock.now += 0.4
            before = self.clock.now
            pad.send(bytes(9))
            sent = self.pc.written(node)
            self.assertEqual(sent[0], colours((0, 0, 0), (0, 0, 0), (0, 0, 0)))
            if len(sent) == 2:
                self.assertEqual(sent[1], KEEPALIVE)
                self.assertEqual(round(self.clock.now - before, 6), 0.005)      # the gap between the frame and it
                alive.append(before)
            else:
                self.assertEqual((len(sent), self.clock.now), (1, before))
            self.assertLess(before - alive[-1], 15.0 + 0.4 + 0.01)              # never later than the first frame past 15 s
        self.assertEqual(len(alive), 6)                      # five in the minute and a half
        self.assertTrue(all(after - before > 15.0 for before, after in zip(alive, alive[1:])))

    def test_handed_back_it_is_told_to_light_itself_and_closed_and_only_when_asked(self):
        _, node = self.pc.plug()
        pad = self.pad()
        self.pc.written(node)
        pad.close(restore=True)
        self.assertEqual(self.pc.written(node), [HARDWARE])
        self.assertIsNone(pad.fd)
        pad.close(restore=True)                              # closed already: nothing more
        again = self.pad()
        self.pc.written(node)
        again.close(restore=False)
        self.assertEqual(self.pc.written(node), [])


@unittest.skipUnless(LINUX, ONLY_LINUX)
class RefusingTests(OnAMadeUpPC):
    def refused(self, words):
        with self.assertRaisesRegex(OSError, words) as error:
            mm700.MM700()
        self.assertEqual(self.opened, [], 'nothing of the pad was opened')
        return str(error.exception)

    def test_while_a_hub_service_runs_nothing_of_the_pad_is_opened(self):
        _, node = self.pc.plug()
        self.pc.run(4242, 'OpenLinkHub-rgb')
        said = self.refused("another program's on this PC")
        self.assertIn('the hub service runs here (OpenLinkHub-rgb, process 4242)', said)
        self.assertEqual(self.pc.written(node), [])

    def test_while_a_hub_service_is_set_to_start_with_the_pc_it_is_not_opened_either(self):
        self.pc.plug()
        self.pc.unit_starts_with_the_pc()
        self.assertIn('the hub service is set to start with this PC', self.refused("another program's on this PC"))

    def test_while_another_program_has_the_node_open_for_writing_it_is_not_opened(self):
        _, node = self.pc.plug()
        self.pc.run(777, 'some-tool', opened=[(str(self.pc.dev / node), os.O_RDWR)])
        self.assertIn('another program has it open for writing (some-tool, process 777)', self.refused("another program's"))

    def test_two_of_this_projects_programs_never_light_one_pad(self):
        _, node = self.pc.plug()
        first = self.pad()
        self.pc.written(node)
        with self.assertRaisesRegex(OSError, 'held by another program of this project'):
            mm700.MM700()
        self.assertEqual(self.pc.written(node), [], 'the second sent nothing')
        first.send(bytes(9))                                 # and the first goes on
        self.assertEqual(len(self.pc.written(node)), 1)
        first.close(restore=False)
        self.pad()                                           # the lock went with the first

    def test_a_node_the_user_may_not_open_names_what_lets_them(self):
        self.pc.plug()
        with mock.patch.object(mm700.MM700, '_open', staticmethod(mock.Mock(side_effect=PermissionError(13, 'Permission denied')))), \
                self.assertRaisesRegex(OSError, r'this user may not open .*install-hardware\.sh'):
            mm700.MM700()

    def test_a_node_that_is_not_the_one_sys_described_is_closed_unwritten(self):
        # the pad pulled and its name given to another device between the look and the opening:
        # the opened node's own device number is not the one /sys gives for that name
        _, node = self.pc.plug(says='240:8')
        with self.assertRaisesRegex(OSError, "not the MM700 RGB's lighting interface any more"):
            mm700.MM700()
        self.assertEqual(self.pc.written(node), [])
        self.assertEqual(self.opened, [str(self.pc.dev / node)])

    def test_a_name_that_went_to_another_device_as_it_was_opened_is_closed_unwritten(self):
        _, node = self.pc.plug()
        real_open = os.open

        def swapped(path, flags):
            fd = real_open(path, flags)
            self.pc.unplug()
            self.pc.plug(8, product='2b0c', interfaces=((0, A_KEYBOARD),), at='1-3.1')       # hidraw8 is a keyboard's now
            return fd
        with mock.patch.object(mm700.MM700, '_open', staticmethod(lambda path: swapped(path, os.O_WRONLY))), \
                self.assertRaisesRegex(OSError, 'nothing was sent'):
            mm700.MM700()
        self.assertEqual(self.pc.written(node), [])

    def test_a_pad_whose_plug_in_cannot_be_told_is_not_written(self):
        _, node = self.pc.plug(devnum=None)
        with self.assertRaisesRegex(OSError, 'which plug-in'):
            mm700.MM700()
        self.assertEqual(self.pc.written(node), [])


@unittest.skipUnless(LINUX, ONLY_LINUX)
class UnpluggedTests(OnAMadeUpPC):
    def test_once_unplugged_or_plugged_again_the_old_handle_writes_nothing_more(self):
        _, node = self.pc.plug()
        pad = self.pad()
        pad.send(bytes(9))
        self.pc.written(node)
        usb = self.pc.sys / 'devices' / 'usb1' / '1-6.4.1'
        (usb / 'devnum').write_text('12\n')                  # the same socket, plugged again: a new plug-in
        with self.assertRaisesRegex(OSError, 'mousepad unplugged'):
            pad.send(bytes(9))
        with self.assertRaisesRegex(OSError, 'mousepad unplugged'):
            pad.close(restore=True)                          # no hand-back through a stale handle either
        self.assertIsNone(pad.fd)
        self.assertEqual(self.pc.written(node), [])
        self.pc.unplug()
        gone = mm700.MM700.__new__(mm700.MM700)
        gone.usb, gone.devnum, gone.fd = str(usb), '9', None
        with self.assertRaisesRegex(OSError, 'mousepad unplugged'):
            gone._plugged()

    def test_a_write_the_system_refuses_is_an_error_in_words(self):
        _, node = self.pc.plug()
        pad = self.pad()
        with mock.patch.object(mm700.os, 'write', side_effect=OSError(errno.ENODEV, 'No such device')), \
                self.assertRaisesRegex(OSError, r'writing to the MM700 RGB failed \(No such device\)'):
            pad.send(bytes(9))
        with mock.patch.object(mm700.os, 'write', return_value=64), self.assertRaisesRegex(OSError, 'took 64 bytes of a report of 65'):
            pad.send(bytes(9))


@unittest.skipUnless(LINUX, ONLY_LINUX)
class EngineTests(OnAMadeUpPC):
    """The engine's own seam (engine.Peripheral) on the made-up pad: taken, lit, handed back
    for `onboard`, taken again, and taken again after it was pulled and plugged back."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(mm700, 'time', time))       # the engine's worker waits on the real clock

    def is_open(self, device):
        """Whether the pad is open once the opener's thread has ended. The thread is joined:
        nothing here waits by the clock (the long limits are for a test that has gone wrong)."""
        opener = device.opening
        if opener is not None:
            opener.join(60)
        self.assertIsNone(device.opening, 'the opener did not end')
        return device.dev is not None

    def next_reports(self, node, count=1):
        """The next `count` reports the pad's node is written, waited for at the node itself."""
        import select
        reports = []
        while len(reports) < count:
            ready, _, _ = select.select([self.pc.readers[node]], [], [], 60)
            self.assertTrue(ready, f'the pad was written {len(reports)} reports, and {count} were waited for')
            reports += self.pc.written(node)
        return reports

    def test_taken_lit_handed_back_for_onboard_and_taken_again(self):
        _, node = self.pc.plug()
        device = engine.Peripheral('mousepad', mm700.MM700)
        self.addCleanup(device.close, False)
        self.assertFalse(device.poll(0.0))
        self.assertTrue(self.is_open(device), device.reason)
        self.assertTrue(device.poll(0.1))
        self.assertEqual(self.pc.written(node), [SOFTWARE, OPEN_LIGHTS])
        device.submit(engine.pack_colors([(255.0, 0.0, 0.0), (0.0, 128.0, 0.0), (0.0, 0.0, 64.0)], 1.0))
        self.assertEqual(self.next_reports(node), [colours((255, 0, 0), (0, 128, 0), (0, 0, 64))])
        self.assertFalse(device.poll(0.2, wanted=False))             # `onboard` chosen
        self.assertEqual(self.pc.written(node), [HARDWARE])
        self.assertEqual(device.reason, 'onboard lighting selected; the app leaves it alone')
        self.assertFalse(device.healthy())
        device.poll(engine.RECONNECT_S + 0.2)                        # the theme chosen again
        self.assertTrue(self.is_open(device), device.reason)
        self.assertEqual(self.pc.written(node), [SOFTWARE, OPEN_LIGHTS])
        device.close(restore=True)                                   # the app stops
        self.assertEqual(self.pc.written(node), [HARDWARE])

    def test_pulled_and_plugged_back_it_is_dropped_and_taken_again(self):
        _, node = self.pc.plug()
        device = engine.Peripheral('mousepad', mm700.MM700)
        self.addCleanup(device.close, False)
        device.poll(0.0)
        self.assertTrue(self.is_open(device), device.reason)
        self.pc.written(node)
        self.pc.unplug()
        device.submit(bytes(9))
        device.out.join(60)                                          # its worker ends at the first report it will not write
        self.assertEqual(str(device.out.error), 'mousepad unplugged')
        self.assertFalse(device.poll(1.0))                           # dropped, and not handed back through the stale handle
        self.assertEqual(device.reason, 'dropped: mousepad unplugged')
        self.assertEqual(self.pc.written(node), [], 'nothing went through the stale handle')
        device.poll(1.0 + engine.RECONNECT_S)                        # still gone
        self.assertFalse(self.is_open(device))
        self.assertEqual(device.reason, 'MM700 RGB mousepad not plugged in')
        _, back = self.pc.plug(11, devnum='14')                      # plugged back: new nodes, a new plug-in
        device.poll(1.0 + 2 * engine.RECONNECT_S)
        self.assertTrue(self.is_open(device), device.reason)
        self.assertEqual(self.pc.written(back), [SOFTWARE, OPEN_LIGHTS])
        device.submit(bytes(9))
        self.assertEqual(self.next_reports(back), [colours((0, 0, 0), (0, 0, 0), (0, 0, 0))])

    def test_the_viewers_frame_carries_the_pads_colours_as_they_were_sent(self):
        sent = bytes((1, 2, 3, 4, 5, 6, 7, 8, 9))
        payloads = engine.FramePayloads(None, None, None, None, None, sent)
        telemetry = mock.Mock(light_outputs=lambda devices: [(True, None)] * len(devices))
        self.assertEqual(engine.light_frame((('mousepad', 3),), payloads, telemetry), (b'\x01', sent))
        self.assertEqual(engine.light_frame((('mousepad', 3),), engine.FramePayloads(None, None, None, None), telemetry), (b'\x00', bytes(9)))


@unittest.skipUnless(LINUX, ONLY_LINUX)
class FrontTests(OnAMadeUpPC):
    def said(self, *argv, sleep=lambda seconds: None):
        lines = []
        return mm700.main(list(argv), lines.append, sleep), '\n'.join(lines)

    def test_the_look_says_what_the_pc_says_and_opens_nothing(self):
        code, said = self.said()
        self.assertEqual(code, 1)
        self.assertIn("No MM700 RGB's lighting interface is on this PC", said)
        keys, lights = self.pc.plug()
        code, said = self.said()
        self.assertEqual(code, 0)
        self.assertIn(f"its lighting interface is {self.pc.dev / lights} (interface 1; its description starts 06 42 ff 09 01)", said)
        self.assertIn(f'Its interface 0 is {self.pc.dev / keys} (starts 05 01 09 06 a1)', said)
        self.assertIn('The app never opens it.', said)
        self.assertIn('Nobody else holds it.', said)
        self.assertTrue(said.endswith('The app would light it. Nothing was opened and nothing was sent.'))
        self.pc.run(4242, 'OpenLinkHub')
        code, said = self.said()
        self.assertEqual(code, 2)
        self.assertIn("It is another program's, and the app leaves it alone while that stands: the hub service runs here", said)
        self.assertTrue(said.endswith('The app would not light it. Nothing was opened and nothing was sent.'))
        self.assertEqual(self.opened, [])
        self.assertEqual(self.pc.written(lights) + self.pc.written(keys), [])

    def test_a_node_the_user_may_not_open_is_said_with_what_lets_them(self):
        _, lights = self.pc.plug()
        with mock.patch.object(mm700.os, 'access', return_value=False):
            code, said = self.said()
        self.assertEqual(code, 2)
        self.assertIn('This user may not open it yet: sudo bash deploy/install-hardware.sh "$USER" lets them.', said)
        self.assertEqual(self.opened, [])

    def test_show_lights_the_three_in_the_colours_named_and_hands_back(self):
        _, node = self.pc.plug()
        code, said = self.said('show', '255,0,0', '0,255,0', '0,0,255', '--seconds', '0.3')
        self.assertEqual(code, 0)
        frame = colours((255, 0, 0), (0, 255, 0), (0, 0, 255))
        self.assertEqual(self.pc.written(node), [SOFTWARE, OPEN_LIGHTS, frame, frame, frame, HARDWARE])
        self.assertIn('Lit: edge 255,0,0, right-end 0,255,0, logo 0,0,255.', said)
        self.assertTrue(said.endswith('Handed back to its own lighting.'))

    def test_show_stopped_by_hand_still_hands_back(self):
        _, node = self.pc.plug()

        def stopped(seconds):
            raise KeyboardInterrupt
        code, said = self.said('show', '9,9,9', '0,0,0', '0,0,0', sleep=stopped)
        self.assertEqual(code, 0)
        self.assertEqual(self.pc.written(node), [SOFTWARE, OPEN_LIGHTS, colours((9, 9, 9), (0, 0, 0), (0, 0, 0)), HARDWARE])

    def test_show_where_another_program_holds_the_pad_says_who_and_sends_nothing(self):
        _, node = self.pc.plug()
        self.pc.run(4242, 'OpenLinkHub')
        code, said = self.said('show', '9,9,9', '0,0,0', '0,0,0')
        self.assertEqual(code, 2)
        self.assertIn('the hub service runs here', said)
        self.assertEqual(self.pc.written(node), [])


if __name__ == '__main__':
    unittest.main()

"""ledlab/nightsword.py, the NIGHTSWORD RGB mouse lit by the app itself, on a made-up PC:
no mouse, no node of /dev.

What is made up, and the driver pointed at it (its SYS and DEV, and the hub file's own
account of what runs on a PC, linkhub.LinuxDoor's SYS, PROC and UNITS), is the made-up PC
the mousepad's tests stand up (tests/test_mm700.py, MadeUpPC): a /sys and a /proc of plain
folders and files, and a pipe with a name where each node would be. The mouse's two
interfaces are laid out as READ on a real PC, opening nothing: interface
0 starts as a mouse does (it is the one the PC takes the mouse's movement, buttons and
wheel from), interface 1 with a maker's own page. How interface 1's description goes on
after its page is BUILT here (the keyboard's command page, 06 42 FF).

What these tests hold above all: the driver opens interface 1 alone and for writing alone,
writes three kinds of report and no other, and never opens or writes interface 0.

On a real mouse the driver has been seen in part (docs/HARDWARE.md, "What a first real try
of the mouse must see").
"""
import errno
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import time
import unittest
from unittest import mock

from ledlab import engine, linkhub, mm700, nightsword
from ledlab.state import LIGHTS
from tests.props import forall, lists
from tests.test_mm700 import A_KEYBOARD, A_MOUSE, OWN_PAGE, MadeUpPC
from tests.test_prop_wire import Clock, float_colours, levels, plain_pack

LINUX = sys.platform.startswith('linux')
ONLY_LINUX = 'the made-up node is a named pipe and the lock on it is a file lock: Linux has both'
ROOT = Path(__file__).resolve().parents[1]
AT = '1-6.4.2'                  # where a mouse hangs on a real PC: port 2 of the mousepad's hub

# The three reports, written out here and never taken from the driver: 65 bytes, the report
# number 0, then 07 and the command.
SOFTWARE = bytes((0, 7, 4, 2)).ljust(65, b'\0')
HARDWARE = bytes((0, 7, 4, 1)).ljust(65, b'\0')


def colours(front, wheel, logo, back):
    """A frame as the mouse takes it: after 07 22, the count of 4 and 01, each light as the
    mouse's own number for it and its red, green and blue, in rising order of the numbers:
    front 1, logo 2, wheel 4, back 6."""
    return bytes((0, 7, 0x22, 4, 1, 1, *front, 2, *logo, 4, *wheel, 6, *back)).ljust(65, b'\0')


def one_of_the_three(report):
    return report in (SOFTWARE, HARDWARE) or (
        len(report) == 65 and report[:5] == bytes((0, 7, 0x22, 4, 1)) and tuple(report[5:21:4]) == (1, 2, 4, 6) and not any(report[21:]))


class OnAMadeUpPC(unittest.TestCase):
    def setUp(self):
        self.pc = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(self.pc.close)
        self.clock = Clock()
        self.opened = []
        real_open = nightsword.Nightsword._open

        def opening(node):
            self.opened.append(node)
            return real_open(node)
        for holder, name, value in ((nightsword.Nightsword, 'SYS', str(self.pc.sys)), (nightsword.Nightsword, 'DEV', str(self.pc.dev)),
                                    (nightsword.Nightsword, '_open', staticmethod(opening)),
                                    (linkhub.LinuxDoor, 'SYS', str(self.pc.sys)), (linkhub.LinuxDoor, 'PROC', str(self.pc.proc)),
                                    (linkhub.LinuxDoor, 'UNITS', (str(self.pc.units),)), (nightsword, 'time', self.clock)):
            self.enterContext(mock.patch.object(holder, name, value))
        self.enterContext(mock.patch('builtins.print'))

    def plug(self, number=3, **more):
        """The mouse: (the node of interface 0, the one that is the mouse itself; the node
        of interface 1, the one that takes the lights)."""
        return self.pc.plug(number, **{'product': '1b5c', 'interfaces': ((0, A_MOUSE), (1, OWN_PAGE)), 'devnum': '11', 'at': AT, **more})

    def mouse(self):
        mouse = nightsword.Nightsword()
        self.addCleanup(mouse.close, False)
        return mouse


@unittest.skipUnless(LINUX, ONLY_LINUX)
class FindingTests(OnAMadeUpPC):
    def test_the_lighting_interface_is_interface_1_of_the_mouses_two_ids_and_no_other_node(self):
        self.pc.plug(7)                                                                             # the mousepad it is plugged through
        self.pc.plug(9, vendor='1b1d', product='1b5c', interfaces=((0, A_MOUSE), (1, OWN_PAGE)), at='1-2')    # the mouse's product, another maker
        self.assertIsNone(nightsword.Nightsword.find())
        self.plug()
        name, described, usb = nightsword.Nightsword.find()
        self.assertEqual(name, 'hidraw4')
        self.assertEqual(Path(described).parent.name, f'{AT}:1.1')
        self.assertEqual(Path(usb).name, AT)
        self.assertEqual([(number, node) for number, node, _, _ in nightsword.Nightsword.nodes()], [(0, 'hidraw3'), (1, 'hidraw4')])

    def test_it_goes_by_the_interfaces_number_and_not_by_which_node_comes_first(self):
        # the nodes numbered the other way round: interface 1 first, the mouse itself second
        lights, itself = self.plug(interfaces=((1, OWN_PAGE), (0, A_MOUSE)))
        self.assertEqual(nightsword.Nightsword.find()[0], lights)
        mouse = self.mouse()
        mouse.send(bytes(12))
        mouse.close(restore=True)
        self.assertEqual(self.opened, [str(self.pc.dev / lights)])
        self.assertEqual(self.pc.written(itself), [])
        self.assertEqual(len(self.pc.written(lights)), 3)

    def test_with_no_mouse_it_says_so_and_opens_nothing(self):
        with self.assertRaisesRegex(OSError, 'NIGHTSWORD RGB mouse not plugged in'):
            nightsword.Nightsword()
        itself, = self.plug(interfaces=((0, A_MOUSE),))          # a mouse that shows no interface 1: its interface 0 is never the stand-in
        with self.assertRaisesRegex(OSError, 'not plugged in'):
            nightsword.Nightsword()
        self.assertEqual(self.opened, [])
        self.assertEqual(self.pc.written(itself), [])

    def test_where_there_is_no_sys_it_says_that(self):
        with mock.patch.object(nightsword.Nightsword, 'SYS', str(self.pc.sys / 'nowhere')), \
                self.assertRaisesRegex(OSError, 'no .* on this system'):
            nightsword.Nightsword()
        self.assertEqual(self.opened, [])

    def test_an_interface_1_that_is_not_a_makers_own_page_is_never_opened(self):
        # a mouse, a keyboard or a media control starts with a standard page: whatever sits at
        # interface 1 of these ids, the app has no way to a button or a key through this file
        for start in (A_MOUSE, A_KEYBOARD, bytes.fromhex('050c0901a101'), b'\x06\x42', b'', None):
            with self.subTest(start=start):
                self.plug(interfaces=((0, A_MOUSE), (1, start)))
                with self.assertRaisesRegex(OSError, "does not describe itself as a maker's own page"):
                    nightsword.Nightsword()
                self.assertEqual(self.opened, [])
                self.pc.unplug(AT)


@unittest.skipUnless(LINUX, ONLY_LINUX)
class TakingTests(OnAMadeUpPC):
    def test_it_is_taken_with_one_report_and_a_pause_and_the_mouse_itself_is_never_opened(self):
        itself, lights = self.plug()
        mouse = self.mouse()
        self.assertEqual(self.opened, [str(self.pc.dev / lights)])
        self.assertEqual(self.pc.written(lights), [SOFTWARE])
        self.assertEqual(self.pc.written(itself), [])
        self.assertEqual(self.clock.now, 1000.0 + 0.05)              # written out: a change to the pause fails here
        self.assertEqual(mouse.path, str(self.pc.dev / lights))

    def test_through_a_whole_life_interface_0_is_never_opened_and_never_written_and_every_report_is_one_of_three(self):
        itself, lights = self.plug()
        mouse = self.mouse()
        for step in range(40):
            mouse.send(bytes((step, 255 - step, 7) * 4))
        mouse.close(restore=True)
        again = self.mouse()
        again.send(bytes(12))
        again.close(restore=False)
        third = self.mouse()
        third.close(restore=True)
        written = self.pc.written(lights)
        self.assertEqual(len(written), 1 + 40 + 1 + 1 + 1 + 1 + 1)
        self.assertEqual([report for report in written if not one_of_the_three(report)], [])
        self.assertEqual((written[0], written[41], written[42], written[44], written[45]), (SOFTWARE, HARDWARE, SOFTWARE, SOFTWARE, HARDWARE))
        self.assertEqual(self.opened, [str(self.pc.dev / lights)] * 3)
        self.assertEqual(self.pc.written(itself), [])

    def test_the_handle_it_holds_cannot_read(self):
        import fcntl
        _, lights = self.plug()
        mouse = self.mouse()
        self.assertEqual(fcntl.fcntl(mouse.fd, fcntl.F_GETFL) & os.O_ACCMODE, os.O_WRONLY)
        os.write(self.pc.readers[lights], b'a report the mouse sent')
        with self.assertRaises(OSError) as refused:
            os.read(mouse.fd, 64)
        self.assertEqual(refused.exception.errno, errno.EBADF)

    def test_the_file_has_no_way_to_read_a_node_and_names_no_report_but_its_three(self):
        # read as text: nothing in it reads a node, asks one a control call or waits on one,
        # and the only commands it knows are the mode's two and the colours'
        source = (ROOT / 'ledlab' / 'nightsword.py').read_text()
        outside_the_words = source.split('"""')[2::2]           # what is code: every second piece after the top's words
        code = '\n'.join(line.split('#')[0] for piece in outside_the_words for line in piece.splitlines())
        for word in ('os.read', 'O_RDWR', 'O_RDONLY', 'select', 'ioctl', '.recv', 'os.pread', 'os.readv', 'evdev', '/dev/input'):
            self.assertNotIn(word, code)
        self.assertEqual(re.findall(r'os\.open\(([^)]*)\)', code), ['node, os.O_WRONLY'])
        self.assertEqual([line.strip() for line in code.splitlines() if re.search(r'(?<![\w.])open\(', line)], [])
        self.assertEqual(sorted(name for name in vars(nightsword) if name.startswith('CMD_')),
                         ['CMD_COLORS', 'CMD_HARDWARE_MODE', 'CMD_SOFTWARE_MODE'])
        self.assertEqual((nightsword.CMD_SOFTWARE_MODE, nightsword.CMD_HARDWARE_MODE, nightsword.CMD_COLORS),
                         ((4, 2), (4, 1), (0x22, 4, 1)))
        self.assertEqual(nightsword.INTERFACE, 1)
        for gone in ('HEADER', 'paced', 'PACED_MARK', 'PACED_COMM'):        # the way through the hub service
            self.assertFalse(hasattr(nightsword, gone), gone)

    @forall(lists(float_colours(), min_size=4, max_size=4), levels())
    def test_four_colours_go_in_one_report_each_light_by_the_mouses_own_number(self, lights, k):
        with tempfile.TemporaryDirectory() as folder:
            pc = MadeUpPC(folder)
            try:
                itself, node = pc.plug(3, product='1b5c', interfaces=((0, A_MOUSE), (1, OWN_PAGE)), devnum='11', at=AT)
                with mock.patch.object(nightsword.Nightsword, 'SYS', str(pc.sys)), mock.patch.object(nightsword.Nightsword, 'DEV', str(pc.dev)), \
                        mock.patch.object(linkhub.LinuxDoor, 'PROC', str(pc.proc)), mock.patch.object(linkhub.LinuxDoor, 'SYS', str(pc.sys)), \
                        mock.patch.object(linkhub.LinuxDoor, 'UNITS', (str(pc.units),)), mock.patch.object(nightsword, 'time', Clock()), \
                        mock.patch('builtins.print'):
                    mouse = nightsword.Nightsword()
                    pc.written(node)
                    mouse.send(engine.pack_colors(lights, k))           # as engine.run packs frame.mouse
                    mouse.close(restore=False)
                rgb = plain_pack(lights, k)                             # front, wheel, logo, back: the app's order
                self.assertEqual(pc.written(node), [colours(rgb[0:3], rgb[3:6], rgb[6:9], rgb[9:12])])
                self.assertEqual(pc.written(itself), [])
            finally:
                pc.close()

    def test_each_light_goes_by_the_mouses_own_number_for_it(self):
        # Red, green, blue, white land on the front, the wheel, the logo, the back, seen on a real mouse. The numbers
        # below are the ones a hub service sent them by; with this driver the same four were seen, each by itself, on
        # a real mouse.
        self.assertEqual((nightsword.FRONT, nightsword.SCROLL, nightsword.LOGO, nightsword.REAR), (0, 1, 2, 3))
        self.assertEqual(nightsword.LED_NAMES, ('front', 'scroll', 'logo', 'rear'))
        self.assertEqual(LIGHTS['mouse'], nightsword.LED_COUNT)
        _, node = self.plug()
        mouse = self.mouse()
        self.pc.written(node)
        # where each light's red lands in the report, and the mouse's own number in front of it; number 3,
        # the DPI lamp, is never named
        for light, number, at in ((nightsword.FRONT, 1, 6), (nightsword.LOGO, 2, 10), (nightsword.SCROLL, 4, 14), (nightsword.REAR, 6, 18)):
            frame = [(0, 0, 0)] * 4
            frame[light] = (255, 0, 0)
            mouse.send(bytes(part for colour in frame for part in colour))
            report, = self.pc.written(node)
            self.assertEqual([n for n, byte in enumerate(report) if byte == 255], [at])
            self.assertEqual(report[at - 1], number)
            self.assertEqual(tuple(report[5:21:4]), (1, 2, 4, 6))

    def test_a_frame_that_is_not_four_colours_is_not_written(self):
        _, node = self.plug()
        mouse = self.mouse()
        self.pc.written(node)
        for size in (0, 9, 11, 13, 22):                              # 22: a frame as the light socket took one
            with self.assertRaises(ValueError):
                mouse.send(bytes(size))
        self.assertEqual(self.pc.written(node), [])

    def test_a_frame_is_one_report_however_long_the_mouse_is_lit(self):
        # no keep-alive and nothing else beside the frames: an hour of them, a frame every 21 ms of made-up time
        _, node = self.plug()
        mouse = self.mouse()
        self.pc.written(node)
        frame = colours((1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12))
        for step in range(2000):
            self.clock.now += 1.8
            mouse.send(bytes(range(1, 13)))
            self.assertEqual(self.pc.written(node), [frame])

    def test_handed_back_it_is_told_to_light_itself_and_closed_and_only_when_asked(self):
        _, node = self.plug()
        mouse = self.mouse()
        self.pc.written(node)
        mouse.close(restore=True)
        self.assertEqual(self.pc.written(node), [HARDWARE])
        self.assertIsNone(mouse.fd)
        mouse.close(restore=True)                            # closed already: nothing more
        again = self.mouse()
        self.pc.written(node)
        again.close(restore=False)
        self.assertEqual(self.pc.written(node), [])


@unittest.skipUnless(LINUX, ONLY_LINUX)
class RefusingTests(OnAMadeUpPC):
    def refused(self, words):
        with self.assertRaisesRegex(OSError, words) as error:
            nightsword.Nightsword()
        self.assertEqual(self.opened, [], 'nothing of the mouse was opened')
        return str(error.exception)

    def test_while_a_hub_service_runs_nothing_of_the_mouse_is_opened(self):
        itself, node = self.plug()
        self.pc.run(4242, 'OpenLinkHub-rgb')
        said = self.refused("another program's on this PC")
        self.assertIn('the hub service runs here (OpenLinkHub-rgb, process 4242)', said)
        self.assertEqual(self.pc.written(node) + self.pc.written(itself), [])

    def test_while_a_hub_service_is_set_to_start_with_the_pc_it_is_not_opened_either(self):
        self.plug()
        self.pc.unit_starts_with_the_pc()
        self.assertIn('the hub service is set to start with this PC', self.refused("another program's on this PC"))

    def test_while_another_program_has_the_node_open_for_writing_it_is_not_opened(self):
        _, node = self.plug()
        self.pc.run(777, 'some-tool', opened=[(str(self.pc.dev / node), os.O_RDWR)])
        self.assertIn('another program has it open for writing (some-tool, process 777)', self.refused("another program's"))

    def test_two_of_this_projects_programs_never_light_one_mouse(self):
        _, node = self.plug()
        first = self.mouse()
        self.pc.written(node)
        with self.assertRaisesRegex(OSError, 'held by another program of this project'):
            nightsword.Nightsword()
        self.assertEqual(self.pc.written(node), [], 'the second sent nothing')
        first.send(bytes(12))                                # and the first goes on
        self.assertEqual(len(self.pc.written(node)), 1)
        first.close(restore=False)
        self.mouse()                                         # the lock went with the first

    def test_a_node_the_user_may_not_open_names_what_lets_them(self):
        self.plug()
        with mock.patch.object(nightsword.Nightsword, '_open', staticmethod(mock.Mock(side_effect=PermissionError(13, 'Permission denied')))), \
                self.assertRaisesRegex(OSError, r'this user may not open .*install-hardware\.sh'):
            nightsword.Nightsword()

    def test_a_node_that_is_not_the_one_sys_described_is_closed_unwritten(self):
        # the mouse pulled and its name given to another device between the look and the opening:
        # the opened node's own device number is not the one /sys gives for that name
        itself, node = self.plug(says='240:8')
        with self.assertRaisesRegex(OSError, "not the NIGHTSWORD RGB's lighting interface any more"):
            nightsword.Nightsword()
        self.assertEqual(self.pc.written(node) + self.pc.written(itself), [])
        self.assertEqual(self.opened, [str(self.pc.dev / node)])

    def test_a_name_that_went_to_another_device_as_it_was_opened_is_closed_unwritten(self):
        _, node = self.plug()
        real_open = os.open

        def swapped(path, flags):
            fd = real_open(path, flags)
            self.pc.unplug(AT)
            self.pc.plug(4, product='2b0c', interfaces=((0, A_KEYBOARD),), at='1-3.1')       # hidraw4 is a keyboard's now
            return fd
        with mock.patch.object(nightsword.Nightsword, '_open', staticmethod(lambda path: swapped(path, os.O_WRONLY))), \
                self.assertRaisesRegex(OSError, 'nothing was sent'):
            nightsword.Nightsword()
        self.assertEqual(self.pc.written(node), [])

    def test_a_mouse_whose_plug_in_cannot_be_told_is_not_written(self):
        _, node = self.plug(devnum=None)
        with self.assertRaisesRegex(OSError, 'which plug-in'):
            nightsword.Nightsword()
        self.assertEqual(self.pc.written(node), [])


@unittest.skipUnless(LINUX, ONLY_LINUX)
class UnpluggedTests(OnAMadeUpPC):
    def test_once_unplugged_or_plugged_again_the_old_handle_writes_nothing_more(self):
        itself, node = self.plug()
        mouse = self.mouse()
        mouse.send(bytes(12))
        self.pc.written(node)
        usb = self.pc.sys / 'devices' / 'usb1' / AT
        (usb / 'devnum').write_text('15\n')                  # the same socket, plugged again: a new plug-in
        with self.assertRaisesRegex(OSError, 'mouse unplugged'):
            mouse.send(bytes(12))
        with self.assertRaisesRegex(OSError, 'mouse unplugged'):
            mouse.close(restore=True)                        # no hand-back through a stale handle either
        self.assertIsNone(mouse.fd)
        self.assertEqual(self.pc.written(node) + self.pc.written(itself), [])
        self.pc.unplug(AT)
        gone = nightsword.Nightsword.__new__(nightsword.Nightsword)
        gone.usb, gone.devnum, gone.fd = str(usb), '11', None
        with self.assertRaisesRegex(OSError, 'mouse unplugged'):
            gone._plugged()

    def test_a_write_the_system_refuses_is_an_error_in_words(self):
        self.plug()
        mouse = self.mouse()
        with mock.patch.object(nightsword.os, 'write', side_effect=OSError(errno.ENODEV, 'No such device')), \
                self.assertRaisesRegex(OSError, r'writing to the NIGHTSWORD RGB failed \(No such device\)'):
            mouse.send(bytes(12))
        with mock.patch.object(nightsword.os, 'write', return_value=64), self.assertRaisesRegex(OSError, 'took 64 bytes of a report of 65'):
            mouse.send(bytes(12))


@unittest.skipUnless(LINUX, ONLY_LINUX)
class EngineTests(OnAMadeUpPC):
    """The engine's own seam (engine.Peripheral) on the made-up mouse: taken, lit, handed back
    for `onboard`, taken again, and taken again after it was pulled and plugged back."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(nightsword, 'time', time))      # the engine's worker waits on the real clock

    def is_open(self, device):
        """Whether the mouse is open once the opener's thread has ended. The thread is joined:
        nothing here waits by the clock (the long limits are for a test that has gone wrong)."""
        opener = device.opening
        if opener is not None:
            opener.join(60)
        self.assertIsNone(device.opening, 'the opener did not end')
        return device.dev is not None

    def next_reports(self, node, count=1):
        """The next `count` reports the mouse's node is written, waited for at the node itself."""
        import select
        reports = []
        while len(reports) < count:
            ready, _, _ = select.select([self.pc.readers[node]], [], [], 60)
            self.assertTrue(ready, f'the mouse was written {len(reports)} reports, and {count} were waited for')
            reports += self.pc.written(node)
        return reports

    def test_taken_lit_handed_back_for_onboard_and_taken_again(self):
        itself, node = self.plug()
        device = engine.Peripheral('mouse', nightsword.Nightsword)
        self.addCleanup(device.close, False)
        self.assertFalse(device.poll(0.0))
        self.assertTrue(self.is_open(device), device.reason)
        self.assertTrue(device.poll(0.1))
        self.assertEqual(self.pc.written(node), [SOFTWARE])
        device.submit(engine.pack_colors([(255.0, 0.0, 0.0), (0.0, 128.0, 0.0), (0.0, 0.0, 64.0), (9.0, 9.0, 9.0)], 1.0))
        self.assertEqual(self.next_reports(node), [colours((255, 0, 0), (0, 128, 0), (0, 0, 64), (9, 9, 9))])
        self.assertFalse(device.poll(0.2, wanted=False))             # `onboard` chosen
        self.assertEqual(self.pc.written(node), [HARDWARE])
        self.assertEqual(device.reason, 'onboard lighting selected; the app leaves it alone')
        self.assertFalse(device.healthy())
        device.poll(engine.RECONNECT_S + 0.2)                        # the theme chosen again
        self.assertTrue(self.is_open(device), device.reason)
        self.assertEqual(self.pc.written(node), [SOFTWARE])
        device.close(restore=True)                                   # the app stops
        self.assertEqual(self.pc.written(node), [HARDWARE])
        self.assertEqual(self.pc.written(itself), [])

    def test_pulled_and_plugged_back_it_is_dropped_and_taken_again(self):
        _, node = self.plug()
        device = engine.Peripheral('mouse', nightsword.Nightsword)
        self.addCleanup(device.close, False)
        device.poll(0.0)
        self.assertTrue(self.is_open(device), device.reason)
        self.pc.written(node)
        self.pc.unplug(AT)
        device.submit(bytes(12))
        device.out.join(60)                                          # its worker ends at the first report it will not write
        self.assertEqual(str(device.out.error), 'mouse unplugged')
        self.assertFalse(device.poll(1.0))                           # dropped, and not handed back through the stale handle
        self.assertEqual(device.reason, 'dropped: mouse unplugged')
        self.assertEqual(self.pc.written(node), [], 'nothing went through the stale handle')
        device.poll(1.0 + engine.RECONNECT_S)                        # still gone
        self.assertFalse(self.is_open(device))
        self.assertEqual(device.reason, 'NIGHTSWORD RGB mouse not plugged in')
        itself, back = self.plug(11, devnum='14')                    # plugged back: new nodes, a new plug-in
        device.poll(1.0 + 2 * engine.RECONNECT_S)
        self.assertTrue(self.is_open(device), device.reason)
        self.assertEqual(self.pc.written(back), [SOFTWARE])
        device.submit(bytes(12))
        self.assertEqual(self.next_reports(back), [colours((0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0))])
        self.assertEqual(self.pc.written(itself), [])

    def test_the_viewers_frame_carries_the_mouses_colours_as_they_were_sent(self):
        sent = bytes(range(1, 13))
        payloads = engine.FramePayloads(None, None, None, sent)
        telemetry = mock.Mock(light_outputs=lambda devices: [(True, None)] * len(devices))
        self.assertEqual(engine.light_frame((('mouse', 4),), payloads, telemetry), (b'\x01', sent))
        self.assertEqual(engine.light_frame((('mouse', 4),), engine.FramePayloads(None, None, None, None), telemetry), (b'\x00', bytes(12)))

    def test_the_mouse_takes_every_second_fan_frame_at_95_and_never_fewer_a_second_than_40(self):
        # 47.5 a second at the fans' 95, the rate the mouse takes; written out here
        self.assertEqual((engine.mouse_every(95), engine.mouse_every(36), engine.mouse_every(4), engine.mouse_every(120)), (2, 1, 1, 3))
        for fps in range(1, 121):
            self.assertGreaterEqual(fps / engine.mouse_every(fps), min(fps, 40), fps)


@unittest.skipUnless(LINUX, ONLY_LINUX)
class FrontTests(OnAMadeUpPC):
    def setUp(self):
        super().setUp()
        for name in ('SIGTERM', 'SIGHUP'):          # `show` takes both for its hand-back: put back what the test run had
            self.addCleanup(signal.signal, getattr(signal, name), signal.getsignal(getattr(signal, name)))

    def said(self, *argv, sleep=lambda seconds: None):
        lines = []
        return nightsword.main(list(argv), lines.append, sleep), '\n'.join(lines)

    def test_the_look_says_what_the_pc_says_and_opens_nothing(self):
        code, said = self.said()
        self.assertEqual(code, 1)
        self.assertIn("No NIGHTSWORD RGB's lighting interface is on this PC (USB 1b1c:1b5c, interface 1)", said)
        itself, lights = self.plug()
        code, said = self.said()
        self.assertEqual(code, 0)
        self.assertIn(f"its lighting interface is {self.pc.dev / lights} (interface 1; its description starts 06 42 ff 09 01)", said)
        self.assertIn(f'Its interface 0 is {self.pc.dev / itself} (starts 05 01 09 02 a1)', said)
        self.assertIn('The app never opens it.', said)
        self.assertIn('Nobody else holds it.', said)
        self.assertTrue(said.endswith('The app would light it. Nothing was opened and nothing was sent.'))
        self.pc.run(4242, 'OpenLinkHub')
        code, said = self.said()
        self.assertEqual(code, 2)
        self.assertIn("It is another program's, and the app leaves it alone while that stands: the hub service runs here", said)
        self.assertTrue(said.endswith('The app would not light it. Nothing was opened and nothing was sent.'))
        self.assertEqual(self.opened, [])
        self.assertEqual(self.pc.written(lights) + self.pc.written(itself), [])

    def test_a_node_the_user_may_not_open_is_said_with_what_lets_them(self):
        self.plug()
        with mock.patch.object(nightsword.os, 'access', return_value=False):
            code, said = self.said()
        self.assertEqual(code, 2)
        self.assertIn(f'This user may not open it yet: {mm700.RULE} lets them.', said)
        self.assertEqual(self.opened, [])

    def test_show_lights_the_four_in_the_colours_named_and_hands_back(self):
        itself, node = self.plug()
        code, said = self.said('show', '255,0,0', '0,255,0', '0,0,255', '255,255,255', '--seconds', '0.3')
        self.assertEqual(code, 0)
        frame = colours((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255))
        self.assertEqual(self.pc.written(node), [SOFTWARE, frame, frame, frame, HARDWARE])
        self.assertIn('Lit: front 255,0,0, scroll 0,255,0, logo 0,0,255, rear 255,255,255.', said)
        self.assertTrue(said.endswith('Handed back to its own lighting.'))
        self.assertEqual(self.pc.written(itself), [])

    def test_show_stopped_by_hand_still_hands_back(self):
        _, node = self.plug()

        def stopped(seconds):
            raise KeyboardInterrupt
        code, said = self.said('show', '9,9,9', '0,0,0', '0,0,0', '0,0,0', sleep=stopped)
        self.assertEqual(code, 0)
        self.assertEqual(self.pc.written(node), [SOFTWARE, colours((9, 9, 9), (0, 0, 0), (0, 0, 0), (0, 0, 0)), HARDWARE])

    def test_show_where_another_program_holds_the_mouse_says_who_and_sends_nothing(self):
        itself, node = self.plug()
        self.pc.run(4242, 'OpenLinkHub')
        code, said = self.said('show', '9,9,9', '0,0,0', '0,0,0', '0,0,0')
        self.assertEqual(code, 2)
        self.assertIn('the hub service runs here', said)
        self.assertEqual(self.pc.written(node) + self.pc.written(itself), [])


if __name__ == '__main__':
    unittest.main()

"""orchestratorgb/devices/nightsword.py, the NIGHTSWORD RGB mouse lit by the app itself, on a made-up PC:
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

What stays here: the mouse found by its ids, and what keeps a PC safe with it: interface 1
alone, found by its number whatever order the nodes come in, one that is not a maker's own
page never opened, interface 0 never opened or written through a whole life, no way in the
file to read a node and no report but its three, nothing opened while another program holds
it, and handed back (also by the engine). OnAMadeUpPC and the reports written out here are
shared with other files.
"""
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import unittest
from unittest import mock

from orchestratorgb.engine import engine
from orchestratorgb.devices import linkhub, nightsword
from tests.test_mm700 import A_KEYBOARD, A_MOUSE, OWN_PAGE, MadeUpPC
from tests.test_prop_wire import Clock

LINUX = sys.platform.startswith('linux')
ONLY_LINUX = 'the made-up node is a named pipe and the lock on it is a file lock: Linux has both'
ROOT = Path(__file__).resolve().parents[1]
AT = '1-5'                      # where the made-up mouse hangs: a made-up socket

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
        self.pc.plug(7)                                                                             # a mousepad: the same maker, another product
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

    def test_the_file_has_no_way_to_read_a_node_and_names_no_report_but_its_three(self):
        # read as text: nothing in it reads a node, asks one a control call or waits on one,
        # and the only commands it knows are the mode's two and the colours'
        source = (ROOT / 'orchestratorgb' / 'devices' / 'nightsword.py').read_text()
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


if __name__ == '__main__':
    unittest.main()

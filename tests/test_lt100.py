"""orchestratorgb/devices/lt100.py, the driver of the LT100 Smart Lighting Towers, on a made-up
PC: no towers, no node of /dev.

What is made up, and the driver pointed at it (its SYS and DEV, and the hub file's own
account of what runs on a PC, linkhub.LinuxDoor's SYS, PROC and UNITS), is the made-up PC
the mousepad's tests stand up (tests/test_mm700.py, MadeUpPC): a /sys and a /proc of plain
folders and files, and a pipe with a name where each node would be. The controller's one
interface is laid out as READ on a real PC, opening nothing: interface 0, whose description
starts with a maker's own page (06 c0 ff).

The reports are written out here and never taken from the driver. They are built from a
reading: what real towers do with them is not seen here.

What stays here: the controller found by its ids, and what keeps a PC safe with it: its one
interface, only if it is a maker's own page, opened for writing alone, no way in the file to
read a node, nothing opened while another program holds it, nothing written once it is
pulled, and handed back (also by the engine).
"""
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import time
import unittest
from unittest import mock

from orchestratorgb.engine import engine
from orchestratorgb.devices import linkhub, lt100
from tests.test_mm700 import A_KEYBOARD, A_MOUSE, OWN_PAGE, MadeUpPC
from tests.test_prop_wire import Clock

LINUX = sys.platform.startswith('linux')
ONLY_LINUX = 'the made-up node is a named pipe and the lock on it is a file lock: Linux has both'
ROOT = Path(__file__).resolve().parents[1]
AT = '1-7'                                          # where the made-up controller hangs: a made-up socket
ITS_PAGE = bytes.fromhex('06c0ff0901a101')          # READ: how the controller's interface 0 starts

SOFTWARE = bytes((0, 0x38, 0, 2)).ljust(65, b'\0')
HARDWARE = bytes((0, 0x38, 0, 1)).ljust(65, b'\0')
SHOW = bytes((0, 0x33, 0xFF)).ljust(65, b'\0')


def colour(which, first, count, values):
    """A colour report: 32 00, the first light, how many, the colour (0 red, 1 green, 2 blue)
    and its values, one a light."""
    return bytes((0, 0x32, 0, first, count, which, *values)).ljust(65, b'\0')


def frame(lights):
    """A frame as the controller takes it, for the kit's 54 lights, each (r, g, b): lit
    from the PC, every colour's lights 0 to 49 and 50 to 99, then every colour's 100 to
    107, the lights past the 54th dark, and shown."""
    def one(which, first, count):
        return [light[which] for light in lights[first:first + count]] + [0] * max(0, first + count - max(first, len(lights)))
    return ([SOFTWARE]
            + [colour(which, first, 50, one(which, first, 50)) for which in range(3) for first in (0, 50)]
            + [colour(which, 100, 8, [0] * 8) for which in range(3)]
            + [SHOW])


class OnAMadeUpPC(unittest.TestCase):
    def setUp(self):
        self.pc = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(self.pc.close)
        self.clock = Clock()
        self.opened = []
        real_open = lt100.LT100._open

        def opening(node):
            self.opened.append(node)
            return real_open(node)
        for holder, name, value in ((lt100.LT100, 'SYS', str(self.pc.sys)), (lt100.LT100, 'DEV', str(self.pc.dev)),
                                    (lt100.LT100, '_open', staticmethod(opening)),
                                    (linkhub.LinuxDoor, 'SYS', str(self.pc.sys)), (linkhub.LinuxDoor, 'PROC', str(self.pc.proc)),
                                    (linkhub.LinuxDoor, 'UNITS', (str(self.pc.units),)), (lt100, 'time', self.clock)):
            self.enterContext(mock.patch.object(holder, name, value))
        self.enterContext(mock.patch('builtins.print'))

    def plug(self, number=7, start=ITS_PAGE, devnum='9', says='0:0'):
        """The controller: its one interface, and the node's name."""
        return self.pc.plug(number, product='0c23', interfaces=((0, start),), devnum=devnum, at=AT, says=says)[0]

    def towers(self):
        towers = lt100.LT100()
        self.addCleanup(towers.close, False)
        return towers


@unittest.skipUnless(LINUX, ONLY_LINUX)
class FindingTests(OnAMadeUpPC):
    def test_the_lighting_interface_is_interface_0_of_the_controllers_two_ids_and_no_other_node(self):
        self.pc.plug(3, product='1bc9', interfaces=((0, A_KEYBOARD), (1, OWN_PAGE)), at='1-6.4.1')     # the same maker's mousepad
        self.pc.plug(5, vendor='1b1d', product='0c23', interfaces=((0, ITS_PAGE),), at='1-2')          # the ids' product, another maker
        self.assertIsNone(lt100.LT100.find())
        node = self.plug()
        name, described, usb = lt100.LT100.find()
        self.assertEqual(name, node)
        self.assertEqual(Path(described).parent.name, f'{AT}:1.0')
        self.assertEqual(Path(usb).name, AT)

    def test_an_interface_0_that_is_not_a_makers_own_page_is_never_opened(self):
        for start in (A_MOUSE, A_KEYBOARD, bytes.fromhex('050c0901a101'), b'\x06\xc0', b'', None):
            with self.subTest(start=start):
                self.plug(start=start)
                with self.assertRaisesRegex(OSError, "does not describe itself as a maker's own page"):
                    lt100.LT100()
                self.assertEqual(self.opened, [])
                self.pc.unplug(AT)


@unittest.skipUnless(LINUX, ONLY_LINUX)
class TakingTests(OnAMadeUpPC):
    def test_it_is_taken_with_one_report_and_a_pause_and_opened_for_writing_alone(self):
        node = self.plug()
        towers = self.towers()
        self.assertEqual(self.opened, [str(self.pc.dev / node)])
        self.assertEqual(self.pc.written(node), [SOFTWARE])
        self.assertEqual(self.clock.now, 1000.0 + 0.001 + 0.05)     # written out: a change to the pauses fails here
        self.assertEqual(towers.path, str(self.pc.dev / node))

    def test_a_frame_is_eleven_reports_each_light_in_its_place(self):
        node = self.plug()
        towers = self.towers()
        self.pc.written(node)
        lights = [(light, 60 + light, 120 + light) for light in range(54)]     # every light its own three values
        before = self.clock.now
        towers.send(bytes(value for light in lights for value in light))
        self.assertEqual(self.pc.written(node), frame(lights))
        self.assertEqual(round(self.clock.now - before, 6), 11 * 0.001)

    def test_a_frame_of_another_size_is_refused_and_nothing_is_written(self):
        node = self.plug()
        towers = self.towers()
        self.pc.written(node)
        for size in (0, 3, 159, 165, 324):
            with self.subTest(size=size), self.assertRaisesRegex(ValueError, '54 lights: 162 bytes'):
                towers.send(bytes(size))
        self.assertEqual(self.pc.written(node), [])

    def test_the_file_has_no_way_to_read_a_node(self):
        # read as text: nothing in it reads a node, asks one a control call or waits on one
        source = (ROOT / 'orchestratorgb' / 'devices' / 'lt100.py').read_text()
        outside_the_words = source.split('"""')[2::2]           # what is code: every second piece after the top's words
        code = '\n'.join(line.split('#')[0] for piece in outside_the_words for line in piece.splitlines())
        for word in ('os.read', 'O_RDWR', 'O_RDONLY', 'select', 'ioctl', '.recv', 'os.pread', 'os.readv'):
            self.assertNotIn(word, code)
        self.assertEqual(re.findall(r'os\.open\(([^)]*)\)', code), ['node, os.O_WRONLY'])
        self.assertNotRegex(code, r'(?<![\w.])open\(')

    def test_handed_back_it_is_told_to_light_itself_and_closed_and_only_when_asked(self):
        node = self.plug()
        towers = self.towers()
        self.pc.written(node)
        towers.close(restore=True)
        self.assertEqual(self.pc.written(node), [HARDWARE, SHOW])
        self.assertIsNone(towers.fd)
        towers.close(restore=True)                           # closed already: nothing more
        again = self.towers()
        self.pc.written(node)
        again.close(restore=False)
        self.assertEqual(self.pc.written(node), [])


@unittest.skipUnless(LINUX, ONLY_LINUX)
class RefusingTests(OnAMadeUpPC):
    def refused(self, words):
        with self.assertRaisesRegex(OSError, words) as error:
            lt100.LT100()
        self.assertEqual(self.opened, [], 'nothing of the towers was opened')
        return str(error.exception)

    def test_while_a_hub_service_runs_nothing_of_the_towers_is_opened(self):
        node = self.plug()
        self.pc.run(4242, 'OpenLinkHub-rgb')
        said = self.refused("another program's on this PC")
        self.assertIn('the hub service runs here (OpenLinkHub-rgb, process 4242)', said)
        self.assertEqual(self.pc.written(node), [])

    def test_while_a_hub_service_is_set_to_start_with_the_pc_they_are_not_opened_either(self):
        self.plug()
        self.pc.unit_starts_with_the_pc()
        self.assertIn('the hub service is set to start with this PC', self.refused("another program's on this PC"))

    def test_while_another_program_has_the_node_open_for_writing_they_are_not_opened(self):
        node = self.plug()
        self.pc.run(777, 'some-tool', opened=[(str(self.pc.dev / node), os.O_RDWR)])
        self.assertIn('another program has it open for writing (some-tool, process 777)', self.refused("another program's"))

    def test_two_of_this_projects_programs_never_light_one_controller(self):
        node = self.plug()
        first = self.towers()
        self.pc.written(node)
        with self.assertRaisesRegex(OSError, 'held by another program of this project'):
            lt100.LT100()
        self.assertEqual(self.pc.written(node), [], 'the second sent nothing')
        first.send(bytes(162))                               # and the first goes on
        self.assertEqual(len(self.pc.written(node)), 11)
        first.close(restore=False)
        self.towers()                                        # the lock went with the first

    def test_a_node_the_user_may_not_open_names_what_lets_them(self):
        self.plug()
        with mock.patch.object(lt100.LT100, '_open', staticmethod(mock.Mock(side_effect=PermissionError(13, 'Permission denied')))), \
                self.assertRaisesRegex(OSError, r'this user may not open .*install-hardware\.sh'):
            lt100.LT100()

    def test_a_node_that_is_not_the_one_sys_described_is_closed_unwritten(self):
        node = self.plug(says='240:8')
        with self.assertRaisesRegex(OSError, "not the LT100's lighting interface any more"):
            lt100.LT100()
        self.assertEqual(self.pc.written(node), [])
        self.assertEqual(self.opened, [str(self.pc.dev / node)])

    def test_a_name_that_went_to_another_device_as_it_was_opened_is_closed_unwritten(self):
        node = self.plug()
        real_open = os.open

        def swapped(path, flags):
            fd = real_open(path, flags)
            self.pc.unplug(AT)
            self.pc.plug(7, product='2b0c', interfaces=((0, A_KEYBOARD),), at='1-3.1')       # its name is a keyboard's now
            return fd
        with mock.patch.object(lt100.LT100, '_open', staticmethod(lambda path: swapped(path, os.O_WRONLY))), \
                self.assertRaisesRegex(OSError, 'nothing was sent'):
            lt100.LT100()
        self.assertEqual(self.pc.written(node), [])

    def test_a_controller_whose_plug_in_cannot_be_told_is_not_written(self):
        node = self.plug(devnum=None)
        with self.assertRaisesRegex(OSError, 'which plug-in'):
            lt100.LT100()
        self.assertEqual(self.pc.written(node), [])

    def test_pulled_between_two_frames_nothing_more_is_written_through_the_old_handle(self):
        node = self.plug()
        towers = self.towers()
        self.pc.written(node)
        self.pc.unplug(AT)
        with self.assertRaisesRegex(OSError, 'light towers unplugged'):
            towers.send(bytes(162))
        with self.assertRaisesRegex(OSError, 'light towers unplugged'):
            towers.close(restore=True)
        self.assertEqual(self.pc.written(node), [])
        self.assertIsNone(towers.fd)


@unittest.skipUnless(LINUX, ONLY_LINUX)
class FrontTests(OnAMadeUpPC):
    def setUp(self):
        super().setUp()
        for name in ('SIGTERM', 'SIGHUP'):                   # show sets them to leave through the hand-back: put back after
            self.addCleanup(signal.signal, getattr(signal, name), signal.getsignal(getattr(signal, name)))

    def test_with_nothing_it_says_what_the_pc_says_and_opens_nothing(self):
        said = []
        self.assertEqual(lt100.main([], say=said.append), 1)
        self.assertIn('No LT100', said[0])
        self.plug()
        said.clear()
        with mock.patch.object(lt100.os, 'access', lambda path, mode: False):
            self.assertEqual(lt100.main([], say=said.append), 2)
        self.assertIn('may not open it yet: sudo bash deploy/install-hardware.sh', '\n'.join(said))
        self.assertEqual(self.opened, [])

    def test_show_lights_the_lights_asked_for_over_the_rest_and_hands_them_back(self):
        node = self.plug()
        said = []
        self.assertEqual(lt100.main(['show', '255,0,0', '--lights', '0,26-27', '--over', '20,20,20', '--seconds', '0.1'],
                                    say=said.append, sleep=lambda seconds: None), 0)
        lights = [(255, 0, 0) if light in (0, 26, 27) else (20, 20, 20) for light in range(54)]
        self.assertEqual(self.pc.written(node), [SOFTWARE, *frame(lights), HARDWARE, SHOW])
        self.assertIn('The first frame, 11 reports, took 11.0 ms to write.', said)
        self.assertEqual(said[-1], 'Handed back to their own lighting.')

    def test_a_kill_or_a_closed_terminal_stops_show_through_the_hand_back(self):
        # a held test frame is ended by a stop: the signal lands in show's wait, and the towers are handed back
        for name in ('SIGTERM', 'SIGHUP'):
            with self.subTest(signal=name):
                node = self.plug()
                said = []
                self.assertEqual(lt100.main(['show', '255,0,0', '--seconds', '86400'], say=said.append,
                                            sleep=lambda seconds: signal.raise_signal(getattr(signal, name))), 0)
                self.assertEqual(self.pc.written(node), [SOFTWARE, *frame([(255, 0, 0)] * 54), HARDWARE, SHOW])
                self.assertEqual(said[-1], 'Handed back to their own lighting.')
                self.pc.unplug(AT)

    def test_towers_it_cannot_take_are_said_and_not_handed_back(self):
        said = []
        self.assertEqual(lt100.main(['show', '255,0,0'], say=said.append, sleep=lambda seconds: None), 2)
        self.assertEqual(said, ['LT100 light towers not plugged in'])
        self.assertEqual(self.opened, [])

    def test_marks_put_single_lights_in_colours_of_their_own(self):
        node = self.plug()
        self.assertEqual(lt100.main(['show', '20,20,20', '--lights', '0-26', '--mark', '0=255,0,0', '--mark', '53=0,0,255',
                                     '--seconds', '0.1'], say=lambda line: None, sleep=lambda seconds: None), 0)
        lights = [(20, 20, 20)] * 27 + [(0, 0, 0)] * 27
        lights[0], lights[53] = (255, 0, 0), (0, 0, 255)
        self.assertEqual(self.pc.written(node), [SOFTWARE, *frame(lights), HARDWARE, SHOW])

    def test_lights_out_of_the_kit_are_refused_before_anything_is_opened(self):
        self.plug()
        for asked in (['--lights', '54'], ['--lights', '0-54'], ['--lights', '-1'], ['--lights', 'x'],
                      ['--mark', '54=255,0,0'], ['--mark', '0-1=255,0,0'], ['--mark', '0'], ['--mark', '0=256,0,0']):
            with self.subTest(asked=asked), mock.patch('sys.stderr'), self.assertRaises(SystemExit):
                lt100.main(['show', '255,0,0', *asked])
        self.assertEqual(self.opened, [])


@unittest.skipUnless(LINUX, ONLY_LINUX)
class EngineTests(OnAMadeUpPC):
    """The engine's own seam (engine.Peripheral) on the made-up towers: taken, lit, handed
    back for `onboard`, and taken again."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.object(lt100, 'time', time))       # the engine's worker waits on the real clock

    def is_open(self, device):
        """Whether the towers are open once the opener's thread has ended. The thread is
        joined: nothing here waits by the clock (the long limit is for a test gone wrong)."""
        opener = device.opening
        if opener is not None:
            opener.join(60)
        self.assertIsNone(device.opening, 'the opener did not end')
        return device.dev is not None

    def next_reports(self, node, count):
        """The next `count` reports the node is written, waited for at the node itself."""
        import select
        reports = []
        while len(reports) < count:
            ready, _, _ = select.select([self.pc.readers[node]], [], [], 60)
            self.assertTrue(ready, f'the towers were written {len(reports)} reports, and {count} were waited for')
            reports += self.pc.written(node)
        return reports

    def test_taken_lit_handed_back_for_onboard_and_taken_again(self):
        node = self.plug()
        device = engine.Peripheral('light-towers', lt100.LT100)
        self.addCleanup(device.close, False)
        self.assertFalse(device.poll(0.0))
        self.assertTrue(self.is_open(device), device.reason)
        self.assertEqual(self.pc.written(node), [SOFTWARE])
        lights = [(255.0, 0.0, 0.0)] * 27 + [(0.0, 0.0, 64.0)] * 27
        device.submit(engine.pack_colors(lights, 1.0))
        self.assertEqual(self.next_reports(node, 11), frame([(255, 0, 0)] * 27 + [(0, 0, 64)] * 27))
        self.assertFalse(device.poll(0.2, wanted=False))     # `onboard` chosen
        self.assertEqual(self.pc.written(node), [HARDWARE, SHOW])
        device.poll(engine.RECONNECT_S + 0.2)                # the theme chosen again
        self.assertTrue(self.is_open(device), device.reason)
        self.assertEqual(self.pc.written(node), [SOFTWARE])
        device.close(restore=True)                           # the app stops
        self.assertEqual(self.pc.written(node), [HARDWARE, SHOW])


if __name__ == '__main__':
    unittest.main()

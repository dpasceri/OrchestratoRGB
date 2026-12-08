"""The Linux way to a hub (linkhub.LinuxDoor) on a made-up PC: no hub, no node of /dev.

Three things are made up, and the door is pointed at them (its SYS, PROC, DEV and UNITS,
and its one call that opens a node):

- what a PC says of itself: a /sys and a /proc of plain folders and files, laid out as
  a real PC's were read (READ below; nothing was opened for it);
- a node: a pair of sockets that keep every write whole, as a hidraw node keeps a report
  whole. The door holds one end and uses it as it would use the node: the same write,
  the same poll, the same read. Behind the other end a thread is the system and the hub
  together (MadeUpNode);
- the hub: the hub file's own made-up hub (tests/test_linkhub.py, MadeUpHub), which says
  there which of its replies were heard and which are built.

BUILT, all of it, where it says what Linux does with a node: that the report number is
taken off a write, that a read gives 512 bytes with nothing in front, that a read of an
empty node does not wait. The door has been tried on one real hub, on a PC running
Linux (docs/windows/hub.md, "The Linux way to a hub").
"""
import json
import os
from pathlib import Path
import signal
import socket
import sys
import tempfile
import threading
import unittest
from unittest import mock

from ledlab import keeper, linkhub
from test_linkhub import A_SPEEDS, A_TEMPERATURES, B_SPEEDS, B_TEMPERATURES, HUB_A, HUB_B, QUESTIONS, SERIAL_A, SERIAL_B, MadeUpHub

LINUX = sys.platform.startswith('linux')
ONLY_LINUX = "the Linux way to a hub uses what only Linux has: poll, a lock on a file, sockets that keep a write whole"

# READ: the hub's own description of its reports, as a real PC keeps it in /sys for its
# hub's control interface: 512 bytes in, 512 out, no report number.
DESCRIPTION = bytes.fromhex('0642ff0901a10109011580257f7508960002810209011580257f750896000291' '02c0')
# READ there too: its second interface, which gives 32 bytes and takes none.
SECOND_DESCRIPTION = bytes.fromhex('0642ff0902a10109011580257f750895208102c0')
# BUILT: a device whose reports carry a number, 8 bytes in under number 1 and 32 out under number 2.
NUMBERED = bytes.fromhex('05010906a101' '8501' '7508' '9508' '8102' '8502' '7508' '9520' '9102' 'c0')
TCP_HEAD = '  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n'
A_FANS, B_FANS = [1, 2, 3, 4], [1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16]


class MadeUpPC:
    """What a PC says of itself, in a folder: the devices plugged in (/sys), the programs
    that run and the ports listened on (/proc), the units set to start with it."""

    def __init__(self, folder):
        self.sys, self.proc, self.dev, self.units = (Path(folder) / name for name in ('sys', 'proc', 'dev', 'units'))
        for each in (self.sys / 'class' / 'hidraw', self.proc / 'net', self.dev, self.units):
            each.mkdir(parents=True)
        (self.proc / 'net' / 'tcp').write_text(TCP_HEAD)
        self.run(1, 'systemd')

    def plug(self, number, serial, vendor='1b1c', product='0c3f', descriptions=(DESCRIPTION, SECOND_DESCRIPTION)):
        """A USB device: a node for each of its interfaces, the first one hidraw<number>.
        Laid out as /sys lays a real one out: the node's `device` is its HID device, above
        that is the USB interface with its number, above that the USB device with the ids
        and the serial. The first node's path comes back."""
        usb = self.sys / 'devices' / 'usb1' / f'1-{number}'
        usb.mkdir(parents=True)
        (usb / 'idVendor').write_text(vendor + '\n')
        (usb / 'idProduct').write_text(product + '\n')
        if serial:
            (usb / 'serial').write_text(serial + '\n')
        for interface, description in enumerate(descriptions):
            name = f'hidraw{number + interface}'
            described = usb / f'1-{number}:1.{interface}' / f'0003:{vendor.upper()}:{product.upper()}.{number + interface:04X}'
            (described / 'hidraw' / name).mkdir(parents=True)
            (described.parent / 'bInterfaceNumber').write_text(f'{interface:02x}\n')
            if description is not None:
                (described / 'report_descriptor').write_bytes(description)
            os.symlink(described, described / 'hidraw' / name / 'device')
            os.symlink(described / 'hidraw' / name, self.sys / 'class' / 'hidraw' / name)
        return str(self.dev / f'hidraw{number}')

    def run(self, pid, name, argv=None, opened=(), flags_said=True):
        """A running program: its name, its command line, and the files it has open, each
        (path, the flags it was opened with)."""
        folder = self.proc / str(pid)
        (folder / 'fd').mkdir(parents=True)
        (folder / 'fdinfo').mkdir()
        (folder / 'comm').write_text(name + '\n')
        (folder / 'cmdline').write_bytes('\0'.join(argv or [name]).encode() + b'\0')
        for at, (path, flags) in enumerate(opened, 3):
            os.symlink(path, folder / 'fd' / str(at))
            if flags_said:
                (folder / 'fdinfo' / str(at)).write_text(f'pos:\t0\nflags:\t0{flags:o}\nmnt_id:\t26\nino:\t614\n')

    def socket(self, port, state='0A', table='tcp'):
        """One line in the PC's table of sockets; the state 0A is one that listens."""
        local = '0100007F' if table == 'tcp' else '00000000000000000000000001000000'
        far = '00000000' if table == 'tcp' else 32 * '0'
        with open(self.proc / 'net' / table, 'a') as file:
            if table != 'tcp' and not file.tell():
                file.write(TCP_HEAD)
            file.write(f'   0: {local}:{port:04X} {far}:0000 {state} 00000000:00000000 00:00000000 00000000   997        0 15348 1\n')

    def unit_runs(self, pid=1963):
        folder = self.sys / 'fs' / 'cgroup' / 'system.slice' / 'OpenLinkHub.service'
        folder.mkdir(parents=True)
        (folder / 'cgroup.procs').write_text(f'{pid}\n')

    def unit_starts_with_the_pc(self):
        (self.units / 'multi-user.target.wants').mkdir()
        os.symlink('/etc/systemd/system/OpenLinkHub.service', self.units / 'multi-user.target.wants' / 'OpenLinkHub.service')


class MadeUpNode:
    """A made-up hidraw node with a made-up hub behind it.

    open() gives the door one end of a pair of sockets, set not to wait as the door asks
    of a node. The thread behind the other end takes each write whole; a write of 513
    bytes with a zero in front it hands to the hub, as Linux hands a hub the 512 behind
    the report number, and anything else it keeps in `strange` and does not answer. What
    the hub answers it writes back as `shape` makes it: 512 bytes with nothing in front,
    unless a test wants a system that reads otherwise than the door thinks. `unasked`
    replies lie in the node before anything is written, as when another program drives
    the hub."""

    def __init__(self, hub, shape=lambda reply: reply, unasked=0):
        self.hub, self.shape, self.unasked = hub, shape, unasked
        self.strange, self.flags, self.fault = [], [], None
        self._far = self._thread = None

    def open(self, flags):
        self.done()                                 # a node opened again: what stood behind its last opening has ended
        near, far = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        near.setblocking(False)
        self.flags.append(flags)
        for _ in range(self.unasked):
            far.send(bytes((0, 0, 6, 0)).ljust(linkhub.REPORT, b'\0'))
        self._far = far
        self._thread = threading.Thread(target=self._serve, args=(far,), daemon=True)
        self._thread.start()
        return near.detach()

    def _serve(self, far):
        try:
            while True:
                written = far.recv(4096)
                if not written:                     # the door closed its end
                    return
                if len(written) != linkhub.OUT or written[0] != 0:
                    self.strange.append(written)
                    continue
                self.hub.send(written)
                while self.hub.waiting:
                    far.send(self.shape(self.hub.waiting.popleft()))
        except OSError:                             # the test is over: the far end was shut
            pass
        except Exception as error:                  # a fault of the made-up hub's: the test says it
            self.fault = error

    def done(self):
        """The thread has ended and what the hub was sent can be read: called when the
        door is closed, and again when the test is over."""
        if self._far is not None:
            try:
                self._far.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._thread.join()
            self._far.close()
            self._far = None
        if self.fault is not None:
            raise self.fault


class PlainFile:
    """A made-up node that is a plain file: two opens of it are two opens of one thing, as
    of a real node, so the lock a door takes on it is the real lock."""

    def __init__(self, path):
        self.path = path
        Path(path).touch()

    def open(self, flags):
        return os.open(self.path, flags)

    def done(self):
        pass


class Clock:
    """A clock that only moves when someone waits by it, as the keeper's own tests have one."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def wait(self, seconds):
        self.now += seconds


@unittest.skipUnless(LINUX, ONLY_LINUX)
class OnAMadeUpPC(unittest.TestCase):
    """What every test here stands on: the door pointed at a made-up PC, and every open of
    a node kept in `opened`. A node that was not made up cannot be opened at all."""

    def setUp(self):
        self.pc = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        self.nodes, self.opened = {}, []
        for name, value in (('SYS', str(self.pc.sys)), ('PROC', str(self.pc.proc)), ('DEV', str(self.pc.dev)),
                            ('UNITS', (str(self.pc.units),)), ('_open', staticmethod(self.open))):
            self.enterContext(mock.patch.object(linkhub.LinuxDoor, name, value))
        # A made-up hub answers at once; under a loaded PC its thread may come late. No test waits on a clock for an answer.
        self.enterContext(mock.patch.object(linkhub.Hub, 'ANSWER', 30.0))

    def open(self, node, flags):
        self.opened.append((node, flags))
        return self.nodes[node].open(flags)

    def plug(self, number, serial, hub, **more):
        """A hub plugged in, with a made-up node and the made-up hub behind it."""
        path = self.pc.plug(number, serial)
        self.nodes[path] = MadeUpNode(hub, **more)
        self.addCleanup(self.nodes[path].done)
        return self.nodes[path]

    def hub_a(self, **more):
        return self.plug(4, SERIAL_A, MadeUpHub(HUB_A, A_SPEEDS, A_TEMPERATURES), **more)

    def hub_b(self, **more):
        return self.plug(8, SERIAL_B, MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES), **more)

    def hub_at(self, serial, **more):
        """A Hub over the Linux door that does not wait: no listening first, no settling."""
        return linkhub.Hub(linkhub.door(serial), listen=0, sleep=lambda seconds: None, **more)

    def refused(self, serial=SERIAL_A, kind=linkhub.Held):
        with self.assertRaises(kind) as refusal:
            linkhub.LinuxDoor(serial)
        self.assertEqual(self.opened, [], 'a door that refuses has opened nothing')
        return str(refusal.exception)


class ReportSizeTests(unittest.TestCase):
    def test_the_hubs_own_description_says_512_in_512_out_and_no_report_number(self):
        self.assertEqual(linkhub.report_sizes(DESCRIPTION), (512, 512, False))
        self.assertEqual((linkhub.REPORT, linkhub.OUT), (512, 513))

    def test_its_second_interface_gives_32_and_takes_nothing(self):
        self.assertEqual(linkhub.report_sizes(SECOND_DESCRIPTION), (32, 0, False))

    def test_a_device_whose_reports_carry_a_number_is_told_apart(self):
        self.assertEqual(linkhub.report_sizes(NUMBERED), (8, 32, True))

    def test_a_description_cut_short_is_refused(self):
        for cut in (DESCRIPTION[:17], DESCRIPTION[:-3] + b'\xfe', DESCRIPTION[:-1] + bytes((0xFE, 9, 0, 1, 2))):
            with self.assertRaises(ValueError):
                linkhub.report_sizes(cut)
        self.assertEqual(linkhub.report_sizes(DESCRIPTION[:-1] + bytes((0xFE, 2, 0, 1, 2, 0xC0))), (512, 512, False))     # a long item, whole
        self.assertEqual(linkhub.report_sizes(b''), (0, 0, False))


class FindingTests(OnAMadeUpPC):
    def test_every_hub_is_found_by_its_ids_with_its_serial_and_nothing_is_opened(self):
        self.hub_b()
        self.hub_a()
        self.pc.plug(12, 'F5001B1CMADEUPKEYBOARD', product='2b0c')              # another device of the same maker
        self.pc.plug(16, 'MADEUPOTHERMAKER', vendor='046d')                     # the same product number, another maker
        self.assertEqual(linkhub.LinuxDoor.find(), {SERIAL_A: str(self.pc.dev / 'hidraw4'), SERIAL_B: str(self.pc.dev / 'hidraw8')})
        self.assertEqual(self.opened, [])

    def test_only_the_control_interface_is_a_hubs_node(self):
        self.hub_a()
        self.assertTrue((self.pc.sys / 'class' / 'hidraw' / 'hidraw5').exists())     # its second interface is there
        self.assertEqual(list(linkhub.LinuxDoor.find().values()), [str(self.pc.dev / 'hidraw4')])

    def test_a_hub_that_gives_no_serial_is_not_listed(self):
        self.pc.plug(4, None)
        self.assertEqual(linkhub.LinuxDoor.find(), {})

    def test_a_pc_with_no_such_nodes_has_no_hub(self):
        with mock.patch.object(linkhub.LinuxDoor, 'SYS', str(self.pc.sys / 'nothing here')):
            self.assertEqual(linkhub.LinuxDoor.find(), {})

    def test_the_system_picks_the_door(self):
        self.hub_a()
        with mock.patch.object(sys, 'platform', 'linux'):
            self.assertEqual(list(linkhub.hubs()), [SERIAL_A])
            way = linkhub.door('7a')
            self.addCleanup(way.close)
            self.assertIsInstance(way, linkhub.LinuxDoor)
            self.assertEqual((way.serial, way.writes), (SERIAL_A, True))
        with mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.object(linkhub.WindowsDoor, 'find', classmethod(lambda cls: {SERIAL_B: 'a path'})):
            self.assertEqual(linkhub.hubs(), {SERIAL_B: 'a path'})
        with mock.patch.object(sys, 'platform', 'darwin'):
            with self.assertRaises(NotImplementedError):
                linkhub.hubs()
            with self.assertRaises(NotImplementedError):
                linkhub.door('7a')
            said = []
            self.assertEqual(linkhub.main(['ask'], say=said.append), 2)
            self.assertIn('Windows and for Linux', said[0])

    def test_a_hub_is_picked_by_its_serial_and_never_by_the_order(self):
        self.hub_a()
        self.hub_b()
        for nothing_said in ('', 'ZZ'):
            with self.assertRaises(LookupError):
                linkhub.LinuxDoor(nothing_said)
        self.assertEqual(self.opened, [])


class HeldTests(OnAMadeUpPC):
    """Before a door for writing opens anything, the PC is asked who else holds the hub."""

    def setUp(self):
        super().setUp()
        self.node = self.hub_a()
        self.path = str(self.pc.dev / 'hidraw4')

    def test_on_a_pc_with_nothing_else_the_door_opens_for_reading_and_writing_and_does_not_wait(self):
        self.assertEqual(linkhub.LinuxDoor.held(self.path), [])
        way = linkhub.LinuxDoor('7A')
        self.addCleanup(way.close)
        self.assertEqual(self.opened, [(self.path, os.O_RDWR | os.O_NONBLOCK)])
        self.assertEqual((way.serial, way.node, way.writes), (SERIAL_A, self.path, True))

    def test_the_hub_service_running_is_told_by_its_programs_name(self):
        self.pc.run(1963, 'OpenLinkHub-rgb', ['/opt/OpenLinkHub/rgb-pacing/OpenLinkHub-rgb'])     # as a real PC shows it
        said = self.refused()
        self.assertIn('the hub service runs here (OpenLinkHub-rgb, process 1963)', said)
        self.assertIn('nothing of it was opened', said)
        self.assertIn('7A00...0041', said)
        self.assertNotIn(SERIAL_A, said)

    def test_and_by_the_program_it_was_started_as_when_its_name_says_otherwise(self):
        self.pc.run(77, 'main', ['/opt/OpenLinkHub/OpenLinkHub', '--quiet'])
        self.assertIn('the hub service runs here (main, process 77)', self.refused())

    def test_its_unit_running_is_enough_when_no_program_of_its_name_shows(self):
        self.pc.unit_runs()
        self.assertIn("the hub service's unit is running (OpenLinkHub.service)", self.refused())

    def test_so_is_something_listening_on_its_port(self):
        self.pc.socket(27003)
        self.assertIn("something listens on the hub service's port (27003)", self.refused())

    def test_also_when_it_listens_the_newer_way(self):
        self.pc.socket(27003, table='tcp6')
        self.assertIn("something listens on the hub service's port (27003)", self.refused())

    def test_another_port_or_a_socket_that_does_not_listen_is_no_reason(self):
        self.pc.socket(27004)                       # the hub service's other door is not its REST
        self.pc.socket(27003, state='01')           # a socket that is talking, not listening
        self.pc.socket(6743, table='tcp6')
        self.assertEqual(linkhub.LinuxDoor.held(self.path), [])

    def test_a_hub_service_set_to_start_with_the_pc_is_a_reason_though_it_does_not_run_now(self):
        self.pc.unit_starts_with_the_pc()
        self.assertIn('the hub service is set to start with this PC (OpenLinkHub.service)', self.refused())

    def test_every_reason_found_is_said(self):
        self.pc.run(1963, 'OpenLinkHub')
        self.pc.unit_runs()
        self.pc.socket(27003)
        self.pc.unit_starts_with_the_pc()
        self.pc.run(4242, 'python3', ['python3', '-m', 'ledlab.keeper'], opened=[(self.path, os.O_RDWR | os.O_NONBLOCK)])
        self.assertEqual(linkhub.LinuxDoor.held(self.path), [
            'the hub service runs here (OpenLinkHub, process 1963)',
            'another program has it open for writing (python3, process 4242)',
            'the hub service is set to start with this PC (OpenLinkHub.service)'])      # its unit and its port say nothing new

    def test_a_program_that_has_the_node_open_for_writing_is_a_reason(self):
        self.pc.run(4242, 'python3', opened=[('/dev/null', os.O_RDWR), (self.path, os.O_WRONLY)])
        self.assertIn('another program has it open for writing (python3, process 4242)', self.refused())

    def test_a_program_that_only_listens_to_the_node_is_not(self):
        # as a real PC's app listens to its hub's replies: flags 02104000 there
        self.pc.run(4242, 'python3', opened=[(self.path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)])
        self.pc.run(4243, 'python3', opened=[(str(self.pc.dev / 'hidraw5'), os.O_RDWR)])     # the hub's other node, and another node
        self.assertEqual(linkhub.LinuxDoor.held(self.path), [])

    def test_a_program_that_has_it_open_and_does_not_say_how_is_taken_for_one_that_writes(self):
        self.pc.run(4242, 'strange', opened=[(self.path, os.O_RDONLY)], flags_said=False)
        self.assertIn('open for writing (strange, process 4242)', self.refused())

    def test_a_pc_that_does_not_say_what_runs_on_it_is_a_reason(self):
        with mock.patch.object(linkhub.LinuxDoor, 'PROC', str(self.pc.proc / 'nothing here')):
            self.assertIn('it cannot be told whether another program holds the hub', self.refused())

    def test_a_refusal_is_the_busy_every_caller_already_leaves_a_hub_alone_for(self):
        self.pc.run(1963, 'OpenLinkHub')
        self.assertTrue(issubclass(linkhub.Held, linkhub.Busy))
        said = []
        code = linkhub.main(['colour', '--hub', '7A', '--listen', '0'], say=said.append, sleep=lambda seconds: None)
        self.assertEqual(code, 2)
        self.assertIn("another program's on this PC", said[0])
        self.assertEqual(self.opened, [])
        self.node.done()
        self.assertEqual(self.node.hub.log, [])

    def test_ask_says_it_for_every_hub_and_opens_none(self):
        self.hub_b()
        self.pc.run(1963, 'OpenLinkHub')
        said = []
        self.assertEqual(linkhub.main(['ask'], say=said.append, sleep=lambda seconds: None), 2)
        self.assertEqual(self.opened, [])
        self.assertEqual([line[:8] for line in said], ['=== hub ', "  hub 7A", '=== hub ', "  hub B4"])
        self.assertTrue(all('the hub service runs here' in line for line in said[1::2]))

    def test_a_door_for_listening_only_opens_beside_the_hub_service_and_cannot_send(self):
        self.pc.run(1963, 'OpenLinkHub')
        self.node.unasked = 2
        way = linkhub.LinuxDoor('7A', write=False)
        self.addCleanup(way.close)
        self.assertEqual(self.opened, [(self.path, os.O_RDONLY | os.O_NONBLOCK)])
        self.assertEqual([len(way.receive(1.0)), len(way.receive(1.0))], [512, 512])
        self.assertIsNone(way.receive(0))
        with self.assertRaises(OSError):
            way.send(linkhub.packet(linkhub.FIRMWARE))
        way.close()
        self.node.done()
        self.assertEqual((self.node.hub.log, self.node.strange), ([], []))

    def test_a_hub_whose_reports_are_not_512_bytes_each_way_is_not_opened(self):
        self.pc.plug(20, 'C100MADEUPSMALLREPORTS', descriptions=(SECOND_DESCRIPTION,))
        self.assertIn('takes packets of 0 and gives 32, not 512', self.refused('C1', OSError))
        self.pc.plug(24, 'D200MADEUPNUMBERED', descriptions=(NUMBERED,))
        self.assertIn('each with a report number', self.refused('D2', OSError))

    def test_nor_one_the_pc_does_not_describe(self):
        self.pc.plug(20, 'C100MADEUPNOTDESCRIBED', descriptions=(None,))
        self.assertIn('does not say what hub C100...IBED takes and gives', self.refused('C1', OSError))

    def test_a_node_this_user_may_not_open_is_said_with_the_rule_that_lets_them(self):
        def not_allowed(node, flags):
            raise PermissionError(13, 'Permission denied')
        with mock.patch.object(linkhub.LinuxDoor, '_open', staticmethod(not_allowed)):
            with self.assertRaises(OSError) as refusal:
                linkhub.LinuxDoor('7A')
        self.assertIn('deploy/70-rgb-hub.rules', str(refusal.exception))
        self.assertNotIsInstance(refusal.exception, linkhub.Busy)


class LockTests(OnAMadeUpPC):
    def test_two_doors_never_hold_one_hub(self):
        path = self.pc.plug(4, SERIAL_A)
        self.nodes[path] = PlainFile(os.path.join(self.enterContext(tempfile.TemporaryDirectory()), 'node'))
        first = linkhub.LinuxDoor('7A')
        self.addCleanup(first.close)
        with self.assertRaises(linkhub.Held) as refusal:
            linkhub.LinuxDoor('7A')
        self.assertIn('the lock on', str(refusal.exception))
        self.assertEqual(os.path.getsize(self.nodes[path].path), 0)         # the second door wrote nothing
        listening = linkhub.LinuxDoor('7A', write=False)                    # one that only listens takes no lock
        listening.close()
        first.close()
        linkhub.LinuxDoor('7A').close()                                     # the lock went with the first door

    def test_a_node_that_cannot_be_locked_is_not_driven(self):
        import fcntl
        node = self.plug(4, SERIAL_A, MadeUpHub(HUB_A, A_SPEEDS, A_TEMPERATURES))
        with mock.patch.object(fcntl, 'flock', side_effect=OSError(37, 'No locks available')):
            with self.assertRaises(OSError) as refusal:
                linkhub.LinuxDoor('7A')
        self.assertIn('could not be locked (No locks available): nothing was sent', str(refusal.exception))
        self.assertNotIsInstance(refusal.exception, linkhub.Busy)
        node.done()
        self.assertEqual((node.hub.log, node.strange), ([], []))


class RuleTests(unittest.TestCase):
    """deploy/70-rgb-hub.rules: what lets the user at a PC with no hub service open its hub."""

    RULES = Path(__file__).resolve().parents[1] / 'deploy' / '70-rgb-hub.rules'

    def rules(self):
        lines = [line.strip() for line in self.RULES.read_text(encoding='utf-8').splitlines()]
        return [[part.strip() for part in line.split(',')] for line in lines if line and not line.startswith('#')]

    def test_every_line_is_about_the_hubs_nodes_and_nothing_else(self):
        rules = self.rules()
        self.assertEqual(len(rules), 2)
        for rule in rules:
            self.assertEqual(rule[:3], ['SUBSYSTEM=="hidraw"', 'ATTRS{idVendor}=="1b1c"', 'ATTRS{idProduct}=="0c3f"'])
        self.assertEqual((f'{linkhub.VID:04x}', f'{linkhub.PID:04x}'), ('1b1c', '0c3f'))

    def test_only_the_control_interface_is_given_and_to_whoever_is_signed_in_at_the_pc(self):
        asked, given = self.rules()
        self.assertEqual(asked[3:], ['ENV{ID_USB_INTERFACE_NUM}==""', 'IMPORT{builtin}="usb_id"'])
        self.assertEqual(given[3:], [f'ENV{{ID_USB_INTERFACE_NUM}}=="{linkhub.INTERFACE:02x}"', 'TAG+="uaccess"'])

    def test_no_owner_group_or_mode_is_set_and_no_user_is_named(self):
        text = self.RULES.read_text(encoding='utf-8')
        for word in ('OWNER', 'GROUP', 'MODE', '@'):
            self.assertNotIn(word, ''.join(part for rule in self.rules() for part in rule), word)
        self.assertIn('NO hub service', text.splitlines()[0])

    def test_its_number_puts_it_before_the_systems_rule_that_hands_tagged_nodes_out(self):
        self.assertLess(self.RULES.name[:2], '73')

    def test_nothing_of_this_pcs_install_puts_it_in_place(self):
        deploy = self.RULES.parent
        for name in ('install.sh', 'install.py', 'install-hardware.sh', '99-rgb-app.rules'):
            self.assertNotIn('rgb-hub', (deploy / name).read_text(encoding='utf-8'), name)


class OverTheDoorTests(OnAMadeUpPC):
    """linkhub.Hub over the Linux door, with the made-up hub behind a made-up node."""

    def test_the_whole_path_taking_it_listing_speeds_with_the_pump_a_frame_and_handing_back(self):
        node = self.hub_a()
        with self.hub_at('7A', pump=70) as hub:
            found = hub.start()
            self.assertEqual([device.channel for device in found], [1, 2, 3, 4, 13, 14, 25])
            self.assertEqual(linkhub.lights(found), 180)
            self.assertEqual(hub.set_speeds({1: 40, 2: 5}), {1: 40, 2: 20, 13: 70})
            self.assertTrue(hub.paint((255, 0, 0)))
            self.assertTrue(hub.paint({13: (0, 0, 255)}))
            self.assertEqual(hub.table(linkhub.SPEEDS)[13], 2040)
        node.done()
        made_up = node.hub
        self.assertEqual(node.strange, [])                  # every write was 513 bytes with a zero in front
        self.assertEqual(self.opened, [(str(self.pc.dev / 'hidraw4'), os.O_RDWR | os.O_NONBLOCK)])
        log = made_up.log
        self.assertLessEqual(set(log[:log.index('take over')]), QUESTIONS)
        self.assertLess(log.index('take over'), log.index('speeds'))
        self.assertLess(log.index('speeds'), log.index('open colours'))
        self.assertEqual(made_up.speed_writes, [{13: 70}, {1: 40, 2: 20, 13: 70}])       # the pump first, and in every write
        self.assertEqual(made_up.frames, [bytes((255, 0, 0)) * 180, bytes(408) + bytes((0, 0, 255)) * 44])
        self.assertEqual((log[-1], made_up.mode), ('hand back', 'hardware'))
        self.assertFalse(hub.took or hub.driving)
        with self.assertRaises(OSError):
            hub.door.receive(0)                             # the door is closed

    def test_asking_takes_nothing_over(self):
        node = self.hub_a()
        with self.hub_at('7A') as hub:
            answers = hub.ask()
        node.done()
        self.assertEqual(answers['firmware'], '4.1.656')
        self.assertEqual((answers['rpm'][13], answers['temperature_c'][13]), (2040, 27.0))
        self.assertLessEqual(set(node.hub.log), QUESTIONS)
        self.assertEqual(node.hub.mode, 'hardware')

    def test_the_front_asks_and_paints_through_it(self):
        a, b = self.hub_a(), self.hub_b()
        said = []
        self.assertEqual(linkhub.main(['ask', '--listen', '0'], say=said.append, sleep=lambda seconds: None), 0)
        for expected in ('7A00...0041', 'B400...00D6', 'firmware 4.1.656', 'iCUE LINK TITAN 360', 'a pump', '2040 rpm'):
            self.assertIn(expected, '\n'.join(said))
        code = linkhub.main(['colour', '--hub', 'B4', '--rgb', '0,255,0', '--seconds', '0.05', '--listen', '0'],
                            say=said.append, sleep=lambda seconds: None)
        a.done()
        b.done()
        self.assertEqual(code, 0)
        self.assertEqual(set(b.hub.frames), {bytes((0, 255, 0)) * 184})
        self.assertEqual((b.hub.log[-1], b.hub.mode), ('hand back', 'hardware'))
        self.assertLessEqual(set(a.hub.log), QUESTIONS)     # hub A was asked, and never taken

    def test_a_hub_that_answers_someone_else_is_heard_through_the_door_and_left_alone(self):
        node = self.hub_a(unasked=6)
        with self.assertRaises(linkhub.Busy) as busy:
            with linkhub.Hub(linkhub.door('7A'), pump=70, listen=0.25):
                self.fail('a busy hub was entered')
        self.assertIn('6 replies', str(busy.exception))
        node.done()
        self.assertEqual((node.hub.log, node.strange), ([], []))        # nothing was sent

    def test_a_listening_that_fails_leaves_no_door_open_behind_it(self):
        # What comes while a session listens is not a reply: the session ends in words, and the door it was handed
        # is closed, so its lock is gone and the hub can be opened again.
        path = self.pc.plug(4, SERIAL_A)
        self.nodes[path] = PlainFile(os.path.join(self.enterContext(tempfile.TemporaryDirectory()), 'node'))
        Path(self.nodes[path].path).write_bytes(bytes(100))
        with self.assertRaises(OSError) as wrong:
            with linkhub.Hub(linkhub.door('7A'), pump=70, listen=0.05):
                self.fail('it was entered')
        self.assertIn('gave 100 bytes where a reply is 512', str(wrong.exception))
        self.assertNotIsInstance(wrong.exception, linkhub.Busy)
        linkhub.LinuxDoor('7A').close()                     # not held: the first door let its lock go

    def test_a_quiet_hub_is_entered_after_the_listening(self):
        self.hub_b()
        with linkhub.Hub(linkhub.door('B4'), listen=0.05) as hub:
            self.assertEqual(hub.firmware(), '4.1.656')

    def test_an_error_and_ctrl_c_inside_still_hand_back_through_the_door(self):
        for ending in (ZeroDivisionError, KeyboardInterrupt):
            with self.subTest(ending=ending.__name__):
                node = self.plug(40 if ending is ZeroDivisionError else 44, f'E{ending.__name__[:3].upper()}MADEUP',
                                 MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES))
                with self.assertRaises(ending):
                    with self.hub_at(f'E{ending.__name__[:3]}') as hub:
                        hub.start()
                        raise ending
                node.done()
                self.assertEqual((node.hub.log[-1], node.hub.mode), ('hand back', 'hardware'))

    def test_a_read_of_an_empty_node_does_not_hang(self):
        self.hub_a()
        way = linkhub.LinuxDoor('7A')
        self.addCleanup(way.close)
        self.assertIsNone(way.receive(0))
        self.assertIsNone(way.receive(0.01))
        self.assertIsNone(way.receive(-1))

    def test_only_a_whole_packet_is_written_and_a_closed_door_takes_none(self):
        node = self.hub_a()
        way = linkhub.LinuxDoor('7A')
        with self.assertRaises(ValueError):
            way.send(bytes(512))
        way.close()
        way.close()                                         # closing twice is no error
        for use in (lambda: way.send(linkhub.packet(linkhub.FIRMWARE)), lambda: way.receive(0)):
            with self.assertRaises(OSError):
                use()
        node.done()
        self.assertEqual((node.hub.log, node.strange), ([], []))


class WrongGuessTests(OnAMadeUpPC):
    """What this door thinks of a node nobody has tried it on may be wrong. Then it fails at
    the first packet, in words, and the hub is never taken."""

    def never_taken(self, node, first='close 36'):
        node.done()
        self.assertEqual(node.hub.log, [first])             # the one packet, and no second
        self.assertEqual(node.hub.mode, 'hardware')
        self.assertEqual(node.hub.speed_writes + node.hub.frames, [])

    def test_a_system_that_puts_a_report_number_in_front_of_a_reply(self):
        node = self.hub_a(shape=lambda reply: b'\0' + reply)
        with self.assertRaises(OSError) as wrong:
            with self.hub_at('7A', pump=70) as hub:
                hub.start()
        self.assertIn('gave 513 bytes where a reply is 512', str(wrong.exception))
        self.assertNotIsInstance(wrong.exception, linkhub.Silent)
        self.never_taken(node)

    def test_a_system_that_gives_a_reply_in_pieces(self):
        node = self.hub_a(shape=lambda reply: reply[:64])
        with self.assertRaises(OSError) as wrong:
            with self.hub_at('7A', pump=70) as hub:
                hub.start()
        self.assertIn('gave 64 bytes where a reply is 512', str(wrong.exception))
        self.never_taken(node)

    def test_a_hub_that_answers_nothing_to_the_first_packet_is_sent_no_other(self):
        # A hub that is silent to its first question is taken all the same by one that names the pump's speed
        # (Hub.start): through this door the take-over is never sent.
        node = self.hub_a()
        node.hub.deaf = {'close 36': 1}
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.02):
            with self.assertRaises(OSError) as wrong:
                with self.hub_at('7A', pump=70) as hub:
                    hub.start()
        self.assertIn('no other packet is sent', str(wrong.exception))
        self.never_taken(node)

    def test_a_reply_to_something_else_is_no_answer_to_the_first_packet(self):
        # One reply lies in the node that answers nothing this door asked (a colour packet's, as another program
        # would get it). It is 512 bytes long, and it does not make the hub one that understood this door.
        node = self.hub_a(unasked=1)
        node.hub.deaf = {'close 36': 1}
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.02):
            with self.assertRaises(OSError) as wrong:
                with self.hub_at('7A', pump=70) as hub:
                    hub.start()
        self.assertIn('no other packet is sent', str(wrong.exception))
        self.never_taken(node)

    def test_the_first_packet_itself_may_go_again_as_a_hand_back_that_got_no_answer_does(self):
        # `handback` is the way out of a session that died: its first packet is the hand-back, sent up to three times.
        node = self.hub_a()
        node.hub.deaf = {'hand back': 1}
        said = []
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.5):     # the one silence is waited out; the answer after it comes at once
            code = linkhub.main(['handback', '--hub', '7A', '--listen', '0'], say=said.append, sleep=lambda seconds: None)
        node.done()
        self.assertEqual((code, node.hub.log), (0, ['hand back', 'hand back']))
        self.assertIn('handed back', said[-1])

    def test_the_front_asks_the_firmware_first_and_a_hub_silent_to_it_is_sent_nothing_more(self):
        node = self.hub_a()
        node.hub.deaf = {'firmware': 1}
        said = []
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.02):
            self.assertEqual(linkhub.main(['ask', '--listen', '0'], say=said.append, sleep=lambda seconds: None), 2)
        self.assertIn('no answer to command 0x02', said[-1])
        self.never_taken(node, first='firmware')

    def test_a_write_the_system_takes_only_part_of(self):
        node = self.hub_a()
        way = linkhub.LinuxDoor('7A')
        self.addCleanup(way.close)
        with mock.patch.object(linkhub.os, 'write', return_value=64):
            with self.assertRaises(OSError) as wrong:
                way.send(linkhub.packet(linkhub.FIRMWARE))
        self.assertIn('took 64 bytes of a packet of 513', str(wrong.exception))
        with self.assertRaises(OSError):
            way.send(linkhub.packet(linkhub.SOFTWARE))      # and no other packet after it
        way.close()
        node.done()
        self.assertEqual(node.hub.log, [])

    def test_a_write_the_system_refuses(self):
        self.hub_a()
        way = linkhub.LinuxDoor('7A')
        self.addCleanup(way.close)
        with mock.patch.object(linkhub.os, 'write', side_effect=OSError(32, 'Broken pipe')):
            with self.assertRaises(OSError) as wrong:
                way.send(linkhub.packet(linkhub.FIRMWARE))
        self.assertIn('writing to hub 7A00...0041 failed (Broken pipe)', str(wrong.exception))

    def test_a_node_that_is_gone(self):
        node = self.hub_a()
        way = linkhub.LinuxDoor('7A')
        self.addCleanup(way.close)
        node.done()                                         # unplugged: the far end is shut
        with self.assertRaises(OSError) as gone:
            way.receive(1.0)
        self.assertIn('is gone', str(gone.exception))

    def test_once_the_hub_has_answered_a_silence_or_a_bad_reply_later_still_lets_the_hand_back_out(self):
        # The first packet's rule is for the first packet. A hub this door has driven is always handed back.
        replies = []

        def third_from_now_is_short(reply):
            replies.append(reply)
            return reply[:100] if len(replies) == self.bad_at else reply

        self.bad_at = None
        node = self.hub_b(shape=third_from_now_is_short)
        with self.assertRaises(OSError) as wrong:
            with self.hub_at('B4') as hub:
                hub.start()
                self.bad_at = len(replies) + 3
                for _ in range(5):
                    hub.paint((1, 2, 3))
        self.assertIn('gave 100 bytes', str(wrong.exception))
        node.done()
        self.assertIn('take over', node.hub.log)
        self.assertEqual((node.hub.log[-1], node.hub.mode), ('hand back', 'hardware'))

        quiet = self.plug(48, 'F900MADEUPGOESQUIET', MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES))
        with self.assertRaises(linkhub.Silent):
            with self.hub_at('F9') as hub:
                hub.start()
                quiet.hub.deaf = {'colours': 9}
                hub.ANSWER = 0.02
                hub.paint((1, 2, 3))
        quiet.done()
        self.assertEqual((quiet.hub.log[-1], quiet.hub.mode), ('hand back', 'hardware'))


class LeavingTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(signal, 'SIGHUP'), 'a closed terminal ends a program this way on Linux, not on Windows')
    def test_a_closed_terminal_leaves_the_front_through_the_hand_back(self):
        before = {name: signal.getsignal(getattr(signal, name)) for name in ('SIGTERM', 'SIGHUP')}
        self.addCleanup(lambda: [signal.signal(getattr(signal, name), handler) for name, handler in before.items()])
        door, said = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES), []

        def hung_up(seconds):
            if door.frames:
                signal.raise_signal(signal.SIGHUP)          # the terminal it was started in is closed

        code = linkhub.main(['colour', '--hub', 'B4', '--seconds', '60', '--listen', '0'], find=lambda: {SERIAL_B: None},
                            open_door=lambda serial, write=True: door, say=said.append, sleep=hung_up)
        self.assertEqual(code, 130)
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))


class KeeperOnLinuxTests(OnAMadeUpPC):
    """The keeper as it finds and opens its hubs by itself (linkhub.hubs, linkhub.door), on a
    made-up clock, as far as its own tests stand it up: no master, the still colour."""

    def setUp(self):
        super().setUp()
        self.a, self.b = self.hub_a(), self.hub_b()
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.clock = Clock()

    def keeper(self, **more):
        return keeper.Keeper(where=self.where, clock=self.clock, sleep=self.clock.wait, listen=0, **more)

    def log(self):
        return (self.where / 'keeper.log').read_text(encoding='utf-8')

    def test_it_keeps_both_hubs_through_the_linux_door_and_hands_them_back(self):
        self.keeper().run(seconds=4)
        self.a.done()
        self.b.done()
        a, b = self.a.hub, self.b.hub
        self.assertEqual(a.speed_writes[0], {13: 70})                       # the pump first
        self.assertEqual(a.speed_writes[-1], {1: 20, 2: 20, 3: 20, 4: 20, 13: 70})
        self.assertEqual(b.speed_writes[-1], dict.fromkeys(B_FANS, 55))
        self.assertEqual(set(a.frames), {bytes(keeper.SOFT_WHITE) * 180})
        self.assertEqual(set(b.frames), {bytes(keeper.SOFT_WHITE) * 184})
        self.assertEqual((a.log[-1], a.mode, b.log[-1], b.mode), ('hand back', 'hardware', 'hand back', 'hardware'))
        self.assertEqual((self.a.strange, self.b.strange), ([], []))
        self.assertEqual(sorted(self.opened), [(str(self.pc.dev / 'hidraw4'), os.O_RDWR | os.O_NONBLOCK),
                                               (str(self.pc.dev / 'hidraw8'), os.O_RDWR | os.O_NONBLOCK)])
        found = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))
        self.assertEqual([hub['hub'] for hub in found['hubs']], ['7A00', 'B400'])
        self.assertIn('taken: 7A00...0041 with 4 fans and the pump on channel 13 at 70 %; B400...00D6 with 11 fans', self.log())
        self.assertIn('every hub it held was handed back', self.log())

    def test_on_a_pc_where_the_hub_service_runs_it_leaves_every_hub_alone_and_opens_none(self):
        self.pc.run(1963, 'OpenLinkHub')
        self.keeper().run(seconds=12)
        self.a.done()
        self.b.done()
        self.assertEqual(self.opened, [])
        self.assertEqual((self.a.hub.log, self.b.hub.log), ([], []))
        self.assertIn("left alone: hub 7A00...0041 is another program's on this PC, and nothing of it was opened: "
                      'the hub service runs here (OpenLinkHub, process 1963)', self.log())
        self.assertNotIn('taken', self.log())

    def test_one_hub_held_by_another_program_keeps_it_from_taking_the_other(self):
        self.pc.run(4242, 'python3', opened=[(str(self.pc.dev / 'hidraw8'), os.O_RDWR)])
        self.keeper().run(seconds=4)
        self.a.done()
        self.b.done()
        self.assertEqual((self.a.hub.log, self.b.hub.log), ([], []))    # hub A was opened first, and let go with nothing sent
        self.assertIn('left alone: hub B400...00D6', self.log())


if __name__ == '__main__':
    unittest.main()

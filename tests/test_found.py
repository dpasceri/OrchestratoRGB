"""orchestratorgb/pc/found.py: which parts of the shelf are on a PC, as far as it can be known for sure.

Every PC here is made up in a folder of the test's own: a /sys of USB devices, a board's
name, a helper's door, the app's record of what its hub holds (found.json, in a folder of
the made-up PC's own) and who holds each iCUE LINK hub as a list of the test's own. Nothing
is read of the real PC or of its folder, and found.py itself sends no device a byte: the
last tests hold that it opens nothing for writing, writes nothing and asks no program
anything."""
import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

from orchestratorgb.devices import cardlights, linkhub, parts, plug_fans
from orchestratorgb.pc import found
from orchestratorgb.map import kinds
from orchestratorgb.map.linkmap import FANS, STRAND_ORDER

ROOT = Path(__file__).resolve().parents[1]
OWNERS = {'keyboard': ('1b1c', '2b0c'), 'deck': ('1b1c', '2b18'), 'mouse': ('1b1c', '1b5c'), 'headset-stand': ('1b1c', '0a34'),
          'mousepad': ('1b1c', '1bc9'), 'chip': ('048d', '8297'), 'hub': ('1b1c', '0c3f'), 'light-towers': ('1b1c', '0c23')}
SERIAL = '7A00MADEUPSERIALOFHUBA0000000041'         # no real hub's
SHORT = SERIAL[:4]                                  # a hub's name in the record, and the start of each of its devices' names
WHEN = '2026-12-06 09:13:49'                        # a record's own time, as the keeper writes one
YOUR_WORD = ('it8297-strip', 'trident-z-rgb-ddr4', 'it8297-fans')     # what nothing can see: never found, whatever is there
# `icue-link-hub` is never found either: where it can be had it is offered, for the person to say
EVERY_FOUND = [name for name in parts.NAMES if name not in YOUR_WORD + ('icue-link-hub',)]
THE_HUB_SERVICE_RUNS = 'the hub service runs here (OpenLinkHub, process 4242)'      # as linkhub.LinuxDoor.held says it
# A hub's own list as the app wrote it down when it took a hub with the twelve fans and the power
# supply on it: for each channel what the hub says it is, the hub's number for it, its model, the
# kind and its lights, and nothing else of the record (no hub's name, no device's). found.py
# holds linkmap.py against these, so they are kept here as they were read, not made from the
# code's own table.
AS_THE_APP_WROTE_IT_DOWN = {
    1: ('iCUE LINK QX RGB', 1, 0, 'qx', 34), 2: ('iCUE LINK QX RGB', 1, 0, 'qx', 34), 3: ('iCUE LINK LX RGB', 2, 0, 'lx', 18),
    4: ('iCUE LINK QX RGB', 1, 0, 'qx', 34), 5: ('iCUE LINK LX RGB', 2, 0, 'lx', 18), 6: ('iCUE LINK QX RGB', 1, 0, 'qx', 34),
    13: ('iCUE LINK QX RGB', 1, 0, 'qx', 34), 14: ('iCUE LINK LX RGB', 2, 0, 'lx', 18), 15: ('iCUE LINK QX RGB', 1, 0, 'qx', 34),
    16: ('iCUE LINK LX RGB', 2, 0, 'lx', 18), 17: ('iCUE LINK LX RGB', 2, 0, 'lx', 18), 18: ('iCUE LINK QX RGB', 1, 0, 'qx', 34),
    25: ('HX1500i', 11, 2, 'other', 0)}
NUMBER = {'qx': 1, 'lx': 2}                         # the hub's own number for each kind of the layout's fans (linkhub.KINDS)


def parts_line(lines):
    """The one line of the command's that is the `parts` line for a config, as it was printed."""
    line, = [line for line in lines if line.startswith('  "parts": ')]
    return line


def parts_table(lines):
    """The command's lines down to its second table, the drawings' (tests/test_found_drawn.py
    has that one): a drawing may have a part's name."""
    return lines[:next(at for at, line in enumerate(lines) if line.startswith('Which of the things this project only draws'))]


def entry(channel, says, number, model, kind, lights):
    """One device of a hub as the keeper writes it down (keeper.Keeper.say_found)."""
    return {'name': f'{SHORT}-{channel}', 'channel': channel, 'the hub says': says, "the hub's number for it": number,
            'model': model, 'kind': kind, 'lights': lights}


def twelve(psu=True):
    """A hub's own list as the keeper writes it down, by channel: linkmap.py's twelve fans, and
    a power supply."""
    channels = {ch: entry(ch, kinds.KINDS[FANS[ch][1]].name, NUMBER[FANS[ch][1]], 0, FANS[ch][1],
                          sum(ring.count for ring in kinds.KINDS[FANS[ch][1]].rings)) for ch in STRAND_ORDER}
    if psu:
        channels[25] = entry(25, 'HX1500i', 11, 2, 'other', 0)
    return channels


def card_row():
    """The graphics card's own row in a record, as the keeper writes it: on no hub."""
    name, kind, lights = cardlights.MAP_ROW
    return {'hub': name[:4], 'devices': [{'name': name, 'channel': int(name[5:]), 'the hub says': 'the graphics card (on no hub)',
                                          "the hub's number for it": None, 'model': None, 'kind': kind, 'lights': lights}]}


class Record:
    """The app's record of what its hubs hold, made up here: each hub's list by channel
    (twelve()), in the file the keeper writes. `none`: there is no record; `text`: what
    the file holds in a record's place; `card`: the graphics card's row stands after the
    hubs'."""

    def __init__(self, *hubs, none=False, text=None, when=WHEN, card=False):
        self.hubs, self.none, self.text, self.when, self.card = hubs, none, text, when, card

    def said(self):
        rows = [{'hub': SHORT, 'devices': [channels[channel] for channel in sorted(channels)]} for channels in self.hubs]
        return {'found at': self.when, 'hubs': rows + [card_row()] * self.card}

    def write(self, folder):
        """Put this record into a made-up PC's folder, as the only thing there; its file."""
        folder.mkdir(exist_ok=True)
        path = folder / found.RECORD
        if path.is_dir():
            path.rmdir()
        path.unlink(missing_ok=True)
        if self.text is not None:
            path.write_text(self.text)
        elif not self.none:
            path.write_text(json.dumps(self.said(), indent=1) + '\n')
        return path


NO_RECORD = Record(none=True)


class Pc:
    """A made-up PC in a folder: what is plugged in, its board, its helper's door."""

    def __init__(self, folder, plugged=tuple(OWNERS), board='X570 AORUS XTREME', door=True, floors=3, sys=True,
                 holders=(THE_HUB_SERVICE_RUNS,)):
        self.folder = Path(folder)
        # who holds each hub that is plugged in, as found.link_hubs gives it: on these PCs a hub service,
        # unless a test says otherwise (`holders`: () for nobody, None for a system that cannot tell)
        self.hubs = [holders if holders is None else list(holders) for name in plugged if name == 'hub'] if sys else []
        # and who holds the mousepad's lighting interface, as found.pad_node gives it: the same holders (None: its
        # node is not found); and the mouse's, as found.mouse_node gives it
        self.pad = list(holders) if holders is not None and sys else None
        self.mouse = list(holders) if holders is not None and sys else None
        self.towers = list(holders) if holders is not None and sys else None       # and the light towers' controller's
        # and whether this user may open the board's light chip's node, as found.chip_node gives it (None: not found)
        self.chip = True if sys else None
        self.usb = self.folder / 'usb'
        if sys:
            self.usb.mkdir()
            for at, name in enumerate(plugged, 1):      # one of OWNERS by its name, or any device as its two ids
                device = self.usb / f'1-{at}'
                device.mkdir()
                vendor, product = OWNERS.get(name, name)
                (device / 'idVendor').write_text(vendor + '\n')
                (device / 'idProduct').write_text(product + '\n')
            (self.usb / 'usb1').mkdir()                 # a root hub, and an interface: neither is a device
            (self.usb / '1-1:1.0').mkdir()
        self.board = self.folder / 'board_name'
        if board is not None:
            self.board.write_text(board + '\n')
        self.door = self.folder / 'cardfans.sock'
        if door:
            self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            self.socket.bind(str(self.door))
        self.floors = self.folder / 'pci'
        self.floors.mkdir()
        for card in range(floors):
            (self.floors / f'0000:0{card}:00.0' / 'gpu_od' / 'fan_ctrl').mkdir(parents=True)
            (self.floors / f'0000:0{card}:00.0' / 'gpu_od' / 'fan_ctrl' / 'fan_minimum_pwm').write_text('')

    def close(self):
        if hasattr(self, 'socket'):
            self.socket.close()

    def where(self, record):
        """Where found.py looks on this PC, with `record` (a Record) as the app's record in its folder."""
        self.state = self.folder / 'state'
        record.write(self.state)
        return {'folder': self.state, 'usb_root': self.usb, 'board_name': self.board, 'door': str(self.door), 'floors': str(self.floors),
                'link': lambda: list(self.hubs), 'pad': lambda: self.pad, 'mouse': lambda: self.mouse, 'chip_open': lambda: self.chip,
                'towers': lambda: self.towers}

    def drawn_where(self):
        """Where the drawings' look reads besides (found.main's `drawn`): nothing of this made-up
        PC, so nothing of the real one either (tests/test_found_drawn.py makes these up)."""
        return {name: self.folder / f'no-{name}' for name in ('memory', 'pci', 'cpuinfo', 'drm')}


class FoundTests(unittest.TestCase):
    def pc(self, **what):
        made = Pc(self.enterContext(tempfile.TemporaryDirectory()), **what)
        self.addCleanup(made.close)
        return made

    def look(self, pc, record):
        seen, also = found.look(**pc.where(record))
        self.assertEqual([part for part, _, _ in seen], list(parts.NAMES))      # every part has its line, in the shelf's order
        for part, verdict, why in seen:
            self.assertIn(verdict, (found.FOUND, found.NOT_FOUND, found.YOUR_WORD), part)
            self.assertTrue(why and '\n' not in why, part)
        return {part: (verdict, why) for part, verdict, why in seen}, also

    def found(self, pc, record):
        seen, _ = self.look(pc, record)
        return [part for part in parts.NAMES if seen[part][0] == found.FOUND]

    def test_a_pc_with_every_part_finds_all_but_what_nothing_can_see(self):
        seen, also = self.look(self.pc(), Record(twelve()))
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND], EVERY_FOUND)
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.YOUR_WORD], list(YOUR_WORD))
        # every device of these has code of the app's own, the mouse too: none is named as not yet
        self.assertEqual(also, [])

    def test_the_ram_is_never_found_whatever_is_there(self):
        for pc, record in ((self.pc(), Record(twelve())), (self.pc(plugged=()), NO_RECORD), (self.pc(sys=False), NO_RECORD)):
            verdict, why = self.look(pc, record)[0]['trident-z-rgb-ddr4']
            self.assertEqual(verdict, found.YOUR_WORD)
            self.assertIn("asked at SETUP.md, step 2", why)
            self.assertIn('never from this line alone', why)

    def test_a_strip_is_never_found_with_the_chip_it_is_the_persons_word_and_without_it_there_is_none(self):
        for pc, verdict in ((self.pc(), found.YOUR_WORD), (self.pc(plugged=('chip',), board='B550 SOMETHING'), found.YOUR_WORD),
                            (self.pc(plugged=('keyboard',)), found.NOT_FOUND), (self.pc(sys=False), found.NOT_FOUND)):
            said, why = self.look(pc, NO_RECORD)[0]['it8297-strip']
            self.assertEqual(said, verdict)
            if verdict == found.YOUR_WORD:
                self.assertIn('nothing can see one', why)
                self.assertIn('"it8297-strip"', why)

    def test_the_plugs_fans_are_the_persons_word_at_step_two_and_a_record_that_could_not_light_them_says_why(self):
        pc = self.pc()
        said, why = self.look(pc, NO_RECORD)[0]['it8297-fans']
        self.assertEqual(said, found.YOUR_WORD)
        self.assertIn("is the person's word (SETUP.md, step 2)", why)          # as the strip's line names it
        self.assertNotIn('could not light them', why)
        refused = "[Errno 13] Permission denied: '/dev/hidraw7'"
        record = Record(twelve())
        written = record.said()
        written['hubs'].append({'hub': plug_fans.PLUG, 'devices': [], 'not lit': refused})   # as the keeper writes it while the chip cannot be reached
        record.text = json.dumps(written)
        said, why = self.look(pc, record)[0]['it8297-fans']
        self.assertEqual(said, found.YOUR_WORD)
        self.assertTrue(why.endswith(f'The app could not light them when it last wrote down what it lights: {refused}'), why)

    def test_a_chip_whose_node_this_user_may_not_open_says_so_on_its_three_lines(self):
        pc = self.pc()
        pc.chip = False
        seen = self.look(pc, NO_RECORD)[0]
        for part in ('it8297-strip', 'it8297-fans', 'x570-aorus-xtreme'):
            verdict, why = seen[part]
            self.assertEqual(verdict, found.FOUND if part == 'x570-aorus-xtreme' else found.YOUR_WORD, part)
            self.assertIn("this user may not open the chip's node yet", why)
            self.assertTrue(why.endswith('`sudo bash deploy/install-hardware.sh "$USER"` lets them (SETUP.md, step 4)'), part)
        for chip in (True, None):                   # may open it, or its node is not found: nothing more is said
            pc.chip = chip
            self.assertFalse(any('may not open' in self.look(pc, NO_RECORD)[0][part][1]
                                 for part in ('it8297-strip', 'it8297-fans', 'x570-aorus-xtreme')))

    def test_the_chips_node_is_found_as_its_own_file_finds_it_and_never_opened(self):
        root, dev = Path(self.enterContext(tempfile.TemporaryDirectory())), Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, ids in (('hidraw2', '0003:00001B1C:00000C3F'), ('hidraw5', '0003:0000048D:00008297')):
            (root / name / 'device').mkdir(parents=True)
            (root / name / 'device' / 'uevent').write_text(f'DRIVER=hid-generic\nHID_ID={ids}\n')
        self.assertIsNone(found.chip_node('linux', root, dev))                  # its node is not there
        (dev / 'hidraw5').write_bytes(b'')
        with patch.object(found.os, 'access', return_value=False) as asked:
            self.assertIs(found.chip_node('linux', root, dev), False)
        asked.assert_called_once_with(dev / 'hidraw5', os.R_OK | os.W_OK)     # only asked whether it may: nothing opened
        self.assertIs(found.chip_node('linux', root, dev), True)
        self.assertIsNone(found.chip_node('win32', root, dev))

    @unittest.skipUnless(sys.platform.startswith('linux'), 'what a Linux PC says of itself, in a made-up /sys and /proc')
    def test_the_look_for_the_mouse_reads_what_the_pc_says_of_itself_and_opens_no_node(self):
        """found.py's own look for the mouse, through the mouse's own file, on the made-up PC
        the pad's tests stand up: nobody holds it, then this project's app has it open, then
        the hub service runs; and no node is opened any of the three times, the mouse's
        first interface least of all."""
        from orchestratorgb.devices import nightsword
        from test_mm700 import A_MOUSE, OWN_PAGE, MadeUpPC
        made = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(made.close)
        itself, node = made.plug(3, product='1b5c', interfaces=((0, A_MOUSE), (1, OWN_PAGE)), devnum='11', at='1-6.4.2')
        opened = []

        def refuse(path):
            opened.append(path)
            raise AssertionError('a node was opened')
        for holder, name, value in ((nightsword.Nightsword, 'SYS', str(made.sys)), (nightsword.Nightsword, 'DEV', str(made.dev)),
                                    (nightsword.Nightsword, '_open', staticmethod(refuse)), (linkhub.LinuxDoor, 'SYS', str(made.sys)),
                                    (linkhub.LinuxDoor, 'PROC', str(made.proc)), (linkhub.LinuxDoor, 'UNITS', (str(made.units),))):
            self.enterContext(patch.object(holder, name, value))
        self.assertEqual(found.mouse_node(), [])
        self.assertIsNone(found.mouse_node('win32'))
        pc = self.pc(plugged=('mouse',), door=False)
        where = {**pc.where(NO_RECORD), 'mouse': found.mouse_node}
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(said['nightsword-rgb'], (found.FOUND, 'USB 1b1c:1b5c. The app lights it itself'))
        made.run(4243, 'python3', opened=[(str(made.dev / node), os.O_WRONLY)])
        (made.proc / '4243' / 'cmdline').write_bytes(b'/usr/bin/python3\0-m\0orchestratorgb\0')
        self.assertEqual(found.mouse_node(), [found.THIS_APP])
        made.run(4242, 'OpenLinkHub')
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertIn(THE_HUB_SERVICE_RUNS, said['nightsword-rgb'][1])
        self.assertNotIn(node, said['nightsword-rgb'][1])
        self.assertEqual(opened, [])
        self.assertEqual(made.written(node) + made.written(itself), [])

    @unittest.skipUnless(sys.platform.startswith('linux'), 'what a Linux PC says of itself, in a made-up /sys and /proc')
    def test_the_look_for_the_mousepad_reads_what_the_pc_says_of_itself_and_opens_no_node(self):
        """found.py's own look for the pad, through the pad's own file, on the made-up PC that
        file's tests stand up: nobody holds it, then the hub service runs, then this project's
        app has it open; and no node is opened any of the three times."""
        from orchestratorgb.devices import mm700
        from test_mm700 import MadeUpPC
        made = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(made.close)
        _, node = made.plug()
        opened = []

        def refuse(path):
            opened.append(path)
            raise AssertionError('a node was opened')
        for holder, name, value in ((mm700.MM700, 'SYS', str(made.sys)), (mm700.MM700, 'DEV', str(made.dev)),
                                    (mm700.MM700, '_open', staticmethod(refuse)), (linkhub.LinuxDoor, 'SYS', str(made.sys)),
                                    (linkhub.LinuxDoor, 'PROC', str(made.proc)), (linkhub.LinuxDoor, 'UNITS', (str(made.units),))):
            self.enterContext(patch.object(holder, name, value))
        self.assertEqual(found.pad_node(), [])
        self.assertIsNone(found.pad_node('win32'))
        pc = self.pc(plugged=('mousepad',), door=False)
        where = {**pc.where(NO_RECORD), 'pad': found.pad_node}
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(said['mm700-rgb'], (found.FOUND, 'USB 1b1c:1bc9. The app lights it itself'))
        made.run(4243, 'python3', opened=[(str(made.dev / node), os.O_WRONLY)])
        (made.proc / '4243' / 'cmdline').write_bytes(b'/usr/bin/python3\0-m\0orchestratorgb\0')
        self.assertEqual(found.pad_node(), [found.THIS_APP])
        made.run(4242, 'OpenLinkHub')
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertIn(THE_HUB_SERVICE_RUNS, said['mm700-rgb'][1])
        self.assertNotIn(node, said['mm700-rgb'][1])
        self.assertEqual(opened, [])
        self.assertEqual(made.written(node), [])

    def test_a_hub_that_no_other_program_holds_is_offered_with_what_a_yes_means_and_is_never_in_the_parts_line(self):
        pc = self.pc(plugged=('hub', 'keyboard'), door=False, holders=())
        seen, also = self.look(pc, NO_RECORD)
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND], ['galleon-100-sd'])
        verdict, why = seen['icue-link-hub']
        self.assertEqual((verdict, also), (found.YOUR_WORD, []))
        self.assertIn('1 iCUE LINK hub is plugged in', why)
        self.assertIn('that no other program holds', why)
        for said in ('the app takes it itself', "by this PC's map", 'it sets its fans and pump itself',
                     'in place of whatever sets them now', 'the fans by the coolant of a liquid cooler on a hub',
                     "where no hub has such a cooler, at this PC's own fan number, which is 50 % until another is set",
                     "fan_percent in the app's API", 'a pump at 70 %', 'asked at SETUP.md, step 4', 'never from this line alone'):
            self.assertIn(said, why)
        lines = []
        self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(NO_RECORD)), 0)
        self.assertEqual(json.loads('{' + parts_line(lines) + '}'), {'parts': ['galleon-100-sd']})
        self.assertTrue(any('Not in the "parts" line' in line and 'trident-z-rgb-ddr4, icue-link-hub' in line and 'only on that word' in line
                            for line in lines), lines)

    def test_a_hub_another_program_holds_or_will_is_not_offered_and_the_line_says_who(self):
        pc = self.pc(plugged=('hub',), door=False)          # a PC where a hub service drives the fans
        differs = twelve()
        del differs[13]
        for record in (Record(differs), NO_RECORD):         # whatever the app once wrote down of the hub, or nothing
            seen, also = self.look(pc, record)
            self.assertEqual((seen['icue-link-hub'][0], also), (found.NOT_FOUND, []))
            self.assertIn('another program holds it or will: ' + THE_HUB_SERVICE_RUNS, seen['icue-link-hub'][1])
            self.assertIn('"icue-link-hub" is not for this PC while that stands', seen['icue-link-hub'][1])
            self.assertNotIn('add "icue-link-hub"', seen['icue-link-hub'][1])
        self.assertEqual(self.found(pc, Record(twelve())), ['twelve-fans', 'icue-link-psu'])
        starts = self.pc(plugged=('hub', 'hub'), door=False, holders=('the hub service is set to start with this PC (OpenLinkHub.service)',
                                                                      'another program has it open for writing (a-tool, process 7)'))
        verdict, why = self.look(starts, NO_RECORD)[0]['icue-link-hub']
        self.assertEqual(verdict, found.NOT_FOUND)
        self.assertIn('another program holds them or will: the hub service is set to start with this PC', why)
        self.assertIn('; and 1 more', why)              # each reason once, though both hubs give both
        one_of_two = self.pc(plugged=('hub', 'hub'), door=False, holders=())
        one_of_two.hubs[1] = ['another program has it open for writing (a-tool, process 7)']
        self.assertEqual(self.look(one_of_two, NO_RECORD)[0]['icue-link-hub'][0], found.NOT_FOUND)     # the keeper takes all or none


class CommandTests(unittest.TestCase):
    def run_main(self, pc, record, argv=()):
        lines = []
        code = found.main(list(argv), lines.append, drawn=pc.drawn_where(), **pc.where(record))
        return code, lines

    def pc(self, **what):
        made = Pc(self.enterContext(tempfile.TemporaryDirectory()), **what)
        self.addCleanup(made.close)
        return made

    def test_it_opens_nothing_for_writing_writes_nothing_and_asks_no_program_anything(self):
        """The whole command over a PC with every part: every file it opens is opened to be
        read, none of them under /dev; the record and its folder are as they were; and no
        socket is made, so nothing on this PC or beyond it is asked."""
        pc, opened = self.pc(), []
        where = pc.where(Record(twelve()))
        before = {path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in where['folder'].iterdir()}
        real_open, real_os_open = builtins.open, os.open

        def watched_open(file, mode='r', *args, **kwargs):
            opened.append((os.fspath(file) if not isinstance(file, int) else file, mode))
            return real_open(file, mode, *args, **kwargs)

        def watched_os_open(path, flags, *args, **kwargs):
            opened.append((os.fspath(path), 'w' if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND) else 'r'))
            return real_os_open(path, flags, *args, **kwargs)

        def no_socket(*_, **__):
            raise AssertionError('a socket was made')
        with patch.object(builtins, 'open', watched_open), patch.object(os, 'open', watched_os_open), \
                patch.object(socket, 'socket', no_socket), patch.object(socket, 'create_connection', no_socket), \
                contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(found.main([], drawn=pc.drawn_where(), **where), 0)
        self.assertIn('"parts": ' + json.dumps(EVERY_FOUND), said.getvalue())
        self.assertTrue(opened)
        self.assertEqual([path for path, _ in opened if str(path) == str(where['folder'] / found.RECORD)],
                         [str(where['folder'] / found.RECORD)])             # the record is read once, for both tables
        for path, mode in opened:
            self.assertEqual(mode.replace('b', '').replace('t', ''), 'r', path)
            self.assertFalse(str(path).startswith('/dev/'), path)
        self.assertEqual({path.name: (path.read_bytes(), path.stat().st_mtime_ns) for path in where['folder'].iterdir()}, before)
        self.assertFalse(hasattr(found, 'HubAPI'))
        self.assertFalse((ROOT / 'orchestratorgb' / 'hub.py').exists())

    @unittest.skipUnless(sys.platform.startswith('linux'), 'what a Linux PC says of itself, in a made-up /sys and /proc')
    def test_the_look_for_the_hubs_on_linux_reads_what_the_pc_says_of_itself_and_opens_no_node(self):
        """found.py's own look for the hubs, through the hub file's Linux door, on the made-up
        PC that door's tests stand up: a free hub is offered, one the hub service holds is
        not, and no node of /dev is opened either time."""
        from test_linkhub_linux import MadeUpPC
        made = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
        node = made.plug(4, SERIAL)
        self.assertEqual(self.on(made, found.link_hubs), [[found.MAY_NOT_OPEN]])    # no node there for this user to open
        Path(node).touch()
        opened = []

        def refuse(path, flags):
            opened.append(path)
            raise AssertionError('a node was opened')
        for name, value in (('SYS', str(made.sys)), ('PROC', str(made.proc)), ('DEV', str(made.dev)),
                            ('UNITS', (str(made.units),)), ('_open', staticmethod(refuse))):
            self.enterContext(patch.object(linkhub.LinuxDoor, name, value))
        pc = self.pc(plugged=('hub',), door=False)
        where = {**pc.where(NO_RECORD), 'link': found.link_hubs}
        self.assertEqual(found.link_hubs(), [[]])
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(said['icue-link-hub'][0], found.YOUR_WORD)
        made.run(4242, 'OpenLinkHub', opened=[(node, os.O_RDWR)])
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(said['icue-link-hub'][0], found.NOT_FOUND)
        self.assertIn(THE_HUB_SERVICE_RUNS, said['icue-link-hub'][1])
        self.assertNotIn(SERIAL[:4], said['icue-link-hub'][1])               # no part of a serial, and no node
        self.assertNotIn(node, said['icue-link-hub'][1])
        self.assertEqual(opened, [])

    def on(self, made, asking):
        """What `asking` gives with the hub file's Linux door pointed at a made-up PC."""
        with contextlib.ExitStack() as stack:
            for name, value in (('SYS', str(made.sys)), ('PROC', str(made.proc)), ('DEV', str(made.dev)), ('UNITS', (str(made.units),))):
                stack.enter_context(patch.object(linkhub.LinuxDoor, name, value))
            return asking()


if __name__ == '__main__':
    unittest.main()

"""ledlab/found.py: which parts of the shelf are on a PC, as far as it can be known for sure.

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

from ledlab import cardlights, config, found, keeper, kinds, known, linkhub, parts
from ledlab.linkmap import FANS, STRAND_ORDER

ROOT = Path(__file__).resolve().parents[1]
OWNERS = {'keyboard': ('1b1c', '2b0c'), 'deck': ('1b1c', '2b18'), 'mouse': ('1b1c', '1b5c'), 'headset-stand': ('1b1c', '0a34'),
          'mousepad': ('1b1c', '1bc9'), 'chip': ('048d', '8297'), 'hub': ('1b1c', '0c3f')}
SERIAL = '7A00MADEUPSERIALOFHUBA0000000041'         # no real hub's
SHORT = SERIAL[:4]                                  # a hub's name in the record, and the start of each of its devices' names
WHEN = '2026-12-06 09:13:49'                        # a record's own time, as the keeper writes one
YOUR_WORD = ('case-strip', 'ram')               # what nothing can see: never found, whatever is there
# `hubs` is never found either: where it can be had it is offered, for the person to say
EVERY_FOUND = [name for name in parts.NAMES if name not in YOUR_WORD + ('hubs',)]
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
                'link': lambda: list(self.hubs), 'pad': lambda: self.pad, 'mouse': lambda: self.mouse}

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

    def test_a_device_the_project_knows_by_name_and_has_not_added_is_named_in_a_line_of_its_own(self):
        """A keyboard and a receiver nobody here owns, both on the list as not yet (known.py):
        each gets its line, in the list's order, and no part is found for either."""
        k70, receiver = ('1b1c', '1bc6'), ('1b1c', '1bdc')
        seen, also = self.look(self.pc(plugged=(receiver, k70), board=None, door=False), NO_RECORD)
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND], [])
        self.assertEqual(also, [
            'K70 PRO (a keyboard, USB 1b1c:1bc6) is plugged in. The app knows it by name and has not added it yet: '
            'docs/ADDING.md says how it is added.',
            'SLIPSTREAM WIRELESS receiver (a wireless receiver, USB 1b1c:1bdc) is plugged in. The app knows it by name and has '
            'not added it yet: docs/ADDING.md says how it is added.'])
        self.assertTrue((ROOT / 'docs' / 'ADDING.md').is_file())
        for ids in (k70, receiver):
            self.assertFalse(known.by_ids()[ids].added)

    def test_a_device_on_no_list_is_not_mentioned_and_one_the_app_has_added_gets_no_second_line(self):
        stranger = ('046d', 'c52b')                 # no row of the list
        self.assertNotIn(stranger, known.by_ids())
        added = [name for name in ('keyboard', 'deck', 'mouse', 'headset-stand', 'mousepad', 'chip', 'hub')
                 if known.by_ids()[OWNERS[name]].added]
        self.assertEqual(len(added), 7)
        seen, also = self.look(self.pc(plugged=(stranger, *added), door=False), NO_RECORD)
        self.assertEqual(also, [])
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND],
                         ['keyboard', 'deck', 'mouse', 'headset-stand', 'mousepad', 'board'])

    def test_two_of_a_known_device_are_one_line_and_a_rows_note_goes_with_it(self):
        pad, k70 = ('1b1c', '1b9b'), ('1b1c', '1bc6')
        _, also = self.look(self.pc(plugged=(pad, pad, k70, 'mouse'), board=None, door=False), NO_RECORD)
        self.assertEqual(len(also), 2)                      # the mouse is added: it has no line here, with its row's note or without
        pads, = [line for line in also if 'MM700' in line]
        self.assertTrue(pads.startswith('2 of MM700 RGB (a mousepad, USB 1b1c:1b9b) are plugged in. The app knows it by name'), pads)
        self.assertIn('Of this one: ' + known.by_ids()[pad].note + '.', pads)
        self.assertNotIn('Of this one', next(line for line in also if 'K70' in line))      # a row with no note
        self.assertTrue(known.by_ids()[OWNERS['mouse']].added)
        self.assertEqual(known.by_ids()[OWNERS['mouse']].parts, ('mouse',))
        for line in also:
            self.assertNotIn('\n', line)
            self.assertIn('docs/ADDING.md says how it is added.', line)

    def test_where_the_usb_devices_cannot_be_listed_no_known_device_is_named(self):
        self.assertEqual(found.known_here(None), [])
        self.assertEqual(found.known_here({}), [])
        self.assertEqual(self.look(self.pc(sys=False, board=None, door=False), NO_RECORD)[1], [])

    def test_a_twelve_fan_hub_as_the_app_wrote_it_down_is_the_layout(self):
        real = {channel: entry(channel, *said) for channel, said in AS_THE_APP_WROTE_IT_DOWN.items()}
        self.assertEqual(found.fans_differ(list(real.values())), [])
        self.assertEqual(self.found(self.pc(plugged=('hub',), door=False), Record(real)), ['twelve-fans', 'power-supply'])
        # and the made-up hubs below are that list
        self.assertEqual({channel: tuple(said[key] for key in ('the hub says', "the hub's number for it", 'model', 'kind', 'lights'))
                          for channel, said in twelve().items()}, AS_THE_APP_WROTE_IT_DOWN)

    def test_the_record_the_keeper_writes_of_that_hub_is_the_one_found_reads(self):
        """The two files meet in one file: the keeper's own say_found, handed that
        hub as the hub file lists it, writes the record, and found.py finds the twelve fans
        and the power supply in it, with the record's own time in the line."""
        pc = self.pc(plugged=('hub',), door=False)
        where = pc.where(NO_RECORD)
        plugged = [linkhub.Device(channel, number, model, f'id{channel}', *linkhub.describe(number, model))
                   for channel, (_, number, model, _, _) in AS_THE_APP_WROTE_IT_DOWN.items()]
        subject = keeper.Keeper(where=where['folder'])
        subject.say_found([keeper.Kept(SERIAL, None, plugged)])
        written = json.loads((where['folder'] / found.RECORD).read_text())
        self.assertEqual({said['channel']: tuple(said[key] for key in ('the hub says', "the hub's number for it", 'model', 'kind', 'lights'))
                          for said in written['hubs'][0]['devices']}, AS_THE_APP_WROTE_IT_DOWN)
        self.assertEqual(found.record_file(where['folder']), where['folder'] / 'found.json')
        seen = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND], ['twelve-fans', 'power-supply'])
        self.assertIn(f"as the app wrote it down when it last took the hub ({written['found at']})", seen['twelve-fans'][1])
        self.assertIn('a power supply on channel 25', seen['power-supply'][1])
        for line in (why for _, why in seen.values()):
            self.assertNotIn(SHORT, line)

    def test_the_ram_is_never_found_whatever_is_there(self):
        for pc, record in ((self.pc(), Record(twelve())), (self.pc(plugged=()), NO_RECORD), (self.pc(sys=False), NO_RECORD)):
            verdict, why = self.look(pc, record)[0]['ram']
            self.assertEqual(verdict, found.YOUR_WORD)
            self.assertIn("the person's word, asked at SETUP.md, step 4", why)
            self.assertIn('never from this line alone', why)

    def test_a_strip_is_never_found_with_the_chip_it_is_the_persons_word_and_without_it_there_is_none(self):
        for pc, verdict in ((self.pc(), found.YOUR_WORD), (self.pc(plugged=('chip',), board='B550 SOMETHING'), found.YOUR_WORD),
                            (self.pc(plugged=('keyboard',)), found.NOT_FOUND), (self.pc(sys=False), found.NOT_FOUND)):
            said, why = self.look(pc, NO_RECORD)[0]['case-strip']
            self.assertEqual(said, verdict)
            if verdict == found.YOUR_WORD:
                self.assertIn('nothing can see one', why)
                self.assertIn('"case-strip"', why)

    def test_an_empty_pc_finds_nothing_and_says_so_for_each(self):
        seen, also = self.look(self.pc(plugged=(), board='B550 SOMETHING', door=False, floors=0), NO_RECORD)
        self.assertEqual({part: verdict for part, (verdict, _) in seen.items() if verdict != found.NOT_FOUND}, {'ram': found.YOUR_WORD})
        self.assertEqual(also, [])
        self.assertIn('no iCUE LINK hub is plugged in (nothing is USB 1b1c:0c3f)', seen['twelve-fans'][1])
        self.assertEqual(seen['power-supply'], seen['twelve-fans'])
        self.assertIn('deploy/install-cardfans.sh', seen['card-fans'][1])

    def test_each_usb_part_is_found_by_its_own_ids_alone(self):
        for part in ('keyboard', 'deck', 'headset-stand', 'mouse', 'mousepad'):
            with self.subTest(part=part):
                self.assertEqual(self.found(self.pc(plugged=(part,), door=False), NO_RECORD), [part])

    def test_a_mouse_is_found_by_its_ids_and_its_line_says_what_stands_in_the_apps_way(self):
        """The app lights the mouse itself (nightsword.py). What the app's
        record holds is nothing to its line: who holds its lighting interface is, and whether
        this user may open it. The pad's holders are nothing to the mouse's line."""
        pc = self.pc(plugged=('mouse',), door=False)
        pc.mouse = []
        verdict, why = self.look(pc, Record(twelve()))[0]['mouse']
        self.assertEqual((verdict, why), (found.FOUND, 'USB 1b1c:1b5c. The app lights it itself'))
        self.assertEqual(self.look(pc, NO_RECORD)[0]['mouse'], (found.FOUND, 'USB 1b1c:1b5c. The app lights it itself'))
        pc.mouse = [THE_HUB_SERVICE_RUNS, 'the hub service is set to start with this PC (OpenLinkHub.service)', found.MAY_NOT_OPEN]
        verdict, why = self.look(pc, NO_RECORD)[0]['mouse']
        self.assertEqual(verdict, found.FOUND)
        self.assertIn(f'another program holds it or will: {THE_HUB_SERVICE_RUNS}; and 1 more. The app leaves it alone while that stands', why)
        pc.mouse = [found.MAY_NOT_OPEN]
        why = self.look(pc, NO_RECORD)[0]['mouse'][1]
        self.assertIn('this user may not open its lighting interface yet: sudo bash deploy/install-hardware.sh "$USER"', why)
        pc.mouse = [found.THIS_APP]
        self.assertIn("this project's app lights it now", self.look(pc, NO_RECORD)[0]['mouse'][1])
        pc.mouse = None
        self.assertIn('whose node is not found here', self.look(pc, NO_RECORD)[0]['mouse'][1])
        pc.mouse, pc.pad = [], [THE_HUB_SERVICE_RUNS]
        self.assertEqual(self.look(pc, NO_RECORD)[0]['mouse'][1], 'USB 1b1c:1b5c. The app lights it itself')

        def fails():
            raise RuntimeError('a surprise')
        seen, _ = found.look(**{**pc.where(NO_RECORD), 'mouse': fails})
        verdict, why = next((verdict, why) for part, verdict, why in seen if part == 'mouse')
        self.assertEqual(verdict, found.FOUND)
        self.assertIn('could not be looked for (a surprise)', why)
        self.assertFalse(hasattr(found, 'THROUGH_THE_HUB_SERVICE'))

    @unittest.skipUnless(sys.platform.startswith('linux'), 'what a Linux PC says of itself, in a made-up /sys and /proc')
    def test_the_look_for_the_mouse_reads_what_the_pc_says_of_itself_and_opens_no_node(self):
        """found.py's own look for the mouse, through the mouse's own file, on the made-up PC
        the pad's tests stand up: nobody holds it, then this project's app has it open, then
        the hub service runs; and no node is opened any of the three times, the mouse's
        first interface least of all."""
        from ledlab import nightsword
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
        self.assertEqual(said['mouse'], (found.FOUND, 'USB 1b1c:1b5c. The app lights it itself'))
        made.run(4243, 'python3', opened=[(str(made.dev / node), os.O_WRONLY)])
        (made.proc / '4243' / 'cmdline').write_bytes(b'/usr/bin/python3\0-m\0ledlab\0')
        self.assertEqual(found.mouse_node(), [found.THIS_APP])
        made.run(4242, 'OpenLinkHub')
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertIn(THE_HUB_SERVICE_RUNS, said['mouse'][1])
        self.assertNotIn(node, said['mouse'][1])
        self.assertEqual(opened, [])
        self.assertEqual(made.written(node) + made.written(itself), [])

    def test_a_mousepad_is_found_by_its_ids_and_its_line_says_what_stands_in_the_apps_way(self):
        """The app lights the pad itself (mm700.py). What the app's record holds is nothing to
        its line: who holds its lighting interface is, and whether this user may open it."""
        pc = self.pc(plugged=('mousepad',), door=False)
        pc.pad = []
        verdict, why = self.look(pc, Record(twelve()))[0]['mousepad']
        self.assertEqual((verdict, why), (found.FOUND, 'USB 1b1c:1bc9. The app lights it itself'))
        pc.pad = [THE_HUB_SERVICE_RUNS, 'the hub service is set to start with this PC (OpenLinkHub.service)', found.MAY_NOT_OPEN]
        verdict, why = self.look(pc, NO_RECORD)[0]['mousepad']
        self.assertEqual(verdict, found.FOUND)
        self.assertIn(f'another program holds it or will: {THE_HUB_SERVICE_RUNS}; and 1 more. The app leaves it alone while that stands', why)
        pc.pad = [found.MAY_NOT_OPEN]
        why = self.look(pc, NO_RECORD)[0]['mousepad'][1]
        self.assertIn('this user may not open its lighting interface yet: sudo bash deploy/install-hardware.sh "$USER"', why)
        pc.pad = [found.THIS_APP]
        self.assertIn("this project's app lights it now", self.look(pc, NO_RECORD)[0]['mousepad'][1])
        pc.pad = None
        self.assertIn('whose node is not found here', self.look(pc, NO_RECORD)[0]['mousepad'][1])

        def fails():
            raise RuntimeError('a surprise')
        seen, _ = found.look(**{**pc.where(NO_RECORD), 'pad': fails})
        verdict, why = next((verdict, why) for part, verdict, why in seen if part == 'mousepad')
        self.assertEqual(verdict, found.FOUND)
        self.assertIn('could not be looked for (a surprise)', why)

    @unittest.skipUnless(sys.platform.startswith('linux'), 'what a Linux PC says of itself, in a made-up /sys and /proc')
    def test_the_look_for_the_mousepad_reads_what_the_pc_says_of_itself_and_opens_no_node(self):
        """found.py's own look for the pad, through the pad's own file, on the made-up PC that
        file's tests stand up: nobody holds it, then the hub service runs, then this project's
        app has it open; and no node is opened any of the three times."""
        from ledlab import mm700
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
        self.assertEqual(said['mousepad'], (found.FOUND, 'USB 1b1c:1bc9. The app lights it itself'))
        made.run(4243, 'python3', opened=[(str(made.dev / node), os.O_WRONLY)])
        (made.proc / '4243' / 'cmdline').write_bytes(b'/usr/bin/python3\0-m\0ledlab\0')
        self.assertEqual(found.pad_node(), [found.THIS_APP])
        made.run(4242, 'OpenLinkHub')
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertIn(THE_HUB_SERVICE_RUNS, said['mousepad'][1])
        self.assertNotIn(node, said['mousepad'][1])
        self.assertEqual(opened, [])
        self.assertEqual(made.written(node), [])

    def test_the_fans_are_found_only_when_the_hubs_list_is_the_layout_channel_by_channel_and_kind_by_kind(self):
        pc = self.pc(plugged=('hub',), door=False)
        self.assertEqual(self.found(pc, Record(twelve())), ['twelve-fans', 'power-supply'])
        self.assertEqual(self.found(pc, Record(twelve(psu=False))), ['twelve-fans'])
        self.assertIn('that list has no power supply', self.look(pc, Record(twelve(psu=False)))[0]['power-supply'][1])
        missing = twelve()
        del missing[13]
        swapped = twelve()
        for key in ('the hub says', "the hub's number for it", 'kind', 'lights'):
            swapped[3][key], swapped[4][key] = swapped[4][key], swapped[3][key]
        thirteen = twelve()
        thirteen[7] = entry(7, 'iCUE LINK QX RGB', 1, 0, 'qx', 34)
        cooler = twelve()
        cooler[1] = entry(1, 'iCUE LINK TITAN 360', 17, 2, 'titan', 20)
        unknown = twelve()
        unknown[2] = entry(2, 'iCUE LINK QX RGB', 1, 0, 'other', 30)        # the hub's name for a QX, and not a QX's lights
        nameless = twelve()
        nameless[2] = {'channel': 2}
        for name, channels, said in (('one missing', missing, 'channel 13 has nothing where the layout has iCUE LINK QX RGB'),
                                     ('two swapped', swapped, 'channel 3 has iCUE LINK QX RGB where the layout has iCUE LINK LX RGB'),
                                     ('one more', thirteen, 'channel 7 has iCUE LINK QX RGB, which the layout has not'),
                                     ('another kind', cooler, 'channel 1 has iCUE LINK TITAN 360 where'),
                                     ('a kind by its name alone', unknown, 'channel 2 has iCUE LINK QX RGB where'),
                                     ('an entry that says nothing', nameless, 'channel 2 has something else where'),
                                     ('none', {}, 'channel 1 has nothing')):
            with self.subTest(hub=name):
                seen, _ = self.look(pc, Record(channels))
                self.assertEqual((seen['twelve-fans'][0], seen['power-supply'][0]), (found.NOT_FOUND, found.NOT_FOUND))
                self.assertIn(said, seen['twelve-fans'][1])
                self.assertIn(f'as the app wrote it down when it last took the hub ({WHEN})', seen['twelve-fans'][1])
                self.assertIn("only on the twelve fans' hub", seen['power-supply'][1])
                self.assertNotEqual(seen['hubs'][0], found.FOUND)
                self.assertNotIn('Leave "hubs" out', seen['hubs'][1])
        self.assertEqual(found.fans_differ(list(twelve().values())), [])
        self.assertEqual(len(found.fans_differ([])), len(STRAND_ORDER))
        many = self.look(pc, Record({}))[0]['twelve-fans'][1]
        self.assertEqual((many.count('channel '), many.count('; and 9 more')), (3, 1))        # the first differences, and how many more

    def test_a_power_supply_is_told_as_the_hub_file_tells_one(self):
        """By the hub's own number for the device, whatever its model and whatever it is called
        in the record: linkhub.describe's `supply`."""
        pc = self.pc(plugged=('hub',), door=False)
        for model, says in ((0, 'HX1000i'), (1, 'HX1200i'), (2, 'HX1500i'), (9, 'a supply of a model nobody has heard of')):
            channels = twelve(psu=False)
            channels[25] = entry(25, says, 11, model, 'other', 0)
            self.assertEqual(linkhub.describe(11, model)[2], 'supply')
            self.assertEqual(self.found(pc, Record(channels)), ['twelve-fans', 'power-supply'])
        named_only = twelve(psu=False)
        named_only[25] = entry(25, 'HX1500i', 5, 0, 'other', 0)             # an adapter by its number, a supply by its name alone
        seen, _ = self.look(pc, Record(named_only))
        self.assertEqual(seen['twelve-fans'][0], found.NOT_FOUND)
        self.assertIn('channel 25 has HX1500i, which the layout has not', seen['twelve-fans'][1])

    def test_with_no_hub_plugged_in_the_record_finds_nothing(self):
        """A record of another day, and the hub gone since: the USB ids come first."""
        for pc in (self.pc(plugged=('keyboard',), door=False), self.pc(sys=False, board=None, door=False)):
            seen, _ = self.look(pc, Record(twelve()))
            for part in ('twelve-fans', 'power-supply', 'hubs'):
                self.assertEqual(seen[part][0], found.NOT_FOUND, part)
                self.assertIn('no iCUE LINK hub is plugged in', seen[part][1])

    def test_a_hub_with_no_record_or_one_that_cannot_be_read_is_not_found_and_the_line_says_how_one_comes_to_be(self):
        pc = self.pc(plugged=('hub',), door=False, holders=())
        for name, record, said in (('none', NO_RECORD, 'the app has not written down what is on it yet'),
                                   ('no JSON', Record(text='{"found at": "2026-'), 'cannot be read (it is not as the app writes it)'),
                                   ('a list', Record(text='[]'), 'cannot be read (it is not as the app writes it)'),
                                   ('no hubs', Record(text='{"found at": "x"}'), 'cannot be read (it is not as the app writes it)'),
                                   ('hubs of another shape', Record(text='{"hubs": [7]}'), 'cannot be read (it is not as the app writes it)')):
            with self.subTest(record=name):
                seen, _ = self.look(pc, record)
                self.assertEqual((seen['twelve-fans'][0], seen['power-supply'][0]), (found.NOT_FOUND, found.NOT_FOUND))
                self.assertIn('an iCUE LINK hub is plugged in (USB 1b1c:0c3f), and ' + ("the app's record of what is on it " if name != 'none' else '')
                              + said, seen['twelve-fans'][1])
                self.assertIn('What is on a hub is written down when the app first takes it, which "hubs" in the list brings about', seen['twelve-fans'][1])
                self.assertIn("the person's word, asked at SETUP.md, step 6", seen['twelve-fans'][1])
                self.assertEqual(seen['hubs'][0], found.YOUR_WORD)          # and `hubs` is offered as ever
        where = pc.where(NO_RECORD)
        (where['folder'] / found.RECORD).write_bytes(b'\xff\xfe no text at all')
        seen = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(seen['twelve-fans'][0], found.NOT_FOUND)
        self.assertIn("the app's record of what is on it cannot be read (UnicodeDecodeError)", seen['twelve-fans'][1])
        where = pc.where(NO_RECORD)
        (where['folder'] / found.RECORD).mkdir()                            # a folder where the file would be
        seen = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(seen['twelve-fans'][0], found.NOT_FOUND)
        self.assertIn("the app's record of what is on it cannot be read (IsADirectoryError)", seen['twelve-fans'][1])

        def fails():
            raise RuntimeError('a surprise')
        seen = {part: (verdict, why) for part, verdict, why in found.look(**{**pc.where(Record(twelve())), 'record': fails})[0]}
        self.assertEqual(seen['twelve-fans'][0], found.NOT_FOUND)
        self.assertIn('cannot be read (RuntimeError)', seen['twelve-fans'][1])

    def test_two_hubs_or_none_in_the_record_is_no_twelve_fans_and_the_cards_row_is_no_hub(self):
        pc = self.pc(plugged=('hub', 'hub'), door=False)
        seen, also = self.look(pc, Record(twelve(), twelve(psu=False)))
        self.assertEqual((seen['twelve-fans'][0], seen['power-supply'][0]), (found.NOT_FOUND, found.NOT_FOUND))
        self.assertIn(f"2 iCUE LINK hubs are plugged in (USB 1b1c:0c3f), and the app wrote down 2 hubs when it last took them ({WHEN})",
                      seen['twelve-fans'][1])
        self.assertIn("the twelve fans' layout is one hub's", seen['twelve-fans'][1])
        self.assertNotIn(SHORT, seen['twelve-fans'][1])             # no part of a serial is ever said
        self.assertEqual(also, [])
        one = self.pc(plugged=('hub',), door=False)
        seen, also = self.look(one, Record())
        self.assertEqual(seen['twelve-fans'][0], found.NOT_FOUND)
        self.assertIn('the app wrote down no hubs when it last took them', seen['twelve-fans'][1])
        self.assertIn('the app wrote down no hubs', self.look(one, Record(card=True))[0]['twelve-fans'][1])    # the card alone is no hub
        self.assertEqual(self.found(one, Record(twelve(), card=True)), ['twelve-fans', 'power-supply'])       # and beside one hub it is none
        self.assertEqual(found.hub_record(Record(twelve(), card=True).write(one.folder / 'state'))[1], [list(twelve().values())])

    def test_where_the_twelve_fans_are_found_the_hubs_line_says_to_leave_hubs_out(self):
        """One hub is lit one way: whoever holds the hub when the look is taken, this
        project's own app too, `hubs` is not offered beside `twelve-fans`."""
        for holders in ((), (found.THIS_APP,), (THE_HUB_SERVICE_RUNS,), (found.MAY_NOT_OPEN,)):
            with self.subTest(holders=holders):
                pc = self.pc(plugged=('hub',), door=False, holders=holders)
                seen, _ = self.look(pc, Record(twelve()))
                self.assertEqual((seen['twelve-fans'][0], seen['hubs'][0]), (found.FOUND, found.NOT_FOUND))
                self.assertIn('it is the hub of the twelve fans, which "twelve-fans" lights. Leave "hubs" out of the list: a PC has '
                              'one or the other, never both', seen['hubs'][1])
                self.assertNotIn('Leave it in the list', seen['hubs'][1])
                lines = []
                self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(Record(twelve()))), 0)
                self.assertEqual(json.loads('{' + parts_line(lines) + '}'), {'parts': ['twelve-fans', 'power-supply']})
                self.assertFalse(any('Not in the "parts" line' in line and 'hubs' in line for line in lines), lines)

    def test_the_time_of_a_record_is_said_as_it_is_written_and_never_more_than_a_time(self):
        pc = self.pc(plugged=('hub',), door=False)
        self.assertIn(f'({WHEN})', self.look(pc, Record(twelve()))[0]['twelve-fans'][1])
        odd = self.look(pc, Record(twelve(), when='a time\x1b[31m\nwritten oddly' + 'x' * 200))[0]['twelve-fans']
        self.assertEqual(odd[0], found.FOUND)
        self.assertNotIn('\x1b', odd[1])
        self.assertLess(len(odd[1]), 200)
        for when in (None, 7, ''):
            self.assertIn('(at a time the record does not say)', self.look(pc, Record(twelve(), when=when))[0]['twelve-fans'][1])

    def test_a_hub_that_no_other_program_holds_is_offered_with_what_a_yes_means_and_is_never_in_the_parts_line(self):
        pc = self.pc(plugged=('hub', 'keyboard'), door=False, holders=())
        seen, also = self.look(pc, NO_RECORD)
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND], ['keyboard'])
        verdict, why = seen['hubs']
        self.assertEqual((verdict, also), (found.YOUR_WORD, []))
        self.assertIn('1 iCUE LINK hub is plugged in', why)
        self.assertIn('that no other program holds', why)
        for said in ('the app takes it itself', "by this PC's map", 'it sets its fans and pump itself',
                     'in place of whatever sets them now', 'the fans by the coolant of a liquid cooler on a hub',
                     "where no hub has such a cooler, at this PC's own fan number, which is 50 % until another is set",
                     "fan_percent in the app's API", 'a pump at 70 %', 'asked at SETUP.md, step 6', 'never from this line alone'):
            self.assertIn(said, why)
        lines = []
        self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(NO_RECORD)), 0)
        self.assertEqual(json.loads('{' + parts_line(lines) + '}'), {'parts': ['keyboard']})
        self.assertTrue(any('Not in the "parts" line' in line and 'ram, hubs' in line and 'only on that word' in line for line in lines), lines)

    def test_what_a_yes_means_says_the_apps_own_numbers(self):
        from ledlab.state import State
        self.assertEqual((State(None, parts=('hubs',)).snapshot()['fan_percent'], linkhub.PUMP_USUAL), (50, 70))
        self.assertEqual((found.THE_YES.count('50 %'), found.THE_YES.count('70 %')), (1, 1))
        self.assertNotIn('loud', found.THE_YES)

    def test_two_hubs_that_nobody_holds_are_offered_as_two(self):
        verdict, why = self.look(self.pc(plugged=('hub', 'hub'), door=False, holders=()), NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.YOUR_WORD)
        self.assertIn('2 iCUE LINK hubs are plugged in', why)
        self.assertIn('the app takes them itself', why)
        self.assertIn('it sets their fans and pump itself', why)

    def test_a_hub_another_program_holds_or_will_is_not_offered_and_the_line_says_who(self):
        pc = self.pc(plugged=('hub',), door=False)          # a PC where a hub service drives the fans
        differs = twelve()
        del differs[13]
        for record in (Record(differs), NO_RECORD):         # whatever the app once wrote down of the hub, or nothing
            seen, also = self.look(pc, record)
            self.assertEqual((seen['hubs'][0], also), (found.NOT_FOUND, []))
            self.assertIn('another program holds it or will: ' + THE_HUB_SERVICE_RUNS, seen['hubs'][1])
            self.assertIn('"hubs" is not for this PC while that stands', seen['hubs'][1])
            self.assertNotIn('add "hubs"', seen['hubs'][1])
        self.assertEqual(self.found(pc, Record(twelve())), ['twelve-fans', 'power-supply'])
        starts = self.pc(plugged=('hub', 'hub'), door=False, holders=('the hub service is set to start with this PC (OpenLinkHub.service)',
                                                                      'another program has it open for writing (a-tool, process 7)'))
        verdict, why = self.look(starts, NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.NOT_FOUND)
        self.assertIn('another program holds them or will: the hub service is set to start with this PC', why)
        self.assertIn('; and 1 more', why)              # each reason once, though both hubs give both
        one_of_two = self.pc(plugged=('hub', 'hub'), door=False, holders=())
        one_of_two.hubs[1] = ['another program has it open for writing (a-tool, process 7)']
        self.assertEqual(self.look(one_of_two, NO_RECORD)[0]['hubs'][0], found.NOT_FOUND)     # the keeper takes all or none

    def test_a_hub_this_projects_own_app_holds_is_not_another_programs_and_hubs_stays_in_the_list(self):
        """A look taken while the app runs with `hubs`: the app has the node open for writing,
        and the line must not tell the person to take `hubs` out."""
        verdict, why = self.look(self.pc(plugged=('hub',), door=False, holders=(found.THIS_APP,)), NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.YOUR_WORD)
        self.assertIn("this project's app holds it now", why)
        self.assertIn('Leave it in the list', why)
        self.assertNotIn('not for this PC', why)
        beside = self.pc(plugged=('hub',), door=False, holders=(found.THIS_APP, THE_HUB_SERVICE_RUNS))
        verdict, why = self.look(beside, NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.NOT_FOUND)                  # the hub service beside it is another program all the same
        self.assertIn(THE_HUB_SERVICE_RUNS, why)

    def test_a_node_this_user_may_not_open_is_said_with_the_rule_file_that_lets_them(self):
        verdict, why = self.look(self.pc(plugged=('hub',), door=False, holders=(found.MAY_NOT_OPEN,)), NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.YOUR_WORD)
        self.assertIn('that no other program holds', why)
        self.assertIn('this user may not open its node yet', why)
        self.assertIn('deploy/70-rgb-hub.rules', why)
        self.assertTrue((ROOT / 'deploy' / '70-rgb-hub.rules').is_file())
        free = self.look(self.pc(plugged=('hub',), door=False, holders=()), NO_RECORD)[0]['hubs'][1]
        self.assertNotIn('rules', free)

    def test_no_hub_plugged_in_is_no_hubs(self):
        verdict, why = self.look(self.pc(plugged=('keyboard',), door=False), NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.NOT_FOUND)
        self.assertIn('no iCUE LINK hub is plugged in', why)

    def test_where_nothing_says_who_holds_a_hub_it_is_offered_and_the_line_says_so(self):
        """Windows: the hubs are found, and who drives one is heard only by listening to it."""
        pc = self.pc(sys=False, board=None, door=False)
        pc.hubs = [None]
        verdict, why = self.look(pc, NO_RECORD)[0]['hubs']
        self.assertEqual(verdict, found.YOUR_WORD)
        self.assertIn('cannot be told from here without listening to it', why)
        self.assertIn('leaves every hub alone while one answers another program', why)
        self.assertIn('"hubs" goes into the list there', why)

    def test_a_look_for_the_hubs_that_fails_offers_nothing_and_the_rest_stands(self):
        def fails():
            raise NotImplementedError('the way to a hub is written for Windows and for Linux')
        pc = self.pc(plugged=('hub', 'keyboard'), door=False)
        seen, _ = found.look(**{**pc.where(NO_RECORD), 'link': fails})
        said = {part: (verdict, why) for part, verdict, why in seen}
        self.assertEqual(said['hubs'][0], found.NOT_FOUND)
        self.assertIn('could not be looked for', said['hubs'][1])
        self.assertEqual(said['keyboard'][0], found.FOUND)

    def test_the_hubs_are_looked_for_by_the_hub_files_own_way_for_the_system(self):
        with patch.object(linkhub.LinuxDoor, 'find', classmethod(lambda cls: {'A': '/dev/a', 'B': '/dev/b'})), \
                patch.object(linkhub.LinuxDoor, 'held', classmethod(lambda cls, node: [] if node == '/dev/a' else ['held: ' + node])), \
                patch.object(linkhub.WindowsDoor, 'find', classmethod(lambda cls: {'A': 'a path', 'B': 'another', 'C': 'a third'})), \
                patch.object(found.os, 'access', lambda node, mode: node == '/dev/a' and mode == os.R_OK | os.W_OK):
            self.assertEqual(found.link_hubs('linux'), [[], ['held: /dev/b', found.MAY_NOT_OPEN]])
            self.assertEqual(found.link_hubs('win32'), [None, None, None])
            self.assertEqual(found.link_hubs(), found.link_hubs(sys.platform))
            with self.assertRaises(NotImplementedError):
                found.link_hubs('darwin')
        self.assertEqual(found.LINK_HUB, OWNERS['hub'])
        self.assertEqual(found.LINK_HUB, (f'{linkhub.VID:04x}', f'{linkhub.PID:04x}'))     # the ids the hub file finds a hub by

    def test_the_boards_lights_go_by_the_chip_on_a_board_that_is_known(self):
        self.assertEqual(self.found(self.pc(plugged=('chip',), door=False), NO_RECORD), ['board'])
        other = self.pc(plugged=('chip',), board='B550 SOMETHING', door=False)
        seen, _ = self.look(other, NO_RECORD)
        self.assertEqual(seen['board'][0], found.NOT_FOUND)
        self.assertIn('B550 SOMETHING', seen['board'][1])
        nameless = self.pc(plugged=('chip',), board=None, door=False)
        self.assertEqual(self.found(nameless, NO_RECORD), [])
        known_board_no_chip = self.pc(plugged=(), door=False)
        self.assertEqual(self.found(known_board_no_chip, NO_RECORD), [])

    def test_the_cards_fans_go_by_the_helpers_door(self):
        self.assertEqual(self.found(self.pc(plugged=()), NO_RECORD), ['card-fans'])
        seen, _ = self.look(self.pc(plugged=(), door=False, floors=2), NO_RECORD)
        self.assertEqual(seen['card-fans'][0], found.NOT_FOUND)
        self.assertIn('(2 here)', seen['card-fans'][1])
        plain = self.pc(plugged=(), door=False)
        plain.door.write_text('a file is no door')
        self.assertEqual(self.found(plain, NO_RECORD), [])

    def test_where_there_is_no_sys_it_says_so_and_ends_well(self):
        pc = self.pc(sys=False, board=None, door=False)
        seen, also = self.look(pc, NO_RECORD)
        self.assertEqual([part for part in parts.NAMES if seen[part][0] == found.FOUND], [])
        for part in ('keyboard', 'deck', 'mouse', 'headset-stand', 'mousepad', 'case-strip', 'board'):
            self.assertIn('no /sys', seen[part][1], part)
        self.assertEqual(also, [])
        lines = []
        self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(NO_RECORD)), 0)
        self.assertEqual(parts_line(lines), '  "parts": []')

    def test_what_the_record_says_is_put_into_a_line_without_its_control_characters(self):
        odd = twelve()
        odd[1]['the hub says'], odd[1]['kind'] = 'a fan\x1b[31m\nnamed oddly' + 'x' * 200, 'other'
        seen, _ = self.look(self.pc(plugged=('hub',), door=False), Record(odd))
        self.assertEqual(seen['twelve-fans'][0], found.NOT_FOUND)
        self.assertIn('channel 1 has a fan?[31m?named oddly', seen['twelve-fans'][1])
        self.assertNotIn('\x1b', seen['twelve-fans'][1])
        self.assertLess(len(seen['twelve-fans'][1]), 400)

    def test_no_line_carries_a_hubs_short_name_or_a_devices_name_whatever_the_record_holds(self):
        """The record names a hub by its serial's first four characters, and each device by
        those and its channel. Neither is ever said: not where the fans are found, not
        where the list differs, not where two hubs are written down, and not where a name
        stands in the place of what the hub says or in the place of a channel."""
        differs, named, misplaced, supply = twelve(), twelve(), twelve(), twelve()
        del differs[13]
        differs[7] = entry(7, f'{SERIAL[:4]}...{SERIAL[-4:]}', 99, 0, 'other', 0)       # a serial's two ends where a name would be
        named[1]['kind'] = 'other'
        misplaced[7] = dict(entry(7, 'something', 99, 0, 'other', 0), channel=f'{SHORT}-7')     # a device's name where its channel would be
        supply[25]['channel'] = f'{SHORT}-25'                                                   # ... and the power supply's
        for record in (Record(twelve()), Record(differs), Record(twelve(), twelve()), Record(named), Record(twelve(), card=True),
                       Record(misplaced), Record(supply)):
            pc = self.pc(plugged=('hub', 'hub'), door=False, holders=())
            lines = []
            self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(record)), 0)
            for line in lines:
                for piece in (SERIAL, SHORT, SERIAL[-4:], cardlights.MAP_ROW[0]):
                    self.assertNotIn(piece, line)


class CommandTests(unittest.TestCase):
    def run_main(self, pc, record, argv=()):
        lines = []
        code = found.main(list(argv), lines.append, drawn=pc.drawn_where(), **pc.where(record))
        return code, lines

    def pc(self, **what):
        made = Pc(self.enterContext(tempfile.TemporaryDirectory()), **what)
        self.addCleanup(made.close)
        return made

    def test_it_prints_a_line_for_every_part_and_the_parts_line_as_json(self):
        code, lines = self.run_main(self.pc(), Record(twelve()))
        self.assertEqual(code, 0)
        self.assertIn('Nothing was sent to any device and none was opened', lines[0])
        for part in parts.NAMES:
            self.assertEqual(len([line for line in parts_table(lines) if line.startswith(f'  {part} ')]), 1, part)
        said = json.loads('{' + parts_line(lines) + '}')
        self.assertEqual(said, {'parts': EVERY_FOUND})
        self.assertFalse(set(YOUR_WORD) & set(said['parts']))
        self.assertEqual(len([line for line in lines if 'case-strip, ram' in line and 'only on that word' in line]), 1)     # said apart
        from ledlab import config                       # and what it prints is a config's parts, right as it stands
        self.assertEqual(config.check(said), ({**config.check({})[0], 'parts': tuple(EVERY_FOUND)}, []))

    def test_a_part_it_did_not_find_is_said_in_its_line(self):
        code, lines = self.run_main(self.pc(plugged=('keyboard',), door=False), NO_RECORD)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads('{' + parts_line(lines) + '}'), {'parts': ['keyboard']})
        for part in parts.NAMES:
            line = next(line for line in lines if line.startswith(f'  {part} '))
            self.assertIn({'keyboard': 'found', 'ram': 'your word'}.get(part, 'not found'), line)
        self.assertTrue(any('Not in the "parts" line' in line and line.count('ram') == 1 and 'case-strip' not in line for line in lines))

    def test_a_known_device_that_is_not_added_is_printed_after_the_parts_in_a_line_by_itself(self):
        code, lines = self.run_main(self.pc(plugged=(('1b1c', '1bc6'), 'keyboard'), door=False), NO_RECORD)
        self.assertEqual(code, 0)
        at, = [at for at, line in enumerate(lines) if 'is plugged in. The app knows it by name' in line]
        self.assertTrue(lines[at].startswith('K70 PRO (a keyboard, USB 1b1c:1bc6) is plugged in.'), lines[at])
        self.assertEqual((lines[at - 1], lines[at + 1]), ('', ''))
        self.assertEqual(len(parts_table(lines)), at + 2)           # after the parts' table, before the drawings'
        self.assertEqual(json.loads('{' + parts_line(lines) + '}'), {'parts': ['keyboard']})        # and it is in no line for a config

    def test_a_look_that_fails_is_said_and_the_command_still_ends_well(self):
        lines = []
        with patch.object(found, 'look', side_effect=RuntimeError('a surprise')):
            self.assertEqual(found.main([], lines.append), 0)
        self.assertEqual(parts_line(lines), '  "parts": []')
        self.assertTrue(any('a surprise' in line for line in lines))

    def test_a_word_after_the_command_gets_the_manual(self):
        code, lines = self.run_main(self.pc(), Record(twelve()), ['--write'])
        self.assertEqual(code, 2)
        self.assertIn('python3 -m ledlab.found', '\n'.join(lines))
        self.assertNotIn('"parts":', '\n'.join(lines))              # nothing was looked for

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
        self.assertFalse((ROOT / 'ledlab' / 'hub.py').exists())

    def test_the_record_is_looked_for_in_the_folder_config_gives_the_app(self):
        """With no folder named, the record is the one beside this PC's config.json: the
        folder the app was started with, or this PC's own."""
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.assertEqual(found.record_file(), config.config_file().parent / 'found.json')
        self.assertEqual(found.record_file(folder), folder / 'found.json')
        config.use(folder)
        self.addCleanup(config.use, None)
        self.assertEqual(found.record_file(), folder / 'found.json')
        pc = self.pc(plugged=('hub',), door=False)
        where = pc.where(Record(twelve()))
        Record(twelve()).write(folder)
        del where['folder']
        seen = {part: verdict for part, verdict, _ in found.look(**where)[0]}
        self.assertEqual((seen['twelve-fans'], seen['power-supply']), (found.FOUND, found.FOUND))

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
        self.assertEqual(said['hubs'][0], found.YOUR_WORD)
        made.run(4242, 'OpenLinkHub', opened=[(node, os.O_RDWR)])
        said = {part: (verdict, why) for part, verdict, why in found.look(**where)[0]}
        self.assertEqual(said['hubs'][0], found.NOT_FOUND)
        self.assertIn(THE_HUB_SERVICE_RUNS, said['hubs'][1])
        self.assertNotIn(SERIAL[:4], said['hubs'][1])               # no part of a serial, and no node
        self.assertNotIn(node, said['hubs'][1])
        self.assertEqual(opened, [])

    @unittest.skipUnless(sys.platform.startswith('linux'), 'what a Linux PC says of itself, in a made-up /sys and /proc')
    def test_the_program_that_holds_the_node_is_this_projects_app_only_when_it_was_started_as_it(self):
        from test_linkhub_linux import MadeUpPC
        service = next(line.split('=', 1)[1].split() for line in (ROOT / 'deploy' / 'rgb-app.service').read_text().splitlines()
                       if line.startswith('ExecStart='))             # as the app's own service starts it
        self.assertEqual(service[1:], ['-m', 'ledlab'])
        for argv, ours in ((service, True), (['/usr/bin/python3', '-m', 'ledlab.app', '--port', '27600'], True),
                           (['python3', '-m', 'ledlab.app'], True), (['python3', '-m', 'ledlab', '--state-dir', '/a/folder'], True),
                           (['python3', '-m', 'ledlab.keeper'], False), (['python3', '-m', 'ledlab.linkhub', 'colour'], False),
                           (['python3', 'ledlab.app'], False), (['a-tool', '--name', '-m ledlab.app'], False)):
            with self.subTest(argv=argv):
                made = MadeUpPC(self.enterContext(tempfile.TemporaryDirectory()))
                node = made.plug(4, SERIAL)
                Path(node).touch()
                made.run(4243, 'python3', argv=argv, opened=[(node, os.O_RDWR)])
                held = self.on(made, found.link_hubs)
                self.assertEqual(held, [[found.THIS_APP]] if ours else [['another program has it open for writing (python3, process 4243)']])
        self.assertFalse(found._this_app(THE_HUB_SERVICE_RUNS))

    def on(self, made, asking):
        """What `asking` gives with the hub file's Linux door pointed at a made-up PC."""
        with contextlib.ExitStack() as stack:
            for name, value in (('SYS', str(made.sys)), ('PROC', str(made.proc)), ('DEV', str(made.dev)), ('UNITS', (str(made.units),))):
                stack.enter_context(patch.object(linkhub.LinuxDoor, name, value))
            return asking()


if __name__ == '__main__':
    unittest.main()

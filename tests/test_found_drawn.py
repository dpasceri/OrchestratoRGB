"""ledlab/found.py's second look: which of the things the page only draws (ledlab/drawings.py)
are on a PC, as far as it can be known for sure, which are the person's word, and which
have nowhere to stand on that PC's page.

Every PC here is tests/test_found.py's made-up PC with more made up in its folder: a memory
table as udev keeps one, graphics cards' ids, a processor's name, sockets for a monitor, and
an antenna among what is plugged in. Nothing of this PC is read, the app's record of what
its hub holds is a file in the made-up PC's own folder, and the last test holds that the
whole command opens nothing for writing."""
import builtins
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ledlab import build, config, drawings, found
from tests.test_found import EVERY_FOUND, NO_RECORD, Pc, Record, entry, parts_line, twelve

# Graphics cards as a PC's own files give their ids (ledlab/pci_cards.py: the card's two, then its
# maker's two for that model), a processor as the kernel names it, and a monitor's own picture.
ASUS, POWERCOLOR = ('1002', '7551', '1043', '0626'), ('1002', '7551', '148c', '2443')
PROCESSOR = 'AMD Ryzen 9 5900XT 16-Core Processor'
PICTURE = (5120, 2160)
ANTENNA = ('303a', '4001')
# What nothing can see among the drawings, and what a PC with everything has found.
YOUR_WORD = ('monitor', 'palm-rest')
EVERY_DRAWN = [name for name in drawings.NAMES if name not in YOUR_WORD]


def drawn_line(lines):
    """The one line of the command's that is the `drawn` line for a config, as it was printed."""
    line, = [line for line in lines if line.startswith('  "drawn": ')]
    return line


def drawn_table(lines):
    """The command's second table: from the line that says what the drawings are to the lines for the config."""
    first = next(at for at, line in enumerate(lines) if line.startswith('Which of the things this project only draws'))
    return lines[first:next(at for at, line in enumerate(lines) if line.startswith("For this PC's config.json"))]


class DrawnPc(Pc):
    """tests/test_found.py's made-up PC, and of it what the drawings' look reads."""

    def __init__(self, folder, antenna='ZWA-2', sticks=4, cards=(ASUS, ASUS, POWERCOLOR), processor=PROCESSOR, monitors=(PICTURE,), **what):
        """`antenna`: the name the device with the antenna's ids gives itself; '' for one whose
        name cannot be read, None for no such device."""
        super().__init__(folder, **what)
        if antenna is not None and self.usb.is_dir():
            device = self.usb / '2-1'
            device.mkdir()
            (device / 'idVendor').write_text(ANTENNA[0] + '\n')
            (device / 'idProduct').write_text(ANTENNA[1] + '\n')
            if antenna:
                (device / 'product').write_text(antenna + '\n')
        self.memory = self.folder / 'dmi'                   # the memory table as udev keeps it
        if sticks is not None:
            self.memory.write_text(''.join(
                f'E:MEMORY_DEVICE_{n}_PART_NUMBER=F4-3600C14-16GVKA\nE:MEMORY_DEVICE_{n}_LOCATOR=DIMM {n // 2}\n'
                f'E:MEMORY_DEVICE_{n}_BANK_LOCATOR=P0 CHANNEL {"AB"[n % 2]}\nE:MEMORY_DEVICE_{n}_SIZE=17179869184\n' for n in range(sticks)))
        self.cards = self.folder / 'cards'                  # each graphics card's ids
        if cards is not None:
            self.cards.mkdir()
            for at, ids in enumerate(cards):
                card = self.cards / f'0000:0{at + 3}:00.0'
                card.mkdir()
                (card / 'class').write_text('0x030000\n')
                for name, value in zip(('vendor', 'device', 'subsystem_vendor', 'subsystem_device'), ids):
                    (card / name).write_text(f'0x{value}\n')
            sound = self.cards / '0000:03:00.1'             # a card's own sound: no graphics card
            sound.mkdir()
            (sound / 'class').write_text('0x040300\n')
        self.cpuinfo = self.folder / 'cpuinfo'
        if processor is not None:
            self.cpuinfo.write_text(f'processor\t: 0\nvendor_id\t: AuthenticAMD\nmodel name\t: {processor}\n')
        self.drm = self.folder / 'drm'                      # the sockets a monitor may be on
        if monitors is not None:
            self.drm.mkdir()
            for at, size in enumerate(monitors, 1):
                socket = self.drm / f'card1-DP-{at}'
                socket.mkdir()
                (socket / 'status').write_text('connected\n')
                (socket / 'modes').write_text(f'{size[0]}x{size[1]}\n1920x1080\n')
            empty = self.drm / 'card1-DP-9'                 # a socket with nothing in it
            empty.mkdir()
            (empty / 'status').write_text('disconnected\n')

    def drawn_where(self):
        return {'memory': self.memory, 'pci': self.cards, 'cpuinfo': self.cpuinfo, 'drm': self.drm}


class Made(unittest.TestCase):
    def pc(self, **what):
        made = DrawnPc(self.enterContext(tempfile.TemporaryDirectory()), **what)
        self.addCleanup(made.close)
        return made


class DrawnTests(Made):
    def look(self, pc, record=None):
        """Both looks as the command makes them: the parts' first, then the drawings' with the parts found."""
        where = pc.where(Record(twelve()) if record is None else record)
        seen, _ = found.look(**where)
        drawn = found.look_drawn([part for part, verdict, _ in seen if verdict == found.FOUND],
                                 **{key: where[key] for key in ('folder', 'usb_root', 'board_name', 'link')}, **pc.drawn_where())
        self.assertEqual([name for name, _, _ in drawn], list(drawings.NAMES))         # every drawing has its line, in the shelf's order
        for name, verdict, why in drawn:
            self.assertIn(verdict, (found.FOUND, found.NOT_FOUND, found.YOUR_WORD, found.NOT_DRAWN), name)
            self.assertTrue(why and '\n' not in why, name)
        return {name: (verdict, why) for name, verdict, why in drawn}

    def found(self, pc, record=None):
        return [name for name, (verdict, _) in self.look(pc, record).items() if verdict == found.FOUND]

    def test_a_pc_with_everything_finds_all_but_what_nothing_can_see(self):
        seen = self.look(self.pc())
        self.assertEqual([name for name in drawings.NAMES if seen[name][0] == found.FOUND], EVERY_DRAWN)
        self.assertEqual([name for name in drawings.NAMES if seen[name][0] == found.YOUR_WORD], list(YOUR_WORD))

    def test_the_board_goes_by_the_name_it_gives_itself(self):
        self.assertIn('X570 AORUS XTREME', self.look(self.pc())['board'][1])
        other = self.look(self.pc(board='B550 SOMETHING'))
        self.assertEqual(other['board'][0], found.NOT_FOUND)
        self.assertIn('B550 SOMETHING', other['board'][1])
        self.assertEqual(self.look(self.pc(board=None))['board'][0], found.NOT_FOUND)

    def test_what_stands_in_the_board_is_not_drawn_without_it_and_says_what_is_missing(self):
        seen = self.look(self.pc(board='B550 SOMETHING'))
        for name in ('memory', 'processor', 'card-top', 'card-middle', 'card-bottom'):
            self.assertEqual(seen[name][0], found.NOT_DRAWN, name)
            self.assertIn('it is here, but it is drawn only with board', seen[name][1], name)
        self.assertEqual(seen['power-supply'][0], found.FOUND)                 # it stands in the case, which is there
        self.assertEqual(self.found(self.pc(board='B550 SOMETHING')), ['power-supply', 'antenna'])

    def test_what_stands_in_the_case_is_not_drawn_without_the_twelve_fans(self):
        seen = self.look(self.pc(), Record())               # no hub in the app's record: no twelve-fans
        self.assertEqual(seen['board'][0], found.NOT_DRAWN)
        self.assertIn('drawn only with frame-5000d', seen['board'][1])
        self.assertEqual(seen['memory'][0], found.NOT_DRAWN)                   # and so on down: the board has nowhere to stand
        self.assertEqual(seen['power-supply'][0], found.NOT_FOUND)             # nothing lists a supply
        self.assertEqual(self.found(self.pc(), NO_RECORD), ['antenna'])

    def test_the_memory_goes_by_the_pcs_own_table(self):
        self.assertIn('lists 4 sticks', self.look(self.pc())['memory'][1])
        self.assertIn('lists 1 stick', self.look(self.pc(sticks=1))['memory'][1])
        for none in (0, None):
            self.assertEqual(self.look(self.pc(sticks=none))['memory'][0], found.NOT_FOUND)

    def test_the_processor_goes_by_the_kernels_name_for_it(self):
        self.assertIn(PROCESSOR, self.look(self.pc())['processor'][1])
        other = self.look(self.pc(processor='AMD Ryzen 7 5800X 8-Core Processor'))
        self.assertEqual(other['processor'][0], found.NOT_FOUND)
        self.assertIn('Ryzen 7 5800X', other['processor'][1])
        self.assertEqual(self.look(self.pc(processor=None))['processor'][0], found.NOT_FOUND)

    def test_a_card_goes_by_its_four_ids_and_the_second_drawing_needs_a_second_card(self):
        one = self.look(self.pc(cards=(ASUS,)))
        self.assertEqual([one[name][0] for name in ('card-top', 'card-middle', 'card-bottom')], [found.FOUND, found.NOT_FOUND, found.NOT_FOUND])
        self.assertIn('the PC sees 1 graphics card with its ids', one['card-top'][1])
        self.assertIn('the top slot', one['card-top'][1])                      # where it is drawn is said: no reading says where it is
        self.assertIn('card 2 of them', one['card-middle'][1])
        only = self.look(self.pc(cards=(POWERCOLOR,)))
        self.assertEqual([only[name][0] for name in ('card-top', 'card-middle', 'card-bottom')], [found.NOT_FOUND, found.NOT_FOUND, found.FOUND])
        # the same chip on another maker's card, the same maker's other model, another chip: none is the drawn card
        for other in (('1002', '7551', '1da2', 'e490'), ('1002', '7551', '1043', '0627'), ('10de', '7551', '1043', '0626')):
            seen = self.look(self.pc(cards=(other,)))
            self.assertEqual([seen[name][0] for name in ('card-top', 'card-middle', 'card-bottom')], [found.NOT_FOUND] * 3, other)
        for none in ((), None):
            self.assertEqual(self.look(self.pc(cards=none))['card-top'][0], found.NOT_FOUND)

    def test_the_card_looked_for_in_a_slot_is_the_one_the_build_names_there(self):
        """Which card is drawn in which slot is one PC's own (build.py, `cards`): what is looked for follows it."""
        self.assertEqual(found.DRAWN_CARDS, found.drawn_cards(build.get()['cards']))
        self.assertEqual(found.drawn_cards(build.sample()['cards']),
                         {'card-top': (ASUS[2:], 1, 'top'), 'card-middle': (ASUS[2:], 2, 'middle'), 'card-bottom': (POWERCOLOR[2:], 1, 'bottom')})
        other = found.drawn_cards({'card-top': 'powercolor', 'card-middle': 'turbo', 'card-bottom': 'powercolor'})
        self.assertEqual(other, {'card-top': (POWERCOLOR[2:], 1, 'top'), 'card-middle': (ASUS[2:], 1, 'middle'), 'card-bottom': (POWERCOLOR[2:], 2, 'bottom')})
        with patch.object(found, 'DRAWN_CARDS', other):
            one = self.look(self.pc(cards=(POWERCOLOR,)))
            self.assertEqual([one[name][0] for name in ('card-top', 'card-middle', 'card-bottom')], [found.FOUND, found.NOT_FOUND, found.NOT_FOUND])
            self.assertIn('card 2 of them', one['card-bottom'][1])
            both = self.look(self.pc(cards=(POWERCOLOR, ASUS, POWERCOLOR)))
            self.assertEqual([both[name][0] for name in ('card-top', 'card-middle', 'card-bottom')], [found.FOUND] * 3)
            self.assertIn('the bottom slot', both['card-bottom'][1])

    def test_the_supply_goes_by_the_name_the_hub_gives_it(self):
        self.assertEqual(self.look(self.pc())['power-supply'][1], 'the hub names its power supply HX1500i')
        other = twelve()
        other[25] = entry(25, 'HX1200i', 11, 1, 'other', 0)
        seen = self.look(self.pc(), Record(other))
        self.assertEqual(seen['power-supply'][0], found.NOT_FOUND)
        self.assertIn('HX1200i', seen['power-supply'][1])
        self.assertIn('the one drawn is the HX1500i', seen['power-supply'][1])
        named_only = twelve(psu=False)
        named_only[25] = entry(25, 'HX1500i', 5, 0, 'other', 0)             # a supply by its name alone, not by the hub's number for it
        self.assertEqual(self.look(self.pc(), Record(named_only))['power-supply'], (found.NOT_FOUND, 'the hub lists no power supply'))
        self.assertEqual(self.look(self.pc(), Record(twelve(psu=False)))['power-supply'], (found.NOT_FOUND, 'the hub lists no power supply'))
        differs = twelve()                                                  # the drawing goes by the supply's name, whatever the fans are
        del differs[13]
        self.assertEqual(self.look(self.pc(), Record(differs))['power-supply'][1], 'it is here, but it is drawn only with frame-5000d, '
                         'which is not found on this PC (the hub names its power supply HX1500i)')
        self.assertIn('the app has not written down what is on it yet', self.look(self.pc(), NO_RECORD)['power-supply'][1])
        unplugged = self.pc()
        unplugged.hubs = []                                                 # a record of another day, and no hub plugged in now
        self.assertIn('no iCUE LINK hub is plugged in', self.look(unplugged)['power-supply'][1])

    def test_the_monitor_is_never_found_and_what_is_read_of_it_is_said(self):
        verdict, why = self.look(self.pc())['monitor']
        self.assertEqual(verdict, found.YOUR_WORD)
        self.assertIn('5120 by 2160', why)
        self.assertIn('the person\'s word (SETUP.md, step 2): with their yes, "monitor" goes into the list', why)
        for none in ((), None):                         # asleep and off its socket, or no sockets to read
            verdict, why = self.look(self.pc(monitors=none))['monitor']
            self.assertEqual(verdict, found.YOUR_WORD)
            self.assertNotIn('5120', why)
        verdict, why = self.look(self.pc(monitors=((3840, 2160),)))['monitor']    # one is there, and it is another
        self.assertEqual(verdict, found.NOT_FOUND)
        self.assertEqual(self.look(self.pc(monitors=((3840, 2160), PICTURE)))['monitor'][0], found.YOUR_WORD)

    def test_the_palm_rest_is_the_persons_word_where_the_keyboard_is_and_has_no_place_without_it(self):
        self.assertEqual(self.look(self.pc())['palm-rest'][0], found.YOUR_WORD)
        self.assertEqual(self.look(self.pc(plugged=('deck',)))['palm-rest'][0], found.YOUR_WORD)      # the deck is in that keyboard
        verdict, why = self.look(self.pc(plugged=('mouse',)))['palm-rest']
        self.assertEqual(verdict, found.NOT_DRAWN)
        self.assertIn('it may be here, but it is drawn only with keyboard', why)

    def test_the_antenna_goes_by_its_usb_ids_and_the_name_it_gives_itself(self):
        self.assertEqual(self.found(self.pc(plugged=(), board=None, sticks=None, cards=None, processor=None), NO_RECORD), ['antenna'])
        self.assertIn('names itself ZWA-2', self.look(self.pc())['antenna'][1])
        self.assertEqual(self.look(self.pc(antenna=None))['antenna'][0], found.NOT_FOUND)
        # its maker's Zigbee and Thread antenna has the same two ids: by them alone it would be drawn as this one
        verdict, why = self.look(self.pc(antenna='ZBT-2'))['antenna']
        self.assertEqual(verdict, found.NOT_FOUND)
        self.assertIn('names itself ZBT-2', why)
        # the ids are there and the name cannot be read: not known for sure, so the person's word
        verdict, why = self.look(self.pc(antenna=''))['antenna']
        self.assertEqual(verdict, found.YOUR_WORD)
        self.assertIn('the person\'s word (SETUP.md, step 2): with their yes, "antenna" goes into the list', why)
        self.assertIn('no /sys', self.look(self.pc(sys=False))['antenna'][1])
        self.assertEqual(found.ANTENNA_NAME, 'ZWA-2')

    def test_an_empty_pc_finds_no_drawing_and_says_so_for_each(self):
        seen = self.look(self.pc(plugged=(), antenna=None, board=None, door=False, floors=0, sticks=None, cards=None, processor=None, monitors=None),
                         NO_RECORD)
        self.assertEqual({name: verdict for name, (verdict, _) in seen.items() if verdict != found.NOT_FOUND},
                         {'monitor': found.YOUR_WORD, 'palm-rest': found.NOT_DRAWN})

    def test_what_the_page_goes_by_is_what_is_looked_for(self):
        """The ids and names found.py goes by are the ones the page's own drawings go by."""
        ledlab = Path(__file__).resolve().parents[1] / 'ledlab'
        antenna = (ledlab / 'case-antenna.js').read_text()
        self.assertEqual(found.ANTENNA, ANTENNA)
        self.assertIn("ANTENNA_USB = Object.freeze({vendor: '%s', product: '%s'})" % found.ANTENNA, antenna)
        cards = (ledlab / 'case-gpus.js').read_text()
        self.assertIn("R9700_PCI = Object.freeze({vendor: '%s', device: '%s'})" % found.R9700, cards)
        self.assertEqual({name: (*found.R9700, *maker) for name, (maker, _, _) in found.DRAWN_CARDS.items()},
                         {'card-top': ASUS, 'card-middle': ASUS, 'card-bottom': POWERCOLOR})
        self.assertIn("maker: '1043', build: createTurboR9700", cards)
        self.assertIn("maker: '148c', build: createPowerColorR9700", cards)
        # top to bottom, as the page stands them: the card this PC's build names for each slot (with the sample build two
        # ASUS cards over the PowerColor; tests/test_case_build.py holds the page's slots and models against the shelf's)
        self.assertEqual([slot for _, _, slot in found.DRAWN_CARDS.values()], ['top', 'middle', 'bottom'])
        self.assertEqual(found.DRAWN_PICTURE, PICTURE)
        self.assertIn(found.DRAWN_BOARD, drawings.SHELF['board'].says)
        self.assertIn(found.DRAWN_PROCESSOR, drawings.SHELF['processor'].says)
        self.assertIn(found.DRAWN_SUPPLY, drawings.SHELF['power-supply'].says)
        self.assertEqual(set(found.DRAWN_CARDS) | {'board', 'memory', 'processor', 'power-supply', 'monitor', 'palm-rest', 'antenna'}, set(drawings.NAMES))


class CommandTests(Made):
    def run_main(self, pc, record):
        lines = []
        code = found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(record))
        return code, lines

    def test_it_prints_a_line_for_every_drawing_and_the_drawn_line_as_json_beside_the_parts_line(self):
        code, lines = self.run_main(self.pc(), Record(twelve()))
        self.assertEqual(code, 0)
        table = drawn_table(lines)
        for name in drawings.NAMES:                     # each line says what the thing is, by its maker's name
            line, = [line for line in table if line.startswith(f'  {name} ')]
            self.assertIn(drawings.SHELF[name].says + ': ', line, name)
        said = json.loads('{' + parts_line(lines) + ',' + drawn_line(lines) + '}')
        self.assertEqual(said, {'parts': EVERY_FOUND, 'drawn': EVERY_DRAWN})
        self.assertEqual(lines.index(drawn_line(lines)), lines.index(parts_line(lines)) + 1)
        self.assertFalse(set(YOUR_WORD) & set(said['drawn']))
        apart, = [line for line in lines if line.startswith('Not in the "drawn" line')]      # said apart
        self.assertIn('monitor, palm-rest', apart)
        # and what it prints is a config's parts and drawings, right as it stands
        self.assertEqual(config.check(said), ({**config.check({})[0], 'parts': tuple(EVERY_FOUND), 'drawn': tuple(EVERY_DRAWN)}, []))

    def test_a_drawing_that_is_here_and_has_nowhere_to_stand_is_not_in_the_line(self):
        code, lines = self.run_main(self.pc(board='B550 SOMETHING'), Record(twelve()))
        self.assertEqual(json.loads('{' + drawn_line(lines) + '}'), {'drawn': ['power-supply', 'antenna']})
        line, = [line for line in drawn_table(lines) if line.startswith('  card-top ')]
        self.assertIn('not drawn', line)
        # the line it prints is always right as a config beside the parts line it prints
        said = json.loads('{' + parts_line(lines) + ',' + drawn_line(lines) + '}')
        self.assertEqual(config.check(said)[1], [])

    def test_an_empty_pc_names_no_drawing(self):
        pc = self.pc(plugged=(), antenna=None, board=None, door=False, sticks=None, cards=None, processor=None, monitors=None)
        code, lines = self.run_main(pc, NO_RECORD)
        self.assertEqual((code, drawn_line(lines)), (0, '  "drawn": []'))
        self.assertTrue(any(line.startswith('Not in the "drawn" line') and 'monitor' in line for line in lines))

    def test_a_drawings_look_that_fails_is_said_and_the_parts_stand(self):
        lines = []
        pc = self.pc()
        with patch.object(found, 'look_drawn', side_effect=RuntimeError('a surprise')):
            self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(Record(twelve()))), 0)
        self.assertEqual((parts_line(lines), drawn_line(lines)), ('  "parts": ' + json.dumps(EVERY_FOUND), '  "drawn": []'))
        self.assertEqual(len([line for line in drawn_table(lines) if 'a surprise' in line]), len(drawings.NAMES))
        lines.clear()                                   # and when the parts could not be looked for, no drawing is looked for
        with patch.object(found, 'look', side_effect=RuntimeError('another')), patch.object(found, 'look_drawn') as second:
            self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(Record(twelve()))), 0)
        second.assert_not_called()
        self.assertEqual((parts_line(lines), drawn_line(lines)), ('  "parts": []', '  "drawn": []'))

    def test_the_hubs_are_looked_for_and_the_record_is_read_once_for_both_looks(self):
        pc = self.pc()
        where, looked, read = pc.where(Record(twelve())), [], []
        real = found.hub_record

        def link():
            looked.append(1)
            return list(pc.hubs)

        def record(path):
            read.append(path)
            return real(path)
        with patch.object(found, 'hub_record', record):
            self.assertEqual(found.main([], lambda line: None, drawn=pc.drawn_where(), **{**where, 'link': link}), 0)
        self.assertEqual((len(looked), read), (1, [where['folder'] / found.RECORD]))

        def fails(path):                                # an error is answered again too, not read again
            read.append(path)
            raise OSError('a surprise')
        lines = []
        with patch.object(found, 'hub_record', fails):
            self.assertEqual(found.main([], lines.append, drawn=pc.drawn_where(), **where), 0)
        self.assertEqual(len(read), 2)
        self.assertEqual(len([line for line in lines if 'cannot be read (OSError)' in line]), 3)       # the fans, the supply, and the drawn supply

    def test_it_opens_nothing_for_writing(self):
        """The whole command over a PC with every part and every drawing: every file it
        opens is opened to be read, none of them under /dev."""
        pc, record, opened = self.pc(), Record(twelve()), []
        where = pc.where(record)
        real_open, real_os_open = builtins.open, os.open

        def watched_open(file, mode='r', *args, **kwargs):
            opened.append((os.fspath(file) if not isinstance(file, int) else file, mode))
            return real_open(file, mode, *args, **kwargs)

        def watched_os_open(path, flags, *args, **kwargs):
            opened.append((os.fspath(path), 'w' if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND) else 'r'))
            return real_os_open(path, flags, *args, **kwargs)
        with patch.object(builtins, 'open', watched_open), patch.object(os, 'open', watched_os_open), \
                contextlib.redirect_stdout(io.StringIO()) as said:
            self.assertEqual(found.main([], drawn=pc.drawn_where(), **where), 0)
        self.assertIn('"drawn": ' + json.dumps(EVERY_DRAWN), said.getvalue())
        read = {str(path) for path, _ in opened}
        # the drawings' facts were read, from the made-up PC (the memory table is read through pathlib, which these two do not watch)
        self.assertIn(str(pc.cpuinfo), read)
        self.assertTrue(any(path.startswith(str(pc.cards)) for path in read) and any(path.startswith(str(pc.drm)) for path in read))
        for path, mode in opened:
            self.assertEqual(mode.replace('b', '').replace('t', ''), 'r', path)
            self.assertFalse(str(path).startswith('/dev/'), path)
            self.assertTrue(str(path).startswith(str(pc.folder)) or not str(path).startswith(('/sys', '/proc', '/run')), path)
        self.assertIn(str(where['folder'] / found.RECORD), read)


if __name__ == '__main__':
    unittest.main()

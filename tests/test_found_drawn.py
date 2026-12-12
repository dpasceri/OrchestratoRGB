"""orchestratorgb/pc/found.py's second look: which of the things the page only draws (orchestratorgb/page/drawings.py)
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
import tempfile
import unittest
from unittest.mock import patch

from orchestratorgb.page import drawings
from orchestratorgb.pc import found
from tests.test_found import OWNERS, Pc, Record, twelve

# Graphics cards as a PC's own files give their ids (orchestratorgb/pc/pci_cards.py: the card's two, then its
# maker's two for that model), a processor as the kernel names it, and a monitor's own picture.
ASUS, POWERCOLOR = ('1002', '7551', '1043', '0626'), ('1002', '7551', '148c', '2443')
PROCESSOR = 'AMD Ryzen 9 5900XT 16-Core Processor'
PICTURE = (5120, 2160)
ANTENNA = ('303a', '4001')
# A card of each model the program's build draws, as many of each as it draws (found.DRAWN_CARDS): which card a
# slot holds is a PC's own (build.py), and a PC with every card drawing's card has these, whichever that is.
EVERY_CARD = tuple((*found.R9700, *maker) for maker, _, _ in found.DRAWN_CARDS.values())
# What nothing can see among the drawings, and what a PC with everything has found.
YOUR_WORD = ('monitor', 'palm-rest')
EVERY_DRAWN = [name for name in drawings.NAMES if name not in YOUR_WORD]


def drawn_line(lines):
    """The one line of the command's that is the `drawn` line for a build, as it was printed."""
    line, = [line for line in lines if line.startswith('  "drawn": ')]
    return line


def drawn_table(lines):
    """The command's second table: from the line that says what the drawings are to the lines for the config."""
    first = next(at for at, line in enumerate(lines) if line.startswith('Which of the things this project only draws'))
    return lines[first:next(at for at, line in enumerate(lines) if line.startswith("For this PC's config.json"))]


class DrawnPc(Pc):
    """tests/test_found.py's made-up PC, and of it what the drawings' look reads."""

    def __init__(self, folder, antenna='ZWA-2', sticks=4, cards=EVERY_CARD, processor=PROCESSOR, monitors=(PICTURE,), **what):
        """`antenna`: the name the device with the antenna's ids gives itself; '' for one whose
        name cannot be read, None for no such device."""
        what.setdefault('plugged', (*OWNERS, ('1b1c', '0c23')))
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


class CommandTests(Made):
    def run_main(self, pc, record):
        lines = []
        code = found.main([], lines.append, drawn=pc.drawn_where(), **pc.where(record))
        return code, lines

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
        # the `parts` line is for the config and the `drawn` line for the build, each under the file's own heading
        lines = said.getvalue().splitlines()
        heads = [at for at, line in enumerate(lines) if line.startswith("For this PC's ")]
        self.assertEqual([lines[at].split(' (')[0] for at in heads], ["For this PC's config.json", "For this PC's build.json"])
        self.assertTrue(heads[0] < lines.index(next(line for line in lines if line.startswith('  "parts": '))) < heads[1]
                        < lines.index(drawn_line(lines)), lines)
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

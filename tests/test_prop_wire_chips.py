"""Property checks for the bytes the app sends to the RAM sticks' light chip, tried on
many made-up inputs (tests/props.py) through a made-up transport: an SMBus transfer is
kept as the driver hands it over, and no device node is opened. Beside the rule is where
it is written down. The made-up transports of the board's chip and of the Stream Deck
(FeatureLine, ChipModel, DeckWire, ...) and the makers of their inputs stay here too,
shared with other files. The fast lights are in test_prop_wire.py."""
from collections import deque
from contextlib import ExitStack
import struct
import unittest
from unittest import mock

from orchestratorgb.devices import board, it8297, ram
from orchestratorgb.devices.deck import deck as deckmod
from tests.props import Gen, colours, floats, forall, ints, lists, one_of, sampled, tuples


def in_range():
    """A colour as the strip, the RAM and the board are handed one: whole numbers or
    fractions inside 0..255 (state.rgb and every look keep them there)."""
    return one_of(colours(), tuples(*[floats(0, 255.999)] * 3))


def any_colour():
    """A colour from anywhere, past either end too: board.steady is the one that clamps."""
    return tuples(*[one_of(floats(-500, 1000), sampled((0.0, 255.0, 255.9, 256.0, -0.5, -1.0)))] * 3)


# -- the board's chip: the case strip and the board's sections -------------------------

class FeatureLine:
    """The chip's feature reports as a made-up ioctl: each report set is kept as sent."""

    def __init__(self):
        self.sent = []

    def ioctl(self, fd, request, buf, mutate=False):
        assert request == it8297.HIDIOCSFEATURE, hex(request)
        self.sent.append(bytes(buf))


def on_chip(line, clock):
    stack = ExitStack()
    stack.enter_context(mock.patch.object(it8297, 'fcntl', line))
    stack.enter_context(mock.patch.object(it8297, 'time', clock))
    stack.enter_context(mock.patch.object(board, 'time', clock))
    return stack


def chip():
    dev = it8297.IT8297.__new__(it8297.IT8297)
    dev.fd, dev.product, dev.bo = None, 'IT8297', (0, 1, 2)
    return dev


EFFECT = struct.Struct('<BBIIBBBBIIHHHHBBBB')       # it8297.effect's packet


class ChipModel:
    """The chip as docs/HARDWARE.md has it: an effect packet puts a programme in a slot,
    and a slot shows what it holds from the apply that names it on (bit `slot` of the
    apply's mask; the fast apply CC 28 FF names them all)."""

    def __init__(self):
        self.held, self.shown, self.applied = {}, {}, []

    def take(self, report, now=None):
        assert len(report) == it8297.BUF and report[0] == it8297.REPORT_ID, report[:4].hex()
        if 0x20 <= report[1] < 0x28:
            fields = EFFECT.unpack_from(report)
            colour = fields[8]
            self.held[report[1] - 0x20] = (fields[5], (colour >> 16 & 0xFF, colour >> 8 & 0xFF, colour & 0xFF),
                                           fields[10], fields[11], fields[12], fields[7])
        elif report[1] == 0x28:
            mask = struct.unpack_from('<I', report, 2)[0]
            for slot in range(8):
                if mask >> slot & 1:
                    self.shown[slot] = self.held.get(slot)
                    self.applied.append((slot, now))


def programmes():
    """A section's programme as board.py makes them: steady in any colour (clamped
    there), or a fade within the times its looks use."""
    fade = Gen(lambda rnd: board.fade(any_colour()(rnd), rnd.randint(400, 1600), rnd.randint(400, 1600),
                                      rnd.choice((200, rnd.randint(0, 400))), rnd.choice((0, 70, rnd.randint(0, 255)))))
    return one_of(any_colour().map(board.steady), fade)


# -- the RAM -----------------------------------------------------------------------------

class Bus:
    """The SMBus as a made-up ioctl, read as the kernel's I2C_SMBUS call is: each
    transfer kept as (fd, read or write, command, size, its word or byte)."""

    def __init__(self):
        self.transfers = []

    def ioctl(self, fd, request, arg):
        assert request == ram.I2C_SMBUS, hex(request)
        data = arg.data.contents
        self.transfers.append((fd, arg.read_write, arg.command, arg.size,
                               data.word if arg.size == ram.SMBUS_WORD_DATA else data.byte))


class ENE:
    """An ENE controller as ram.py's map has it: a word on command 0 points at a
    register, its high byte first on the wire; a byte on command 1 writes the register
    pointed at."""

    def __init__(self):
        self.pointer, self.registers, self.written = None, {}, []

    def take(self, read_write, command, size, value):
        if command == 0:
            self.pointer = (value & 0xFF) << 8 | value >> 8
        else:
            self.registers[self.pointer] = value
            self.written.append(self.pointer)


class RamTests(unittest.TestCase):
    @forall(lists(lists(lists(in_range(), min_size=5, max_size=5), min_size=2, max_size=2), min_size=1, max_size=8))
    def test_each_stick_holds_every_frame_red_blue_green_by_single_byte_writes_and_only_what_changed(self, frames):
        """ram.ENEDirect: "colors at 0x8000+3*led in R,B,G order, apply latch at 0x80A0. A
        shadow copy makes update_leds() delta-only". docs/HARDWARE.md: "Use the
        established single-byte register writes. Block writes previously wedged this
        bus/controller combination.\""""
        bus, sticks = Bus(), {10: ENE(), 11: ENE()}
        dev = ram.ENEDirect.__new__(ram.ENEDirect)
        dev.fd, dev.shadow = {0: 10, 1: 11}, {0: [None] * 5, 1: [None] * 5}
        last = {0: [None] * 5, 1: [None] * 5}
        with mock.patch.object(ram, 'fcntl', bus):
            for frame in frames:
                for stick, lights in enumerate(frame):
                    bus.transfers.clear()
                    dev.update_leds(stick, lights)
                    for fd, read_write, command, size, value in bus.transfers:
                        self.assertEqual((fd, read_write), (dev.fd[stick], ram.SMBUS_WRITE))
                        self.assertIn((command, size), ((0, ram.SMBUS_WORD_DATA), (1, ram.SMBUS_BYTE_DATA)))
                    ene = sticks[dev.fd[stick]]
                    ene.written.clear()
                    for _, read_write, command, size, value in bus.transfers:
                        ene.take(read_write, command, size, value)
                    whole = [tuple(int(c) for c in colour) for colour in lights]
                    for i, (r, g, b) in enumerate(whole):
                        at = ram.ENEDirect.COLORS + 3 * i
                        self.assertEqual((ene.registers[at], ene.registers[at + 1], ene.registers[at + 2]), (r, b, g))
                    changed = [i for i in range(5) if whole[i] != last[stick][i]]
                    self.assertEqual(sorted({(at - ram.ENEDirect.COLORS) // 3 for at in ene.written if at < ram.ENEDirect.APPLY}),
                                     changed)
                    self.assertEqual(ene.written[-1:] == [ram.ENEDirect.APPLY], bool(changed))
                    if changed:
                        self.assertEqual(ene.registers[ram.ENEDirect.APPLY], 1)
                    last[stick] = whole


# -- the deck ----------------------------------------------------------------------------

class DeckWire(deckmod.Deck):
    """The deck as a made-up node: its feature reports and its output reports are kept
    in order, and its input reports come from `reports`."""

    def __init__(self, reports=()):
        self._locks()
        self._sent, self.last_ping = {}, 0.0
        self.keys_down, self.enc_down = [False] * deckmod.KEYS, [False, False]
        self.features, self.pages, self.reports = [], [], deque(reports)

    def _ioctl(self, request, buf):
        self.features.append((request, bytes(buf)))

    def _write(self, packet):
        self.pages.append(bytes(packet))

    def read(self, timeout=0.0):
        return self.reports.popleft() if self.reports else b''


def pictures():
    """A JPEG's bytes as far as the pages care: any length, often one either side of a
    page's worth."""
    sizes = one_of(ints(1, 6000), ints(1, 6).map(lambda pages: pages * 1016 + (-1, 0, 1)[pages % 3]),
                   ints(1, 6).map(lambda pages: pages * 1008 + (-1, 0, 1)[pages % 3]))
    return Gen(lambda rnd: rnd.randbytes(sizes(rnd)))


def read_pages(pages, head, room):
    """The pages read back by their documented head: (the head's fields, each page's
    data joined)."""
    fields, data = [], b''
    for page in pages:
        assert len(page) == deckmod.OUT_LEN, len(page)
        fields.append(head.unpack_from(page))
        data += page[head.size:]
    return fields, data


if __name__ == '__main__':
    unittest.main()

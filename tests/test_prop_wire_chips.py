"""Property checks for the bytes the app sends to the board's chip (the case strip
and the board's three sections), the RAM sticks and the Stream Deck, and for what it
reads from the deck. Each rule is tried on many made-up inputs (tests/props.py)
through made-up transports: a feature report, an SMBus transfer or a deck page is
kept as the driver hands it over, and no device node is opened. Beside each rule is
where it is written down. The fast lights are in test_prop_wire.py."""
from collections import deque
from contextlib import ExitStack
import math
import struct
import unittest
from unittest import mock

from ledlab import board, deck as deckmod, it8297, ram
from ledlab.case_strip import CLOCKED_LEN, STRIP_LEN
from tests.props import Gen, booleans, bytes_, colours, floats, forall, ints, lists, one_of, sampled, tuples
from tests.test_prop_wire import Clock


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


class StripTests(unittest.TestCase):
    @forall(one_of(lists(in_range(), max_size=70), lists(in_range(), min_size=CLOCKED_LEN, max_size=CLOCKED_LEN),
                   lists(in_range(), min_size=STRIP_LEN, max_size=STRIP_LEN)),
            sampled((it8297.HDR_STRIP_DATA, 0x59, 0x62, 0x63)))
    def test_a_strip_frame_goes_19_lights_a_packet_green_red_blue_each_at_its_offset(self, lights, pipe):
        # docs/HARDWARE.md: "Case strip: IT8297 D_LED1 only, header 7 / data pipe 0x58, GRB";
        # it8297.strip_data: "19 LEDs per packet, paced, in the case strip's GRB wire order"
        line = FeatureLine()
        with on_chip(line, Clock()):
            chip().strip_data(pipe, lights)
        data = bytearray()
        for report in line.sent:
            self.assertEqual(len(report), it8297.BUF)
            rid, sent_to, offset, count = struct.unpack_from('<BBHB', report)
            self.assertEqual((rid, sent_to, offset), (it8297.REPORT_ID, pipe, len(data)))
            self.assertTrue(0 < count <= 57 and count % 3 == 0, count)
            self.assertFalse(any(report[5 + count:]))
            data += report[5:5 + count]
        self.assertEqual(len(line.sent), math.ceil(len(lights) / 19))
        self.assertEqual(bytes(data), b''.join(bytes((int(g), int(r), int(b))) for r, g, b in lights))

    @forall(ints(0, 7), sampled((it8297.EFFECT_NONE, it8297.EFFECT_STATIC, it8297.EFFECT_PULSE, it8297.EFFECT_COLORCYCLE)),
            colours(), ints(0, 255), ints(0, 255), lists(ints(0, 65535), min_size=4, max_size=4),
            lists(ints(0, 255), min_size=4, max_size=4))
    def test_an_effect_reads_back_from_its_packet_with_the_colour_blue_green_red(self, slot, kind, colour, top, floor, times, more):
        # board.py: a section takes "a steady colour, or a fade the chip runs by itself";
        # the colour's bytes go blue, green, red (tests/test_board.py's packing, for every colour)
        line = FeatureLine()
        with on_chip(line, Clock()):
            chip().effect(slot, kind, colour, top, *times, *more, floor=floor)
        (report,) = line.sent
        r, g, b = colour
        self.assertEqual(EFFECT.unpack_from(report), (it8297.REPORT_ID, 0x20 + slot, 1 << slot, 0, 0, kind, top, floor,
                                                      b | g << 8 | r << 16, 0, *times, *more))
        self.assertEqual(report[14:17], bytes((b, g, r)))
        self.assertFalse(any(report[EFFECT.size:]))


def programmes():
    """A section's programme as board.py makes them: steady in any colour (clamped
    there), or a fade within the times its looks use."""
    fade = Gen(lambda rnd: board.fade(any_colour()(rnd), rnd.randint(400, 1600), rnd.randint(400, 1600),
                                      rnd.choice((200, rnd.randint(0, 400))), rnd.choice((0, 70, rnd.randint(0, 255)))))
    return one_of(any_colour().map(board.steady), fade)


class BoardTests(unittest.TestCase):
    def sections(self, line, clock):
        sections = board.Board(chip())
        sections.claim()
        line.sent.clear()
        return sections

    @forall(lists(lists(any_colour(), min_size=3, max_size=3), min_size=1, max_size=8), runs=120)
    def test_the_chip_shows_each_steady_picture_with_one_apply_for_what_changed(self, pictures):
        """docs/HARDWARE.md: "Each takes one colour: a steady effect in its slot, then an
        apply that names the slot." board.Board.show: steady colours go "section by
        section, the last bringing one apply for all that changed"; only what differs
        from what the chip has is queued."""
        line, clock, model = FeatureLine(), Clock(0.0), ChipModel()
        with on_chip(line, clock):
            sections = self.sections(line, clock)
            before = None
            for picture in pictures:
                clock.now += board.PERIOD
                wanted = [board.steady(colour) for colour in picture]
                sections.show(clock.now, wanted)
                while sections.step(clock.now):
                    pass
                sent, line.sent[:] = list(line.sent), []
                changed = [slot for slot, now, then in zip(it8297.BOARD_SLOTS, wanted, before or [None] * 3) if now != then]
                effects = [report for report in sent if report[1] != 0x28]
                applies = [report for report in sent if report[1] == 0x28]
                self.assertEqual(sorted(report[1] - 0x20 for report in effects), sorted(changed))
                self.assertEqual(len(applies), 1 if changed else 0)
                if changed:
                    self.assertEqual(sent[-1], applies[0])
                    self.assertEqual(struct.unpack_from('<I', applies[0], 2)[0], sum(1 << slot for slot in changed))
                for report in sent:
                    model.take(report)
                shown = [steady[1] for steady in wanted]
                self.assertTrue(all(0 <= c <= 255 and type(c) is int for colour in shown for c in colour))
                self.assertEqual([model.shown[slot] for slot in it8297.BOARD_SLOTS],
                                 [(it8297.EFFECT_STATIC, colour, 0, 0, 0, 0) for colour in shown])
                self.assertEqual(sections.picture(clock.now), shown)
                before = wanted

    @forall(lists(programmes(), min_size=3, max_size=3), lists(sampled((0.0, 0.8, 1.6, 0.05, 1.234)), min_size=3, max_size=3),
            runs=120)
    def test_a_picture_with_a_fade_goes_whole_each_section_with_its_own_apply_at_its_own_time(self, wanted, delays):
        """board.Board.show: "A picture with a fade in it, or replacing one, goes whole, each
        section's packet with its own apply at its own start time, so the fades keep the
        places they were given." The worker sends one packet a pass (Board.step), so two
        sections starting together go a pass apart: none goes before its time, and they go
        in the order of their times."""
        if not any(programme[0] == 'fade' for programme in wanted):
            wanted[0] = board.fade((200, 10, 0), 600, 1600)
        line, clock, model = FeatureLine(), Clock(0.0), ChipModel()
        with on_chip(line, clock):
            sections = self.sections(line, clock)
            start = clock.now = 5.0
            sections.show(start, wanted, tuple(delays))
            while clock.now < start + max(delays) + 0.05:
                sections.step(clock.now)
                for report in line.sent:
                    model.take(report, clock.now)
                line.sent.clear()
                clock.now = round(clock.now + 0.01, 6)
        self.assertEqual(sorted(slot for slot, _ in model.applied), sorted(it8297.BOARD_SLOTS))
        due = {slot: start + delay for slot, delay in zip(it8297.BOARD_SLOTS, delays)}
        self.assertEqual([due[slot] for slot, _ in model.applied], sorted(due.values()))
        for slot, programme in zip(it8297.BOARD_SLOTS, wanted):
            ((at,),) = [(at,) for s, at in model.applied if s == slot]
            self.assertTrue(due[slot] <= at <= due[slot] + 0.0301, (slot, due[slot], at))
            if programme[0] == 'fade':
                _, colour, up, down, held, floor = programme
                self.assertEqual(model.shown[slot], (it8297.EFFECT_PULSE, colour, up, down, held, floor))
            else:
                self.assertEqual(model.shown[slot], (it8297.EFFECT_STATIC, programme[1], 0, 0, 0, 0))

    @forall(programmes(), floats(0, 1e5))
    def test_what_is_reported_for_a_section_stays_between_its_floor_and_its_colour(self, programme, since):
        # board.level: "How bright a programme stands `since` seconds after it was sent, 0 to 1"
        level = board.level(programme, since)
        floor = programme[5] if programme[0] == 'fade' else 255
        self.assertTrue(floor / 255 - 1e-12 <= level <= 1.0 + 1e-12, level)
        for c in programme[1]:
            self.assertTrue(int(c * floor / 255) - 1 <= int(c * level) <= c)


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


class DeckTests(unittest.TestCase):
    @forall(ints(0, deckmod.KEYS - 1), pictures())
    def test_a_keys_picture_goes_in_1024_byte_pages_that_put_it_back_together(self, key, jpeg):
        # deck.py: "02 07 k last len16 page16 + 1016 B    JPEG pages for key k"
        dev = DeckWire()
        dev.key_jpeg(key, jpeg)
        fields, _ = read_pages(dev.pages, struct.Struct('<BBBBHH'), 1016)
        count = math.ceil(len(jpeg) / 1016)
        self.assertEqual(fields, [(2, 7, key, int(n == count - 1), min(1016, len(jpeg) - 1016 * n), n) for n in range(count)])
        self.assertEqual(b''.join(page[8:8 + length] for page, (*_, length, _) in zip(dev.pages, fields)), jpeg)
        self.assertTrue(all(not any(page[8 + length:]) for page, (*_, length, _) in zip(dev.pages, fields)))

    @forall(pictures(), ints(0, deckmod.LCD_W), ints(0, deckmod.PANEL_H), ints(1, deckmod.LCD_W), ints(1, deckmod.PANEL_H))
    def test_a_screen_picture_goes_in_1024_byte_pages_that_put_it_back_together(self, jpeg, x, y, w, h):
        # deck.py: "02 0c x16 y16 w16 h16 last page16 len16 00 + 1008 B   LCD region JPEG"
        dev = DeckWire()
        dev.lcd_jpeg(jpeg, x, y, w, h)
        fields, _ = read_pages(dev.pages, struct.Struct('<BBHHHHBHHB'), 1008)
        count = math.ceil(len(jpeg) / 1008)
        self.assertEqual(fields, [(2, 0x0C, x, y, w, h, int(n == count - 1), n, min(1008, len(jpeg) - 1008 * n), 0)
                                  for n in range(count)])
        self.assertEqual(b''.join(page[16:16 + field[8]] for page, field in zip(dev.pages, fields)), jpeg)

    @forall(lists(tuples(ints(0, deckmod.KEYS - 1), colours(), booleans()), max_size=40),
            one_of(floats(-1000, 1000), ints(-1000, 1000)))
    def test_feature_reports_are_32_bytes_and_a_key_colour_goes_only_when_it_changed(self, fills, percent):
        # deck.py: "03 08 pct brightness 0-100", "03 06 k r g b fill key k"; deck.Deck: "only
        # changed pixels are re-sent"
        dev = DeckWire()
        dev.brightness(percent)
        last, expected = {}, [bytes((3, 8, max(0, min(100, int(percent)))))]
        for key, colour, force in fills:
            self.assertEqual(dev.key_color(key, *colour, force=force), force or last.get(key) != colour)
            if force or last.get(key) != colour:
                expected.append(bytes((3, 6, key, *colour)))
                last[key] = colour
        self.assertEqual([buf for _, buf in dev.features], [report.ljust(deckmod.FEATURE_LEN, b'\0') for report in expected])
        self.assertTrue(all(request == deckmod.HIDIOCSFEATURE(deckmod.FEATURE_LEN) for request, _ in dev.features))

    @forall(lists(colours(), min_size=8, max_size=8), lists(tuples(sampled((0, 1)), ints(0, 3)), max_size=6))
    def test_each_rings_four_colours_land_on_its_own_four_pixels_and_only_changes_go_again(self, rings, heals):
        # deck.py: "dial ring pixel p (4 per ring; enc0 = 4..7, enc1 = 0..3)", each ring turned
        # by RING_OFFSET; ring_colors: "Pixel `heal` (0-3) goes even when unchanged"
        dev, clock = DeckWire(), Clock()
        with mock.patch.object(deckmod, 'time', clock):
            for enc in (0, 1):
                dev.ring_colors(enc, rings[4 * enc:4 * enc + 4])
            first = {buf[2]: tuple(buf[3:6]) for _, buf in dev.features}
            expected = {deckmod.RING_BASE[enc] + i: rings[4 * enc + (i + deckmod.RING_OFFSET[enc]) % 4]
                        for enc in (0, 1) for i in range(4)}
            self.assertEqual(first, expected)
            self.assertEqual(sorted(first), list(range(8)))
            for enc, heal in heals:
                dev.features.clear()
                dev.ring_colors(enc, rings[4 * enc:4 * enc + 4], heal)
                (sent,) = dev.features
                self.assertEqual(sent[1][2], deckmod.RING_BASE[enc] + (heal - deckmod.RING_OFFSET[enc]) % 4)
        self.assertGreaterEqual(clock.now - 1000.0, deckmod.RING_GAP_S * (8 + len(heals)) - 1e-9)   # each one paced

    @forall(lists(floats(0, 0.3), min_size=1, max_size=60), runs=100)
    def test_the_keep_alive_goes_whenever_half_a_second_has_passed_and_never_sooner(self, gaps):
        # deck.py: "03 27 keep-alive ping, every 500 ms or the deck reverts". The half second
        # is written out here, not read from deck.PING_S, so a change to it fails this test.
        dev, clock = DeckWire(), Clock()
        with mock.patch.object(deckmod, 'time', clock):
            dev.ping(force=True)
            pings = [clock.now]
            for gap in gaps:
                clock.now += gap
                dev.features.clear()
                dev.ping()
                if dev.features:
                    self.assertEqual(dev.features[0][1], bytes((3, 0x27)).ljust(32, b'\0'))
                    pings.append(clock.now)
                self.assertLess(clock.now - pings[-1], 0.5)
        self.assertTrue(all(after - before >= 0.5 for before, after in zip(pings, pings[1:])))

    @forall(lists(one_of(tuples(sampled(('keys',)), lists(booleans(), min_size=12, max_size=12)),
                         tuples(sampled(('press',)), lists(booleans(), min_size=2, max_size=2)),
                         tuples(sampled(('turn',)), lists(ints(-128, 127), min_size=2, max_size=2)),
                         tuples(sampled(('touch',)), tuples(ints(0, 5), ints(0, 65535), ints(0, 65535))),
                         tuples(sampled(('status',)), bytes_(10, 10))), max_size=12), bytes_(0, 400))
    def test_presses_turns_and_touches_read_back_from_their_reports(self, said, noise):
        """deck.py's input report 01: "type 00 = key states at 4+k, 03 = encoder (sub at
        [4]: 00 press states at 5+e, 01 rotate int8 at 5+e), 02 = LCD touch (sub [4]: 1 tap
        2 long 3 swipe; x16 at 6, y16 at 8 ...), 20 = periodic status". A key or a knob
        is said when its state changes; a turn of 0 is no turn."""
        reports, expected, keys, knobs = [], [], [False] * 12, [False] * 2
        for kind, value in said:
            report = bytearray(noise.ljust(deckmod.IN_LEN, b'\0')[:deckmod.IN_LEN])
            report[0] = 1
            if kind == 'keys':
                report[1], report[4:16] = 0, bytes(value)
                expected += [('key', k, down) for k, down in enumerate(value) if down != keys[k]]
                keys = list(value)
            elif kind == 'press':
                report[1], report[4], report[5:7] = 3, 0, bytes(value)
                expected += [('enc', e, down) for e, down in enumerate(value) if down != knobs[e]]
                knobs = list(value)
            elif kind == 'turn':
                report[1], report[4], report[5:7] = 3, 1, bytes(turn & 0xFF for turn in value)
                expected += [('rotate', e, turn) for e, turn in enumerate(value) if turn]
            elif kind == 'touch':
                how, x, y = value
                report[1], report[4], report[6:10] = 2, how, struct.pack('<HH', x, y)
                expected.append(('touch', {1: 'tap', 2: 'long', 3: 'swipe'}.get(how, how), x, y))
            else:
                report[1], report[2:12] = 0x20, value
                expected.append(('status', bytes(report[:16])))
            reports.append(bytes(report))
        self.assertEqual(list(DeckWire(reports).events()), expected)

    @forall(bytes_(32, 32))
    def test_any_firmware_reply_reads_as_text_and_never_an_error(self, reply):
        dev = DeckWire()
        dev._ioctl = lambda request, buf: buf.__setitem__(slice(0, 32), reply)
        self.assertIsInstance(dev.firmware(), str)


if __name__ == '__main__':
    unittest.main()

"""Property checks for the bytes the app sends to the two desk lights it writes
itself: the GALLEON keyboard's reports and the ST100 headset stand's. Each rule is
tried on many made-up inputs (tests/props.py) through a made-up node that keeps what
it is written and answers as the device's layout says; no device node is opened.
Beside each rule is where it is written down. The fast lights' other frames are in
test_prop_wire.py."""
from collections import deque
from contextlib import ExitStack
import struct
import unittest
from unittest import mock

from ledlab import engine, galleon, st100
from tests.props import bytes_, floats, forall, ints, lists, sampled
from tests.test_prop_wire import Clock, float_colours, levels, plain_pack, strand


# -- the keyboard ---------------------------------------------------------------------------

def echo(report):
    """The keyboard's answer to a report: three zeros, the command's first byte, a status
    (galleon.py: "[0x00 0x00 0x00][command byte][status][data...]")."""
    return [bytes(3) + report[4:5] + bytes(124)]


class KeyboardWire:
    """The keyboard's command interface as a made-up file: every write is kept and is
    answered with what `answer` gives for it; it stands in for galleon's os and select."""

    def __init__(self, answer=echo):
        self.written, self.waiting, self.answer = [], deque(), answer

    def write(self, fd, data):
        self.written.append(bytes(data))
        self.waiting.extend(self.answer(bytes(data)))
        return len(data)

    def read(self, fd, size):
        return self.waiting.popleft()[:size]

    def select(self, readable, writable, failed, timeout=None):
        return (list(readable) if self.waiting else []), [], []


def keyboard(clock):
    kb = galleon.Galleon.__new__(galleon.Galleon)
    kb.fd, kb.timeout, kb.firmware = 3, 0.5, None
    kb.last_ka = kb.last_sw = clock.now
    return kb


def on_keyboard(wire, clock):
    stack = ExitStack()
    for name, stand_in in (('os', wire), ('select', wire), ('time', clock)):
        stack.enter_context(mock.patch.object(galleon, name, stand_in))
    return stack


def keyboard_frame(written):
    """The colour frame read back from the keyboard's reports as galleon.py lays them
    out: 129 bytes each, the report id 0 and 00 01 00, the command (06 01 the first,
    07 01 the rest), then that report's part of u16 length | 00 00 | 12 00 | the
    colours. Gives the colours and whatever follows them in the last report."""
    stream = b''
    for n, report in enumerate(written):
        assert len(report) == galleon.WRITE_LEN and report[:4] == bytes((0, 0, 1, 0)), report[:8].hex()
        assert report[4:6] == (galleon.CMD_WRITE_COLOR if n == 0 else galleon.CMD_SUB_COLOR), report[:8].hex()
        stream += report[6:]
    length = struct.unpack_from('<H', stream)[0]
    assert stream[2:6] == bytes((0, 0, 0x12, 0)), stream[:6].hex()
    return stream[6:6 + length], stream[6 + length:]


class KeyboardTests(unittest.TestCase):
    @forall(bytes_(0, 440))
    def test_every_frame_goes_out_whole_at_440_bytes(self, data):
        # docs/HARDWARE.md, GALLEON top light bar (seen by eye on a real one): "The bar is only
        # all ours when the whole 440-byte frame is sent ... The driver pads every frame to 440."
        wire, clock = KeyboardWire(), Clock()
        kb = keyboard(clock)
        with on_keyboard(wire, clock):
            kb.write_raw(data)
        self.assertEqual(len(wire.written), 4)
        colours, rest = keyboard_frame(wire.written)
        self.assertEqual(colours, data + bytes(galleon.MAX_DATA - len(data)))
        self.assertFalse(any(rest))

    @forall(ints(galleon.MAX_DATA + 1, 4000))
    def test_a_frame_over_440_bytes_is_refused_before_anything_is_written(self, size):
        # galleon.MAX_DATA: "nothing longer has been tried on this firmware, and a hang costs the owner their typing"
        wire, clock = KeyboardWire(), Clock()
        with on_keyboard(wire, clock), self.assertRaises(ValueError):
            keyboard(clock).write_raw(bytes(size))
        self.assertEqual(wire.written, [])

    @forall(strand(galleon.LED_COUNT), levels(), runs=100)
    def test_each_slots_colour_lands_in_its_own_three_bytes_bar_included(self, lights, k):
        # docs/HARDWARE.md: "146 protocol slots", the top bar "seven blocks at slots 139 to 145"
        self.assertEqual(galleon.BAR_SLOTS, tuple(range(139, 146)))
        wire, clock = KeyboardWire(), Clock()
        kb = engine.Keyboard.__new__(engine.Keyboard)
        kb.kb = keyboard(clock)
        with on_keyboard(wire, clock):
            kb.send(engine.pack_colors(lights, k))          # as engine.run sends frame.kb
        colours, _ = keyboard_frame(wire.written)
        for slot in range(galleon.LED_COUNT):
            self.assertEqual(colours[3 * slot:3 * slot + 3], plain_pack([lights[slot]], k), slot)
        self.assertEqual(colours[3 * galleon.LED_COUNT:], bytes(2))

    @forall(lists(bytes_(1, 128), max_size=6), sampled((galleon.CMD_GET_FIRMWARE, galleon.CMD_KEEPALIVE, galleon.CMD_WRITE_COLOR,
                                                        galleon.CMD_SOFTWARE_MODE, galleon.CMD_BRIGHTNESS)), bytes_(0, 120))
    def test_a_reply_is_the_first_that_echoes_the_command_and_late_ones_are_passed_over(self, late, command, rest):
        # galleon.transfer: "Replies echo the command byte after the header; skip anything
        # else (a late answer to an earlier command) until ours arrives or we time out."
        late = [reply for reply in late if len(reply) <= galleon.REPLY_CMD or reply[galleon.REPLY_CMD] != command[0]]
        ours = bytes(3) + command[:1] + rest
        wire, clock = KeyboardWire(lambda report: late + [ours]), Clock()
        with on_keyboard(wire, clock):
            self.assertEqual(keyboard(clock).transfer(command), ours[:galleon.PKT])
            with self.assertRaises(TimeoutError):       # an OSError: Peripheral._open counts the keyboard absent and tries again
                wire.answer = lambda report: late
                keyboard(clock).transfer(command)
        self.assertTrue(all(len(report) == galleon.WRITE_LEN for report in wire.written))

    @forall(ints(0, 255), ints(0, 255), ints(0, 65535), bytes_(0, 119))
    def test_the_firmware_reads_back_from_its_reply(self, major, minor, patch, tail):
        reply = bytes((0, 0, 0, galleon.CMD_GET_FIRMWARE[0], 0, major, minor)) + struct.pack('<H', patch) + tail
        wire, clock = KeyboardWire(lambda report: [reply]), Clock()
        with on_keyboard(wire, clock):
            self.assertEqual(keyboard(clock).get_firmware(), f'{major}.{minor}.{patch}')
            wire.answer = lambda report: [reply[:4 + len(tail) % 5]]      # too short to say: nothing is made up
            self.assertIsNone(keyboard(clock).get_firmware())

    @forall(lists(floats(0, 5), min_size=1, max_size=80), runs=100)
    def test_while_frames_go_the_keyboard_hears_a_ping_at_least_every_20_seconds(self, gaps):
        """galleon.KEEPALIVE_S: "a ping every 20 s is known to hold software mode; 15
        leaves room"; REASSERT_S sends software mode again every 30 s. With frames at
        most 5 s apart, a ping follows the one before within 20 s and never sooner than
        15 s, and software mode within 35 s and never sooner than 30 s."""
        wire, clock = KeyboardWire(), Clock()
        kb = keyboard(clock)
        pings, modes = [clock.now], [clock.now]
        with on_keyboard(wire, clock):
            for gap in gaps:
                clock.now += gap
                kb.write_raw(bytes(3 * galleon.LED_COUNT))
                for report in wire.written:
                    if report[4:5] == galleon.CMD_KEEPALIVE:
                        pings.append(clock.now)
                    elif report[4:8] == galleon.CMD_SOFTWARE_MODE:
                        modes.append(clock.now)
                wire.written.clear()
                self.assertLessEqual(clock.now - pings[-1], 15.0)
                self.assertLessEqual(clock.now - modes[-1], 30.0)
        # the bounds are numbers, not galleon's constants: a test that read them would pass
        # whatever they were moved to (KEEPALIVE_S at 5 or REASSERT_S at 10 would pass)
        for times, least, most in ((pings, 15.0, 20.0), (modes, 30.0, 35.0)):
            for before, after in zip(times, times[1:]):
                self.assertGreater(after - before, least)
                self.assertLessEqual(after - before, most)


# -- the headset stand ----------------------------------------------------------------------

class StandWire:
    def __init__(self):
        self.written = []

    def write(self, fd, data):
        self.written.append(bytes(data))
        return len(data)


def stand_on(clock):
    stand = st100.Stand.__new__(st100.Stand)
    stand.path, stand.fd, stand.last_sw = '/dev/made-up', 7, clock.now
    return stand


class StandTests(unittest.TestCase):
    @forall(lists(float_colours(), min_size=9, max_size=9), levels())
    def test_nine_colours_go_in_one_64_byte_report_after_07_22_14_00(self, lights, k):
        # st100.py: "07 22 14 00 + 9 x RGB colors"; docs/HARDWARE.md: "nine RGB colours per 64-byte report"
        wire, clock = StandWire(), Clock()
        stand = stand_on(clock)
        with mock.patch.object(st100, 'os', wire), mock.patch.object(st100, 'time', clock):
            stand.send(engine.pack_colors(lights, k))       # as engine.run packs frame.stand
        self.assertEqual(wire.written, [bytes((0, 7, 0x22, 0x14, 0)) + plain_pack(lights, k) + bytes(65 - 5 - 27)])

    @forall(lists(floats(0, 2), min_size=1, max_size=60), runs=100)
    def test_software_mode_goes_again_every_five_seconds_and_no_sooner(self, gaps):
        # docs/HARDWARE.md: "The app re-sends software mode every 5 s, in case something
        # else puts the stand back in hardware mode." The 5 s is written out here, not read
        # from st100.REASSERT_S, so a change to it fails this test.
        wire, clock = StandWire(), Clock()
        stand, modes = stand_on(clock), [clock.now]
        with mock.patch.object(st100, 'os', wire), mock.patch.object(st100, 'time', clock):
            for gap in gaps:
                clock.now += gap
                stand.send(bytes(27))
                sent, wire.written[:] = list(wire.written), []
                self.assertEqual(sent[-1][:4], bytes((0, 7, 0x22, 0x14)))       # every send ends with the colours
                if len(sent) == 2:
                    self.assertEqual(sent[0], st100.packet(*st100.CMD_SOFTWARE_MODE))
                    modes.append(clock.now)
                self.assertLessEqual(clock.now - modes[-1], 5.0)
        self.assertTrue(all(after - before > 5.0 for before, after in zip(modes, modes[1:])))


if __name__ == '__main__':
    unittest.main()

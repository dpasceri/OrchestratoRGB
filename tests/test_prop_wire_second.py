"""Property checks for the bytes the keeper's code sends to the LINK hubs and reads
back (linkhub.py): a packet and a reply, the floors and the pump in every speed write,
and a Time Warp setting. Each rule is tried on many made-up inputs (tests/props.py), so
it runs on any PC and opens no device. Beside each rule is where it is written down.
The engine's own lights are in the other test_prop_wire files."""
import math
import string
import struct
import unittest

from orchestratorgb.devices import boardlight, cardlights, coolerscreen, linkhub
from tests.props import Gen, booleans, bytes_, colours, dicts, floats, forall, ints, one_of, sampled, text, tuples

COMMANDS = (linkhub.SOFTWARE, linkhub.HANDBACK, linkhub.FIRMWARE, linkhub.OPEN, linkhub.CLOSE, linkhub.READ, linkhub.WRITE,
            linkhub.OPEN_COLOURS, linkhub.WRITE_COLOURS, linkhub.MORE_COLOURS, linkhub.APPLY)


def plugged(channels=range(1, 26)):
    """What a hub may have on its channels: any kind linkhub knows and a few it does not,
    any model, an id of up to 40 letters."""
    kinds = sorted(linkhub.KINDS) + [0, 8, 99]
    ident = text(string.ascii_uppercase + string.digits, min_size=1, max_size=40)
    return dicts(sampled(tuple(channels)), tuples(sampled(kinds), ints(0, 6), ident), max_size=14)


def listing(found, channels=25):
    """A hub's list as linkhub.devices reads it: the type, a 0, the count of channels,
    then for each channel from 1 up eight bytes (the kind third, the model fourth, the
    id's length eighth) and the id, or eight zeros where nothing is."""
    data = bytes((linkhub.LIST_TYPE, 0, channels))
    for channel in range(1, channels + 1):
        if channel in found:
            kind, model, ident = found[channel]
            data += bytes((0, 0, kind, model, 0, 0, 5, len(ident))) + ident.encode()
        else:
            data += bytes(8)
    return data


def expected_devices(found, channels=25):
    devices = [linkhub.Device(channel, kind, model, ident, *linkhub.describe(kind, model))
               for channel, (kind, model, ident) in sorted(found.items()) if channel <= channels]
    if any(device.role == 'cap' for device in devices):        # linkhub.CAP_LIGHTS: the cap's lights are the cooler's
        devices = [device._replace(lights=device.lights + linkhub.CAP_LIGHTS) if device.role == 'cooler' else device
                   for device in devices]
    return devices


def hubs(heavy=False):
    """The devices of a made-up hub, read from its list as a hub gives it. Heavy: most
    channels of both ports filled with lit devices, so a port can go over its budget."""
    if not heavy:
        return plugged().map(lambda found: linkhub.devices(listing(found)))
    lit = [kind for kind in linkhub.KINDS if linkhub.describe(kind, 0)[1]]
    return Gen(lambda rnd: linkhub.devices(listing({channel: (rnd.choice((1,) * 6 + (2,) + tuple(lit)), 0, 'X' * 10)
                                                    for channel in range(1, 25) if rnd.random() < 0.85})))


def frames_for(found, rnd):
    """A colour frame for a hub: anything, bright all over, or white."""
    size = 3 * linkhub.lights(found)
    how = rnd.randrange(3)
    if how == 0:
        return rnd.randbytes(size)
    if how == 1:
        return bytes(rnd.randint(150, 255) for _ in range(size))
    return bytes((255,)) * size


def loaded():
    """A heavy hub and a frame for it."""
    heavy = hubs(heavy=True)

    def draw(rnd):
        found = heavy(rnd)
        return found, frames_for(found, rnd)
    return Gen(draw)


class PacketTests(unittest.TestCase):
    @forall(sampled(COMMANDS), bytes_(0, 520), sampled((linkhub.HUB, linkhub.SUPPLY)))
    def test_a_packet_is_513_bytes_of_who_a_one_the_command_and_what_belongs_to_it(self, command, rest, to):
        # linkhub.py: "Going out: who it is for (0 the hub, 25 the power supply behind it), a 1, the
        # command, then what belongs to the command ... Windows wants its report number, 0, in front"
        if 3 + len(command) + len(rest) > linkhub.OUT:
            with self.assertRaises(ValueError):
                linkhub.packet(command, rest, to)
            return
        self.assertEqual(linkhub.packet(command, rest, to), (bytes((0, to, 1)) + command + rest).ljust(linkhub.OUT, b'\0'))

    @forall(ints(0, 255), ints(0, 255), ints(0, 255), ints(0, 255), bytes_(0, 508), booleans())
    def test_a_reply_reads_back_with_or_without_windows_report_number(self, who, error, command, status, data, numbered):
        # linkhub.py: "Coming back: who answers, an error byte, the command again, a status byte, then the answer"
        raw = bytes((who, error, command, status)) + data.ljust(508, b'\0')
        reply = linkhub.read_reply(b'\0' + raw if numbered else raw)
        self.assertEqual(tuple(reply), (who, error, command, status, data.ljust(508, b'\0')))
        self.assertEqual(reply.ok, not error and not status)

    @forall(bytes_(0, 3))
    def test_a_reply_under_four_bytes_is_refused(self, raw):
        with self.assertRaises(ValueError):
            linkhub.read_reply(raw)

    @forall(sampled(((linkhub.WRITE_COLOURS, linkhub.MORE_COLOURS), (linkhub.WRITE, linkhub.WRITE))), ints(0, 65535),
            one_of(bytes_(0, 1600), ints(0, 5).map(lambda n: bytes(n * 508 + 502 - 1 + n % 3))), sampled((linkhub.HUB, linkhub.SUPPLY)))
    def test_a_write_comes_back_together_from_its_packets(self, commands, kind, data, to):
        # linkhub.write_packets: "a 16-bit length (the data and its type), two zeros, the type, the
        # data. What does not fit the first packet goes in further ones."
        first, more = commands
        packets = linkhub.write_packets(first, more, kind, data, to)
        body = struct.pack('<HHH', len(data) + 2, 0, kind) + data
        self.assertEqual(len(packets), math.ceil(len(body) / linkhub.FIRST))
        for n, sent in enumerate(packets):
            self.assertEqual((len(sent), sent[:3], sent[3:5]), (linkhub.OUT, bytes((0, to, 1)), more if n else first))
        joined = b''.join(sent[5:] for sent in packets)
        self.assertEqual(joined[:len(body)], body)
        self.assertFalse(any(joined[len(body):]))


def paintings():
    """A hub and what is asked of it: one colour for all, or for some of its lit devices a
    colour or each light's own."""
    found_of = hubs()

    def draw(rnd):
        found = found_of(rnd)
        if rnd.random() < 0.2:
            return found, tuple(rnd.randbytes(3))
        paint = {}
        for channel, _, count in linkhub.layout(found):
            if rnd.random() < 0.6:
                paint[channel] = tuple(rnd.randbytes(3)) if rnd.random() < 0.5 else rnd.randbytes(3 * count)
        return found, paint
    return Gen(draw)


def speed_asks():
    """A hub, the speeds asked for its fans (now and then for a channel that has nothing
    whose speed can be set, or for a pump), and the pump's speed, given or not."""
    found_of, percent = hubs(), one_of(floats(-50, 300), ints(-50, 300), sampled((19.5, 20.5, 49.5, 99.5, 100.5)))

    def draw(rnd):
        found = found_of(rnd)
        fans = [device.channel for device in found if device.speed and not device.pump]
        wanted = {channel: percent(rnd) for channel in fans if rnd.random() < 0.6}
        if rnd.random() < 0.15:
            wanted[rnd.randint(1, 25)] = percent(rnd)
        pumps = any(device.pump for device in found)
        return found, wanted, (None if rnd.random() < (0.1 if pumps else 0.5) else percent(rnd))
    return Gen(draw)


class SpeedTests(unittest.TestCase):
    @forall(speed_asks())
    def test_every_speed_write_keeps_the_floors_and_carries_every_pump(self, ask):
        """linkhub.speeds: "The floors are applied here and nowhere can they be switched
        off. Every pump on the hub is in every write, at `pump` percent ... with a pump
        plugged in and no `pump` given this refuses. A pump is not named in `wanted`." A fan
        is never under FAN_FLOOR (20) nor a pump under PUMP_FLOOR (50), and none over 100."""
        found, wanted, pump = ask
        by_channel = {device.channel: device for device in found}
        pumps = sorted(device.channel for device in found if device.pump)
        if pumps and pump is None:
            with self.assertRaises(linkhub.PumpNotGiven):
                linkhub.speeds(found, wanted, pump)
            return
        if any(channel not in by_channel or not by_channel[channel].speed or by_channel[channel].pump for channel in wanted):
            with self.assertRaises(ValueError):
                linkhub.speeds(found, wanted, pump)
            return
        setting = linkhub.speeds(found, wanted, pump)
        self.assertEqual(list(setting), sorted(set(wanted) | set(pumps)))
        for channel, percent in setting.items():
            floor, asked = (linkhub.PUMP_FLOOR, pump) if channel in pumps else (linkhub.FAN_FLOOR, wanted[channel])
            self.assertEqual(percent, min(100, max(floor, round(asked))))
        data = linkhub.speed_data(setting)                  # "a count, then four bytes a channel: the channel, a mode (0 is percent), the percent, a zero"
        self.assertEqual(data[0], len(setting))
        self.assertEqual({data[at]: data[at + 2] for at in range(1, len(data), 4)}, setting)
        self.assertTrue(all(data[at + 1] == 0 == data[at + 3] for at in range(1, len(data), 4)))


def warp_settings():
    return dicts(ints(1, 255), tuples(sampled((linkhub.WARP_OFF, linkhub.WARP_FROZEN, linkhub.WARP_CLOCKWISE, linkhub.WARP_COUNTER)),
                                      sampled((linkhub.WARP_SLOW, linkhub.WARP_MEDIUM, linkhub.WARP_FAST)), booleans()), max_size=24)


class WarpTests(unittest.TestCase):
    @forall(warp_settings(), sampled((0, 1, 2)))
    def test_a_time_warp_setting_reads_back_from_what_the_hub_holds(self, setting, how):
        # linkhub.warp_data: "a count, then four bytes a fan: the channel, the mode, the speed, and 1 for
        # double blades"; the hub's place "reads back the last write, fan for fan" (Hub.warp)
        data = linkhub.warp_data(setting)
        self.assertEqual(data, bytes((len(setting),)) + b''.join(bytes((channel, mode, speed, int(double)))
                                                               for channel, (mode, speed, double) in sorted(setting.items())))
        raw = bytes((0, 0, linkhub.READ[0], 0)) + struct.pack('<H', linkhub.WARP_TYPE) + data
        reply = (linkhub.read_reply(raw), raw.ljust(512, b'\0'), b'\0' + raw.ljust(512, b'\0'))[how]
        self.assertEqual(linkhub.warps(reply), setting)

    @forall(ints(-5, 300), ints(-2, 6), ints(-2, 5), booleans())
    def test_a_setting_no_fan_has_is_refused(self, channel, mode, speed, double):
        if 0 < channel < 256 and 0 <= mode <= 3 and 0 <= speed <= 2:
            return
        with self.assertRaises(ValueError):
            linkhub.warp_data({channel: (mode, speed, double)})

    @forall(bytes_(4, 600))
    def test_any_whole_reply_is_a_setting_or_none_and_never_an_error(self, raw):
        held = linkhub.warps(raw)
        self.assertTrue(held is None or all(type(double) is bool for _, _, double in held.values()))

    @forall(bytes_(0, 3), runs=10)
    def test_a_reply_too_short_to_be_one_is_none_as_the_docstring_says(self, raw):
        # linkhub.warps: "(as it came, or read already); None when the reply is not that"
        self.assertIsNone(linkhub.warps(raw))


# -- the cooler's screen ---------------------------------------------------------------------

def jpegs():
    """A JPEG as far as the screen cares (its first two and last two bytes), of any
    length, often one either side of a report's worth and of the most the screen takes."""
    room = coolerscreen.ROOM
    sizes = one_of(ints(4, 30000), ints(1, 256).map(lambda n: n * room + (-1, 0, 1)[n % 3]),
                   sampled((coolerscreen.PIECES * room - 1, coolerscreen.PIECES * room, coolerscreen.PIECES * room + 1,
                            (coolerscreen.PIECES - 1) * room)))
    return Gen(lambda rnd: b'\xff\xd8' + rnd.randbytes(sizes(rnd) - 4) + b'\xff\xd9')


# -- the graphics card -------------------------------------------------------------------------

def read_words(words):
    """Each zone's colour read back from the words, by their documented shapes: B0 01 and
    the first two zones' colours, B1 01 and the third's, 40 then a colour and its zone's
    number for any further zone."""
    zones = {}
    for word in words:
        assert len(word) == 8, word.hex()
        if word[:2] == bytes((cardlights.FIRST_TWO, cardlights.STILL)):
            zones[0], zones[1] = tuple(word[2:5]), tuple(word[5:8])
        elif word[:2] == bytes((cardlights.THIRD, cardlights.STILL)):
            assert word[5:] == bytes(3)
            zones[2] = tuple(word[2:5])
        elif word[0] == cardlights.COLOUR:
            assert word[5:] == bytes(3)
            zones[word[4] - 1] = tuple(word[1:4])
    return [zones[zone] for zone in sorted(zones)]


class Line:
    """A made-up I2C line: it keeps what was written, and answers a probe at some
    addresses with whatever it is given there."""

    def __init__(self, answers):
        self.answers, self.written = answers, []

    def write(self, address, data):
        if address not in self.answers:
            raise OSError('nobody there')
        self.written.append((address, bytes(data)))

    def read(self, address, count):
        return self.answers[address][:count]


# -- the board's own light -------------------------------------------------------------------

def pages():
    """A page of the board's settings as it may be read: 185 bytes beginning 0x52."""
    return bytes_(boardlight.LENGTH, boardlight.LENGTH).map(lambda page: bytes((boardlight.PAGE,)) + page[1:])


class Door:
    def __init__(self, held):
        self.held, self.took, self.closed = held, [], 0

    def get(self):
        return self.held

    def set(self, sent):
        self.took.append(bytes(sent))

    def close(self):
        self.closed += 1


if __name__ == '__main__':
    unittest.main()

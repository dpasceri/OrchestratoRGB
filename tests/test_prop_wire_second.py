"""Property checks for the bytes the keeper's code sends and reads: the LINK
hubs' packets and replies (linkhub.py), the cooler's screen (coolerscreen.py), the
graphics card's lit parts (cardlights.py) and the board's own light (boardlight.py).
Each rule is tried on many made-up inputs (tests/props.py) through made-up doors,
so it runs on any PC and opens no device. Beside each rule is where it is
written down. The engine's own lights are in the other test_prop_wire files."""
import math
import string
import struct
import unittest

from ledlab import boardlight, cardlights, coolerscreen, linkhub
from tests.props import Gen, booleans, bytes_, colours, dicts, floats, forall, ints, lists, one_of, sampled, text, tuples
from tests.test_prop_wire_sensors import fan_table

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


class ListTests(unittest.TestCase):
    @forall(plugged(), ints(0, 25))
    def test_what_is_plugged_in_reads_back_from_its_list(self, found, channels):
        # linkhub.devices: "for each channel from 1 up eight bytes and an id. The third of the eight is the
        # kind, the fourth the model, the eighth the id's length; no id means nothing is there"
        self.assertEqual(linkhub.devices(listing(found, channels)), expected_devices(found, channels))

    @forall(plugged(), floats(0, 1))
    def test_a_list_cut_short_gives_what_came_before_the_cut(self, found, where):
        whole = listing(found)
        cut = linkhub.devices(whole[:int(where * len(whole))])
        full = linkhub.devices(whole)
        self.assertEqual([device[:3] for device in cut], [device[:3] for device in full[:len(cut)]])
        for got, real in zip(cut, full):
            self.assertTrue(real.id.startswith(got.id))
        self.assertTrue(all(got.id == real.id for got, real in zip(cut[:-1], full)))

    @forall(bytes_(0, 600))
    def test_any_bytes_read_as_a_list_give_devices_and_never_an_error(self, data):
        found = linkhub.devices(data)
        self.assertEqual([device.channel for device in found], sorted({device.channel for device in found}))
        self.assertTrue(all(device.channel >= 1 and device.lights >= 0 for device in found))


class TableTests(unittest.TestCase):
    @forall(sampled((0x25, 0x10)), lists(tuples(sampled((0, 0, 0, 1, 7, 255)), ints(-32768, 32767)), min_size=1, max_size=128),
            booleans())
    def test_a_table_reads_back_as_the_numbers_it_was_made_of(self, kind, readings, numbered):
        # linkhub.table: "a status, 0 when something answers there, and a signed 16-bit number, rpm as it
        # stands and temperatures in tenths of a degree. A fan standing still is 0, not None."
        raw = fan_table(kind, readings)
        what, values = linkhub.table(b'\0' + raw if numbered else raw)
        self.assertEqual(what, 'rpm' if kind == 0x25 else 'temperature_c')
        self.assertEqual(values, {channel: None if status else value if kind == 0x25 else value / 10
                                  for channel, (status, value) in enumerate(readings)})

    @forall(bytes_(0, 600))
    def test_any_bytes_are_a_table_or_none_and_never_an_error(self, raw):
        read = linkhub.table(raw)
        self.assertTrue(read is None or read[0] in ('rpm', 'temperature_c'))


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


class ColourTests(unittest.TestCase):
    @forall(paintings())
    def test_each_devices_colours_sit_in_its_place_in_channel_order_and_the_rest_stay_dark(self, painting):
        # linkhub.frame: "`paint` is one colour for every light, or {channel: a colour for that device, or
        # its lights one by one}. A device that is not named stays dark." layout: "in the order of the channels"
        found, paint = painting
        places = linkhub.layout(found)
        lit = sorted((device.channel, device.lights) for device in found if device.lights)
        self.assertEqual([(channel, count) for channel, _, count in places], lit)
        self.assertEqual([at for _, at, _ in places], [sum(count for _, count in lit[:n]) for n in range(len(lit))])
        if not isinstance(paint, dict):
            paint = {channel: paint for channel, _, _ in places}
        plain = bytearray(3 * linkhub.lights(found))
        for channel, at, count in places:
            if channel in paint:
                colour = bytes(paint[channel])
                plain[3 * at:3 * (at + count)] = colour * count if len(colour) == 3 else colour
        self.assertEqual(linkhub.frame(found, paint), bytes(plain))

    @forall(hubs(), ints(1, 25), bytes_(0, 9))
    def test_a_channel_without_lights_or_the_wrong_number_of_bytes_is_refused(self, found, channel, colour):
        counts = {device.channel: device.lights for device in found if device.lights}
        if channel in counts and len(colour) in (3, 3 * counts[channel]):
            return
        with self.assertRaises(ValueError):
            linkhub.frame(found, {channel: colour})

    @forall(loaded(), runs=150)
    def test_a_port_over_its_budget_is_dimmed_alike_as_far_as_needed_and_no_further(self, hub):
        """linkhub.budgeted: "A frame is dimmed only if it would go over, only on the port
        that would, and only as far as needed to come back to the budget, every light on
        that port alike. A picture that never reaches the budget is never touched." A light
        at full white counts 1 (PORT_BUDGET is 238 of them)."""
        found, colours_in = hub
        out, dimmed = linkhub.budgeted(found, colours_in)
        self.assertEqual(len(out), len(colours_in))
        spans = {}
        for channel, at, count in linkhub.layout(found):
            spans.setdefault(linkhub.port(channel), []).extend(range(3 * at, 3 * (at + count)))
        self.assertLessEqual(set(dimmed), set(spans))
        for where, places in spans.items():
            load = sum(colours_in[at] for at in places) / 765
            if load <= linkhub.PORT_BUDGET:
                self.assertNotIn(where, dimmed)
                self.assertTrue(all(out[at] == colours_in[at] for at in places))
                continue
            share = linkhub.PORT_BUDGET / load
            self.assertEqual(dimmed[where], share)
            self.assertTrue(all(out[at] == int(colours_in[at] * share) for at in places))
            self.assertLessEqual(sum(out[at] for at in places) / 765, linkhub.PORT_BUDGET)
            self.assertGreater(sum(out[at] for at in places), linkhub.PORT_BUDGET * 765 - len(places))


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


class ScreenTests(unittest.TestCase):
    @forall(jpegs(), runs=150)
    def test_a_picture_goes_in_1024_byte_reports_that_put_it_back_together(self, jpeg):
        """coolerscreen.py: "report 2, a head of eight bytes (which piece this is, how many
        of its bytes count, and a mark on the last piece, at which the screen draws), then
        the piece"; "the last piece is known by being short"; a piece's number is one byte,
        so a picture that needs more than 256 pieces is refused."""
        whole = jpeg + (b'\0' if len(jpeg) % coolerscreen.ROOM == 0 else b'')
        if len(whole) > coolerscreen.PIECES * coolerscreen.ROOM:
            with self.assertRaises(ValueError):
                coolerscreen.packets(jpeg)
            return
        reports = coolerscreen.packets(jpeg)
        count = math.ceil(len(whole) / coolerscreen.ROOM)
        self.assertEqual(len(reports), count)
        heads = [struct.unpack_from('<BBBBBBH', report) for report in reports]
        self.assertEqual(heads, [(2, 5, 1, int(n == count - 1), n, 0, min(coolerscreen.ROOM, len(whole) - coolerscreen.ROOM * n))
                                 for n in range(count)])
        self.assertLess(heads[-1][-1], coolerscreen.ROOM)
        self.assertTrue(all(len(report) == coolerscreen.REPORT for report in reports))
        self.assertEqual(b''.join(report[8:8 + head[-1]] for report, head in zip(reports, heads)), whole)
        self.assertTrue(all(not any(report[8 + head[-1]:]) for report, head in zip(reports, heads)))

    @forall(bytes_(0, 40).filter(lambda data: data[:2] != b'\xff\xd8' or data[-2:] != b'\xff\xd9'))
    def test_what_is_not_a_whole_jpeg_is_refused(self, data):
        with self.assertRaises(ValueError):
            coolerscreen.packets(data)

    @forall(one_of(floats(-1000, 1000), ints(-1000, 1000)), sampled((coolerscreen.BRIGHTNESS, coolerscreen.TURN,
                                                                      coolerscreen.RETURN_A, coolerscreen.RETURN_B, 0x19, 0, 0xFF)),
            one_of(ints(-5, 300), sampled((1.0, '1', None))))
    def test_a_setting_is_one_32_byte_report_and_the_brightness_stays_within_0_to_100(self, percent, what, value):
        # coolerscreen.py: "A feature report of 32 bytes (report 3) sets one thing: the brightness, or which way up"
        self.assertEqual(coolerscreen.brightness(percent), bytes((3, coolerscreen.BRIGHTNESS, max(0, min(100, int(percent))), 1)) + bytes(28))
        known = what in (coolerscreen.BRIGHTNESS, coolerscreen.TURN, coolerscreen.RETURN_A, coolerscreen.RETURN_B)
        if known and type(value) is int and 0 <= value <= 255:
            self.assertEqual(coolerscreen.feature(what, value), bytes((3, what, value, 1)) + bytes(28))
        else:
            with self.assertRaises(ValueError):
                coolerscreen.feature(what, value)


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


class CardTests(unittest.TestCase):
    @forall(lists(colours(), min_size=3, max_size=8))
    def test_every_zone_reads_back_from_the_words_that_set_it(self, zones):
        """cardlights.words: "two words a zone, the first naming the zone and the still way
        of lighting at full brightness, the second its colour. The first two zones'
        colours travel in one word together, the third's in one of its own, any further
        zone's in a plain one with the zone's number." colour_words: the colour words
        alone, each once."""
        words = cardlights.words(zones)
        self.assertEqual(words[0::2], [bytes((cardlights.MODE, cardlights.STILL, 0, cardlights.FULL, 0, zone + 1, 0, 0))
                                       for zone in range(len(zones))])
        self.assertEqual(read_words(words), [tuple(zone) for zone in zones])
        alone = cardlights.colour_words(zones)
        self.assertEqual(alone, list(dict.fromkeys(words[1::2])))
        self.assertEqual(read_words(alone), [tuple(zone) for zone in zones])

    @forall(one_of(lists(colours(), min_size=3, max_size=8), lists(colours(), max_size=12),
                   lists(colours(), min_size=3, max_size=8).map(lambda zones: zones[:-1] + [(1, 2)]),
                   lists(colours(), min_size=3, max_size=8).map(lambda zones: [(1.0, 2, 3)] + zones[1:]),
                   lists(colours(), min_size=3, max_size=8).map(lambda zones: zones[:1] + [(256, 0, 0)] + zones[2:]),
                   lists(colours(), min_size=3, max_size=8).map(lambda zones: [(0, -1, 0)] + zones[1:]),
                   lists(colours(), min_size=3, max_size=8).map(lambda zones: [(True, 0, 0)] + zones[1:])))
    def test_colours_the_card_cannot_take_are_refused_before_a_word_goes(self, zones):
        good = 3 <= len(zones) <= 8 and all(len(zone) == 3 and all(type(c) is int and 0 <= c <= 255 for c in zone) for zone in zones)
        if good:
            self.assertEqual(len(cardlights.words(zones)), 2 * len(zones))
            return
        for make in (cardlights.words, cardlights.colour_words):
            with self.assertRaises(ValueError):
                make(zones)
        line = Line({0x73: b'\xab\x10\x01\x00'})
        lights = cardlights.Lights(line, zones=len(zones))
        with self.assertRaises(ValueError):
            lights.set(zones)
        self.assertEqual(line.written, [(0x73, cardlights.PROBE)])

    @forall(dicts(sampled((0x73, 0x75, 0x40, 0x74)), one_of(bytes_(0, 6), sampled((b'\xab\x10\x01\x00', b'\xab\xab\xab\xab',
                                                                                   b'\xab\x00\x00\x00'))), max_size=4),
            lists(colours(), min_size=5, max_size=5))
    def test_the_controller_is_looked_for_only_where_it_is_known_to_be_and_answered_by_its_own_reply(self, answers, zones):
        # cardlights.py: "It is looked for at the addresses it is known to be at on this model, and at no
        # other"; answers(): "its first byte the probe's, and not a line that only says back what it was told"
        line = Line(answers)
        heard = {address: answer[:4] for address, answer in answers.items()}          # four bytes are read back
        right = [address for address in cardlights.ADDRESSES if address in heard and len(heard[address]) == 4
                 and heard[address][0] == 0xAB and heard[address][1:] != b'\xab\xab\xab']
        if not right:
            with self.assertRaises(OSError):
                cardlights.Lights(line)
            self.assertTrue(all(address in cardlights.ADDRESSES for address, _ in line.written))
            return
        lights = cardlights.Lights(line)
        self.assertEqual(lights.address, right[0])
        lights.colour(zones)
        lights.colour(zones[::-1])
        self.assertTrue(all(address in cardlights.ADDRESSES and word == cardlights.PROBE for address, word in line.written
                            if word == cardlights.PROBE))
        sent = [word for address, word in line.written if word != cardlights.PROBE]
        self.assertTrue(all(address == right[0] for address, word in line.written if word != cardlights.PROBE))
        self.assertEqual(sent, cardlights.words(zones) + cardlights.colour_words(zones[::-1]))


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


class BoardLightTests(unittest.TestCase):
    @forall(pages(), colours())
    def test_our_colour_goes_on_the_boards_own_lights_and_every_other_byte_goes_back_as_read(self, read, colour):
        """boardlight.py: "the board's own lights put on the still way of lighting, at full
        brightness, in our colour. Every other byte of the page goes back as it was read";
        "The page's last byte is the word that saves into the board's memory, and it is
        always sent as 0."""
        sent = boardlight.settings(read, colour)
        start, end = boardlight.ONBOARD, boardlight.ONBOARD + boardlight.ONBOARD_THINGS * boardlight.THING
        self.assertEqual((len(sent), sent[:start], sent[end:boardlight.SAVE], sent[boardlight.SAVE]),
                         (boardlight.LENGTH, read[:start], read[end:boardlight.SAVE], 0))
        for thing in range(boardlight.ONBOARD_THINGS):
            at = start + thing * boardlight.THING
            self.assertEqual(sent[at:at + boardlight.THING], bytes((boardlight.STILL, *colour, boardlight.FULL, *colour,
                                                                     boardlight.OURS | (boardlight.LEADS if thing == 0 else 0), 0)))
        self.assertEqual(boardlight.handed_back(read), read[:boardlight.SAVE] + b'\0')

    @forall(one_of(bytes_(0, 400), pages().map(lambda page: bytes((page[1] ^ 0x52 or 1,)) + page[1:])))
    def test_a_page_of_another_shape_is_refused_and_nothing_is_sent(self, read):
        # boardlight.py: "A page of any other length than 185, or one that does not begin with the page's
        # own number, is refused before anything is sent"
        if len(read) == boardlight.LENGTH and read[0] == boardlight.PAGE:
            return
        door = Door(read)
        with self.assertRaises(ValueError):
            boardlight.Light(door)
        for make in (lambda: boardlight.settings(read, (1, 2, 3)), lambda: boardlight.handed_back(read)):
            with self.assertRaises(ValueError):
                make()
        self.assertEqual(door.took, [])

    @forall(pages(), lists(sampled(((255, 0, 0), (0, 255, 0), (0, 0, 0), (9, 9, 9))), max_size=8))
    def test_the_board_gets_a_page_only_when_the_colour_changes_and_its_own_page_back_at_the_end(self, read, wanted):
        # boardlight.Light: "A colour that is already there is not sent again"; close(): "Put the board's
        # lights back as they were found"
        door = Door(read)
        light, last, expected = boardlight.Light(door), None, []
        for colour in wanted:
            self.assertEqual(light.colour(colour), colour != last)
            if colour != last:
                expected.append(boardlight.settings(read, colour))
                last = colour
        light.close()
        self.assertEqual(door.took, expected + ([boardlight.handed_back(read)] if expected else []))
        self.assertTrue(all(page[boardlight.SAVE] == 0 for page in door.took))
        self.assertEqual(door.closed, 1)


if __name__ == '__main__':
    unittest.main()

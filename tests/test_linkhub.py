"""The hub file against a made-up hub: no hub, no Windows, the same on every PC.

Where a reply below is marked HEARD it is a real one, byte for byte, as two real
hubs on Windows gave it to iCUE (docs/windows/hub.md); only
its trailing zeros are left off. Where it is marked BUILT nobody has heard that
reply yet: it is put together from the layout read in the hub service's source.
"""
import collections
import struct
import time
import unittest
from unittest import mock

from orchestratorgb.devices import linkhub

# HEARD. What a hub answers to the first and to the second packet of a colour frame and to an
# open. From byte 4 on it is whatever the last read left there.
FIRST_TAKEN = bytes.fromhex('00000600000000000200f00c0100c6130000c02e')
SECOND_TAKEN = bytes.fromhex('00000700000000000200f00c0100c6130000c02e')
OPENED = bytes.fromhex('00000d00000000000200f00c0100c6130000c02e')
# HEARD. The power supply behind hub A: its volts and its amps.
SUPPLY_VOLTS = bytes.fromhex('19000800230003000200f00c0100b6130000e02e')
SUPPLY_AMPS = bytes.fromhex('19000800240003000500af000400060203008403')


def whole(reply):
    return reply.ljust(linkhub.REPORT, b'\0')


class PacketTests(unittest.TestCase):
    def test_a_packet_is_513_bytes_with_who_and_a_one_before_the_command(self):
        sent = linkhub.packet(linkhub.OPEN, bytes((linkhub.SPEEDS,)))
        self.assertEqual(len(sent), 513)
        self.assertEqual(sent[:6], bytes((0, 0, 1, 0x0d, 0x01, 0x17)))
        self.assertEqual(sent[6:], bytes(507))


# A hub's list, laid out as real hubs gave theirs to this file once iCUE was quit: 25 channels;
# for a thing plugged in, eight bytes `00 00 kind model 00 00 05 length` and an id of letters
# and digits (26 of them for a fan or the cooler, 24 for the screen cap, 34 for the power
# supply); for an empty channel eight zeros. The kinds are as the hubs said them; the ids are
# made up, at their real lengths (the real ones are serial numbers).
QX, LX, RX, TITAN_360, HX1200I, SCREEN_CAP = (1, 0), (2, 0), (15, 0), (17, 2), (11, 1), (6, 0)
ID_LENGTHS = {6: 24, 11: 34}
WARP_FANS = (QX, LX)        # the fans real hubs applied Time Warp for; for an RX they refused
# The hub of the twelve fans' stage (orchestratorgb/map/linkmap.py, the part `twelve-fans`): twelve fans, seven
# QX and five LX, and the power supply it is built into on channel 25 (an HX1500i). 328 lights,
# a frame of two packets.
HX1500I = (11, 2)
TWELVE = {1: QX, 2: QX, 3: LX, 4: QX, 5: LX, 6: QX, 13: QX, 14: LX, 15: QX, 16: LX, 17: LX, 18: QX, 25: HX1500I}


def listing(plugged, channels=25):
    """The data of a list: the type, the count, eight bytes and an id for each channel."""
    data = bytes((linkhub.LIST_TYPE, 0, channels))
    for channel in range(1, channels + 1):
        if channel in plugged:
            kind, model = plugged[channel]
            ident = f'0100MADEUP{channel:02d}'.ljust(ID_LENGTHS.get(kind, 26), '0').encode()
            data += bytes((0, 0, kind, model, 0, 0, 5, len(ident))) + ident
        else:
            data += bytes(8)
    return data


def answering(values):
    return {channel: value for channel, value in values.items() if value is not None}


RED, BLUE = (255, 0, 0), (0, 0, 255)


WHITE = (255, 255, 255)
EIGHT_AND_TWO = {**{channel: QX for channel in range(1, 9)}, 13: QX, 14: QX}      # 272 lights on one port, 68 on the other


def load(colours):
    """What a run of lights draws, counted in lights at full white."""
    return sum(colours) / 765


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.hub_a = linkhub.devices(listing(PLAIN_A))
        self.hub_b = linkhub.devices(listing(PLAIN_B))
        self.heavy = linkhub.devices(listing(EIGHT_AND_TWO))

    def test_the_budget_is_what_238_lights_draw_at_full_white(self):
        self.assertEqual(linkhub.PORT_BUDGET, 238)

    def test_a_channel_is_on_one_of_two_ports(self):
        self.assertEqual([linkhub.port(channel) for channel in (1, 12, 13, 24)], [1, 1, 2, 2])

    def test_the_two_plain_hubs_at_full_white_are_inside_it_and_untouched(self):
        for found in (self.hub_a, self.hub_b):          # 86 and 20 lights; 78 and 42
            colours = linkhub.frame(found, WHITE)
            self.assertEqual(linkhub.budgeted(found, colours), (colours, {}))

    def test_eight_and_eight_is_inside_it_too(self):
        cooler_side = {**{channel: QX for channel in range(1, 5)}, 5: RX, 6: RX, 7: RX, 8: H150I, 9: SCREEN_CAP}
        fan_side = {13: QX, **{channel: LX for channel in range(14, 21)}}
        found = linkhub.devices(listing({**cooler_side, **fan_side}))
        self.assertEqual([sum(count for channel, _, count in linkhub.layout(found) if linkhub.port(channel) == where)
                          for where in (1, 2)], [204, 160])
        colours = linkhub.frame(found, WHITE)
        self.assertEqual(linkhub.budgeted(found, colours), (colours, {}))

    def test_a_port_over_it_is_dimmed_and_the_other_port_is_not(self):
        colours = linkhub.frame(self.heavy, WHITE)
        out, dimmed = linkhub.budgeted(self.heavy, colours)
        self.assertEqual(list(dimmed), [1])
        self.assertAlmostEqual(dimmed[1], 238 / 272)
        self.assertEqual(set(out[:3 * 272]), {223})            # every light on that port alike: 255 * 238 / 272
        self.assertEqual(out[3 * 272:], bytes(WHITE) * 68)      # the other port as it was asked for

    def test_it_is_dimmed_only_as_far_as_needed(self):
        out, _ = linkhub.budgeted(self.heavy, linkhub.frame(self.heavy, WHITE))
        self.assertLessEqual(load(out[:3 * 272]), 238)
        self.assertGreater(load(out[:3 * 272]), 237)

    def test_a_picture_that_never_reaches_the_budget_is_never_touched(self):
        grey = linkhub.frame(self.heavy, (200, 200, 200))        # 272 lights at 200 of 255 draw as 213 do
        self.assertEqual(linkhub.budgeted(self.heavy, grey), (grey, {}))
        one_bright = linkhub.frame(self.heavy, {3: WHITE})
        self.assertEqual(linkhub.budgeted(self.heavy, one_bright), (one_bright, {}))

    def test_it_counts_what_the_frame_draws_and_not_how_many_devices(self):
        red = linkhub.frame(self.heavy, (255, 0, 0))             # eight fans on a port, a third of white each
        self.assertEqual(linkhub.budgeted(self.heavy, red), (red, {}))

    def test_colours_keep_their_mix_when_dimmed(self):
        orange = linkhub.frame(self.heavy, (255, 255, 250))
        out, dimmed = linkhub.budgeted(self.heavy, orange)
        self.assertIn(1, dimmed)
        self.assertEqual(out[:3], bytes(int(value * dimmed[1]) for value in (255, 255, 250)))

    def test_a_frame_that_is_not_this_hubs_size_is_refused(self):
        with self.assertRaises(ValueError):
            linkhub.budgeted(self.hub_a, bytes(360))            # the other hub's frame

    def test_a_hub_sends_every_frame_within_the_budget_and_says_where_it_dimmed(self):
        door = MadeUpHub(EIGHT_AND_TWO, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        with hub_at(door, pump=70) as hub:
            hub.start()
            self.assertTrue(hub.paint(WHITE))
            self.assertEqual(list(hub.dimmed), [1])
            self.assertTrue(hub.paint((100, 100, 100)))
            self.assertEqual(hub.dimmed, {})
        white, grey = door.frames
        self.assertEqual(set(white[:3 * 272]), {223})
        self.assertEqual(white[3 * 272:], bytes(WHITE) * 68)
        self.assertEqual(grey, bytes((100, 100, 100)) * 340)

    def test_nothing_about_a_hub_switches_the_budget_off(self):
        import inspect
        self.assertNotIn('budget', inspect.signature(linkhub.Hub.__init__).parameters)
        self.assertNotIn('budget', inspect.signature(linkhub.Hub.show).parameters)
        self.assertEqual(list(inspect.signature(linkhub.budgeted).parameters), ['found', 'colours'])


class SpeedTests(unittest.TestCase):
    def setUp(self):
        self.hub_a = linkhub.devices(listing(PLAIN_A))      # three fans, the cooler's pump on 13, the supply on 25
        self.hub_b = linkhub.devices(listing(PLAIN_B))      # six fans

    def test_the_floors_as_the_run_gives_them(self):
        self.assertEqual((linkhub.FAN_FLOOR, linkhub.PUMP_FLOOR, linkhub.PUMP_USUAL), (20, 50, 70))

    def test_a_fan_is_never_set_under_twenty_nor_over_a_hundred(self):
        setting = linkhub.speeds(self.hub_b, {1: 0, 2: 19, 3: 20, 4: 55.4, 13: 100, 14: 250})
        self.assertEqual(setting, {1: 20, 2: 20, 3: 20, 4: 55, 13: 100, 14: 100})
        self.assertEqual(linkhub.speeds(self.hub_b, {1: -5}), {1: 20})

    def test_a_pump_is_never_set_under_fifty(self):
        for given, set_to in ((0, 50), (10, 50), (49, 50), (50, 50), (70, 70), (100, 100), (300, 100)):
            self.assertEqual(linkhub.speeds(self.hub_a, {}, pump=given), {13: set_to})

    def test_every_write_carries_the_pump_also_one_that_names_only_a_fan(self):
        self.assertEqual(linkhub.speeds(self.hub_a, {1: 30}, pump=70), {1: 30, 13: 70})
        self.assertEqual(linkhub.speeds(self.hub_a, {}, pump=70), {13: 70})

    def test_a_hub_with_a_pump_is_refused_without_the_pumps_speed(self):
        with self.assertRaises(linkhub.PumpNotGiven):
            linkhub.speeds(self.hub_a, {1: 30})
        with self.assertRaises(linkhub.PumpNotGiven):
            linkhub.speeds(self.hub_a, {})

    def test_a_hub_without_a_pump_needs_none_and_is_not_given_one(self):
        self.assertEqual(linkhub.speeds(self.hub_b, {1: 40}), {1: 40})
        self.assertEqual(linkhub.speeds(self.hub_b, {1: 40}, pump=70), {1: 40})

    def test_the_pump_has_one_way_in(self):
        with self.assertRaises(ValueError):
            linkhub.speeds(self.hub_a, {13: 100}, pump=70)

    def test_a_channel_with_nothing_to_set_is_refused(self):
        with self.assertRaises(ValueError):
            linkhub.speeds(self.hub_a, {7: 50}, pump=70)        # nothing plugged in
        capped = linkhub.devices(listing({**PLAIN_A, 14: SCREEN_CAP}))      # the cooler with a screen cap on it
        with self.assertRaises(ValueError):
            linkhub.speeds(capped, {14: 50}, pump=70)           # the screen cap

    def test_the_power_supplys_fan_is_left_alone_unless_named_and_then_it_is_a_fan(self):
        self.assertNotIn(25, linkhub.speeds(self.hub_a, {1: 30, 2: 30, 3: 30}, pump=70))
        self.assertEqual(linkhub.speeds(self.hub_a, {25: 0}, pump=70), {13: 70, 25: 20})

    def test_the_data_of_a_write(self):
        self.assertEqual(linkhub.speed_data({1: 30, 13: 70}), bytes((2, 1, 0, 30, 0, 13, 0, 70, 0)))
        self.assertEqual(linkhub.speed_data({13: 70, 1: 30}), linkhub.speed_data({1: 30, 13: 70}))
        self.assertEqual(linkhub.speed_data({}), bytes((0,)))


class MadeUpHub:
    """A door with a made-up hub behind it.

    Its speeds, its temperatures and what it answers to a colour packet and to an open are
    the replies a real hub was HEARD to give iCUE. Its firmware (4.1.656), the shape of its
    list, and that a list which fits one read is followed by an empty one are as real
    hubs answered this file. What a change of mode and a speed write answer
    is BUILT as plain acceptance, which is what the real hubs gave; a refused speed write
    and a read of a place that is not open are BUILT with the status the hubs use to
    refuse (3). `log` keeps every packet it was sent, as a short word."""

    def __init__(self, plugged, speeds, temperatures, firmware=(4, 1, 656)):
        self.plugged, self.speeds, self.temperatures, self.version = plugged, speeds, temperatures, firmware
        self.mode = 'hardware'
        self.place, self.reads = None, 0
        self.log, self.frames, self.speed_writes = [], [], []
        self.waiting = collections.deque()
        self.closed = False
        self.chatter = 0                # replies it gives unasked, as when another program drives it
        self.deaf = {}                  # word -> how many times it gives no answer to that
        self.refuse_speeds = 0          # how many speed writes it answers with a status
        self.slow = 0.0                 # seconds it takes over each colour packet
        self._frame = None
        self.warp = {}                  # Time Warp as it holds it: {channel: (mode, speed, double)}, the fans that are in it
        self.warp_writes = []           # every Time Warp write it took, as it was written: {channel: (mode, speed, double)}
        self.refuse_warp = 0            # how many Time Warp writes it answers with a status ...
        self.refuse_apply = 0           # ... and how many applies
        self._warp_written = None
        # HEARD: what the power supply behind a hub answers to a read of its volts and of its amps
        self.supply = {linkhub.SUPPLY_VOLTS: SUPPLY_VOLTS, linkhub.SUPPLY_AMPS: SUPPLY_AMPS}

    def send(self, sent):
        assert len(sent) == linkhub.OUT and sent[0] == 0 and sent[2] == 1, 'not a packet'
        word, answer = self.answer(sent[1], sent[3:])
        self.log.append(word)
        if self.deaf.get(word, 0):
            self.deaf[word] -= 1
        else:
            self.waiting.append(whole(answer))

    def receive(self, seconds):
        if self.waiting:
            return self.waiting.popleft()
        if self.chatter:
            self.chatter -= 1
            return whole(FIRST_TAKEN)
        return None

    def close(self):
        self.closed = True

    def answer(self, who, body):
        head = lambda status=0: bytes((who, 0, body[0], status))
        if body[:4] == linkhub.SOFTWARE:
            self.mode = 'software'
            return 'take over', head()
        if body[:4] == linkhub.HANDBACK:
            self.mode = 'hardware'
            return 'hand back', head()
        if body[:2] == linkhub.FIRMWARE:
            return 'firmware', head() + bytes(self.version[:2]) + self.version[2].to_bytes(2, 'little')
        if body[:2] == linkhub.OPEN_COLOURS:
            return 'open colours', OPENED
        if body[:2] == linkhub.OPEN:
            self.place, self.reads = body[2], 0
            return f'open {body[2]:02x}', (OPENED if who == linkhub.HUB else head())      # who was asked, answers
        if body[:3] == linkhub.CLOSE:
            self.place = None
            return f'close {body[3]:02x}', head()
        if body[:2] == linkhub.READ:
            if self.place != body[2]:
                return 'read of a place not open', head(3)
            self.reads += 1
            if who == linkhub.SUPPLY:               # asked of the power supply behind the hub: only where one is plugged in
                listed = any(kind == HX1200I[0] for kind, _ in self.plugged.values())
                return f'read {self.place:02x}', (self.supply[self.place] if listed and self.place in self.supply else head(3))
            if self.place == linkhub.SPEEDS:
                return 'read 17', self.speeds
            if self.place == linkhub.TEMPERATURES:
                return 'read 21', self.temperatures
            if self.place == linkhub.LIST:
                data = listing(self.plugged)
                return 'read 36', head() + data[(self.reads - 1) * 508:self.reads * 508]
            if self.place == linkhub.WARP:              # HEARD: the place reads back the last write, fan for fan, and no more
                written = self.warp_writes[-1] if self.warp_writes else {}
                held = b''.join(bytes((channel, mode, speed, int(double))) for channel, (mode, speed, double) in sorted(written.items()))
                return 'read 37', head() + bytes((linkhub.WARP_TYPE, 0, len(written))) + held
            return f'read {self.place:02x}', head(3)
        if body[:2] == linkhub.APPLY:
            if self.refuse_apply:
                self.refuse_apply -= 1
                return 'apply refused', head(3)
            written, self._warp_written = self._warp_written or {}, None
            if any(self.plugged.get(channel) not in WARP_FANS for channel in written):
                return 'apply refused', head(7)         # HEARD: one fan among them that cannot (an RX), and the hub applies none
            for channel, setting in written.items():    # a fan that was not named keeps what it had
                if setting[0] == linkhub.WARP_OFF:
                    self.warp.pop(channel, None)
                else:
                    self.warp[channel] = setting
            return 'apply', head()
        if body[:2] == linkhub.WRITE:
            data = body[8:8 + int.from_bytes(body[2:4], 'little') - 2]
            if self.place == linkhub.WARP and body[6] == linkhub.WARP_TYPE:
                if self.refuse_warp:
                    self.refuse_warp -= 1
                    return 'warp refused', head(3)
                self._warp_written = {data[at]: (data[at + 1], data[at + 2], bool(data[at + 3])) for at in range(1, 1 + 4 * data[0], 4)}
                self.warp_writes.append(dict(self._warp_written))
                return 'warp', head()
            if self.place != linkhub.SET_SPEEDS or body[6] != linkhub.SET_SPEEDS_TYPE:
                return 'write to a place not open', head(3)
            if self.refuse_speeds:
                self.refuse_speeds -= 1
                return 'speeds refused', head(3)
            self.speed_writes.append({data[1 + 4 * index]: data[3 + 4 * index] for index in range(data[0])})
            return 'speeds', head()
        if body[:2] == linkhub.WRITE_COLOURS:
            time.sleep(self.slow)
            total = int.from_bytes(body[2:4], 'little') - 2
            self._frame = [total, bytes(body[8:8 + min(total, 502)])]
            self._whole_frame()
            return 'colours', FIRST_TAKEN
        if body[:2] == linkhub.MORE_COLOURS:
            time.sleep(self.slow)
            total, so_far = self._frame
            self._frame[1] = so_far + bytes(body[2:2 + min(total - len(so_far), 508)])
            self._whole_frame()
            return 'more colours', SECOND_TAKEN
        return 'not understood', head(1)

    def _whole_frame(self):
        if len(self._frame[1]) >= self._frame[0]:
            self.frames.append(self._frame[1])


def table_of(kind, values, places=26):
    """BUILT. A hub's table of speeds (0x25, rpm) or of temperatures (0x10, tenths of a degree), laid out as the
    HEARD ones are: {channel: value}, and nothing answering on any other channel."""
    table = bytes((0, 0, 8, 0, kind, 0, places))
    for channel in range(places):
        table += struct.pack('<Bh', 0, values[channel]) if channel in values else bytes((1, 0, 0))
    return table


def made_up_twelve(rpm=900, tenths=305):
    """A hub built into a power supply, with twelve fans and no cooler. Every fan at `rpm`, the supply's own fan
    standing still, and a temperature at each QX fan and at the supply."""
    fans = [channel for channel, plugged in TWELVE.items() if plugged != HX1500I]
    return MadeUpHub(TWELVE, table_of(0x25, {**dict.fromkeys(fans, rpm), 25: 0}),
                     table_of(0x10, {**{channel: tenths for channel in fans if TWELVE[channel] == QX}, 25: 412}))


# Two made-up hubs for the tests that hold a hub's rules, arranged like no PC's and made of
# kinds this file knows: one with a cooler (its pump on channel 13) and a power supply (on
# 25), one with fans alone, on both its ports. Their tables are BUILT (table_of). A test of a
# rule any hub keeps uses these; what is plugged into one PC's real hubs is that PC's own.
H150I, HX1000I = (7, 2), (11, 0)
PLAIN_A = {1: QX, 2: LX, 3: QX, 13: H150I, 25: HX1000I}
PLAIN_B = {1: QX, 2: RX, 3: LX, 4: LX, 13: QX, 14: RX}
PLAIN_A_SPEEDS = table_of(0x25, {1: 1180, 2: 1210, 3: 1195, 13: 2100, 25: 0})
PLAIN_A_TEMPERATURES = table_of(0x10, {1: 312, 3: 309, 13: 285, 25: 401})
PLAIN_B_SPEEDS = table_of(0x25, {1: 1240, 2: 1020, 3: 1175, 4: 1160, 13: 1235, 14: 1015})
PLAIN_B_TEMPERATURES = table_of(0x10, {1: 318, 13: 321})
PLAIN_A_FANS, PLAIN_B_FANS = [1, 2, 3], [1, 2, 3, 4, 13, 14]       # the fans on each: all but the cooler and the supply


def made_up_plain_a():
    return MadeUpHub(PLAIN_A, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES)


def made_up_plain_b():
    return MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)


def hub_at(door, **more):
    """A Hub that does not wait: no listening first, no settling."""
    return linkhub.Hub(door, listen=0, sleep=lambda seconds: None, **more)


QUESTIONS = {'firmware', 'close 36', 'open 36', 'read 36', 'close 17', 'open 17', 'read 17', 'close 21', 'open 21', 'read 21'}


class HubTests(unittest.TestCase):
    def test_asking_takes_nothing_over_and_hands_nothing_back(self):
        door = made_up_plain_a()
        with hub_at(door) as hub:
            answers = hub.ask()
        self.assertEqual(answers['firmware'], '4.1.656')
        self.assertEqual([device.channel for device in answers['devices']], [1, 2, 3, 13, 25])
        self.assertEqual(answers['rpm'][13], 2100)
        self.assertEqual(answers['temperature_c'][13], 28.5)
        self.assertLessEqual(set(door.log), QUESTIONS)
        self.assertEqual(door.mode, 'hardware')
        self.assertTrue(door.closed)

    def test_starting_takes_the_hub_and_the_pump_is_the_first_thing_written(self):
        door = made_up_plain_a()
        with hub_at(door, pump=70) as hub:
            found = hub.start()
            self.assertEqual(door.mode, 'software')
            self.assertTrue(hub.driving)
            self.assertEqual(len(found), 5)
        log = door.log
        self.assertLessEqual(set(log[:log.index('take over')]), QUESTIONS)      # only questions before it
        self.assertLess(log.index('take over'), log.index('speeds'))
        self.assertLess(log.index('speeds'), log.index('open colours'))
        self.assertEqual(door.speed_writes, [{13: 70}])

    def test_leaving_always_hands_the_hub_back_and_closes_the_door(self):
        door = made_up_plain_a()
        with hub_at(door, pump=70) as hub:
            hub.start()
        self.assertEqual(door.log[-1], 'hand back')
        self.assertEqual(door.mode, 'hardware')
        self.assertTrue(door.closed)
        self.assertFalse(hub.took or hub.driving)

    def test_an_error_inside_still_hands_back(self):
        door = made_up_plain_a()
        with self.assertRaises(ZeroDivisionError):
            with hub_at(door, pump=70) as hub:
                hub.start()
                1 / 0
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))

    def test_ctrl_c_inside_still_hands_back(self):
        door = made_up_plain_b()
        with self.assertRaises(KeyboardInterrupt):
            with hub_at(door) as hub:
                hub.start()
                raise KeyboardInterrupt
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))

    def test_a_hub_gone_silent_while_being_started_is_still_handed_back(self):
        door = made_up_plain_b()
        door.deaf = {'open colours': 9}
        with self.assertRaises(linkhub.Silent):
            with hub_at(door) as hub:
                hub.ANSWER = 0.01
                hub.start()
        self.assertIn('take over', door.log)
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))

    def test_a_hand_back_that_gets_no_answer_is_sent_again(self):
        door = made_up_plain_b()
        door.deaf = {'hand back': 1}
        with hub_at(door) as hub:
            hub.ANSWER = 0.01
            hub.start()
        self.assertEqual(door.log[-2:], ['hand back', 'hand back'])
        self.assertEqual(door.mode, 'hardware')

    def test_a_hub_with_a_pump_is_not_taken_without_the_pumps_speed(self):
        door = made_up_plain_a()
        with self.assertRaises(linkhub.PumpNotGiven):
            with hub_at(door) as hub:
                hub.start()
        self.assertNotIn('take over', door.log)
        self.assertNotIn('hand back', door.log)          # nothing was taken, so nothing is handed back
        self.assertLessEqual(set(door.log), QUESTIONS)
        self.assertTrue(door.closed)

    def test_a_hub_that_does_not_say_what_is_plugged_in_is_not_taken_without_it_either(self):
        door = MadeUpHub({}, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES)
        with self.assertRaises(linkhub.PumpNotGiven):
            with hub_at(door) as hub:
                hub.start()
        self.assertNotIn('take over', door.log)
        door = MadeUpHub({}, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES)
        with hub_at(door, pump=70) as hub:
            hub.start()
        self.assertIn('take over', door.log)
        self.assertEqual(door.speed_writes, [])

    def test_a_hub_without_a_pump_needs_no_pumps_speed_and_gets_no_speed_write(self):
        door = made_up_plain_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertTrue(hub.driving)
        self.assertEqual(door.speed_writes, [])
        self.assertIn('open colours', door.log)

    def test_a_hub_that_answers_someone_else_is_left_alone(self):
        door = made_up_plain_a()
        door.chatter = 1000
        with self.assertRaises(linkhub.Busy):
            with linkhub.Hub(door, pump=70, listen=0.05):
                self.fail('a busy hub was entered')
        self.assertEqual(door.log, [])                    # nothing was sent
        self.assertTrue(door.closed)

    def test_a_quiet_hub_is_entered_after_the_listening(self):
        door = made_up_plain_b()
        with linkhub.Hub(door, listen=0.05) as hub:
            self.assertEqual(hub.firmware(), '4.1.656')

    def test_one_colour_goes_out_as_the_two_packets_of_hub_as_frame(self):
        door = MadeUpHub({**PLAIN_A, 4: QX, 5: QX, 6: QX, 7: QX}, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES)     # 242 lights: two packets
        with hub_at(door, pump=70) as hub:
            hub.start()
            self.assertTrue(hub.paint(RED))
            self.assertEqual(door.log[-2:], ['colours', 'more colours'])
        self.assertEqual(door.frames, [bytes(RED) * 242])

    def test_colours_and_speeds_are_refused_on_a_hub_that_was_not_taken(self):
        door = made_up_plain_b()
        with hub_at(door) as hub:
            hub.plugged()
            with self.assertRaises(RuntimeError):
                hub.paint(RED)
            with self.assertRaises(RuntimeError):
                hub.set_speeds({1: 50})
        self.assertEqual(door.frames, [])
        self.assertEqual(door.speed_writes, [])
        self.assertNotIn('hand back', door.log)

    def test_speeds_go_out_with_the_floors_on_them(self):
        door = made_up_plain_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertEqual(hub.set_speeds({1: 5, 2: 60}), {1: 20, 2: 60})
            self.assertEqual(door.log[-4:], ['close 18', 'open 18', 'speeds', 'close 18'])
        self.assertEqual(door.speed_writes, [{1: 20, 2: 60}])

    def test_every_speed_write_on_hub_a_carries_the_pump(self):
        door = made_up_plain_a()
        with hub_at(door, pump=10) as hub:               # asked for 10: the floor makes it 50
            hub.start()
            hub.set_speeds({1: 30})
        self.assertEqual(door.speed_writes, [{13: 50}, {1: 30, 13: 50}])

    def test_a_speed_write_the_hub_refuses_is_sent_again(self):
        door = made_up_plain_b()
        door.refuse_speeds = 2
        with hub_at(door) as hub:
            hub.start()
            hub.set_speeds({1: 40})
        self.assertEqual(door.log.count('speeds refused'), 2)
        self.assertEqual(door.speed_writes, [{1: 40}])

    def test_a_pump_whose_speed_the_hub_will_not_take_ends_the_start_and_hands_back(self):
        door = made_up_plain_a()
        door.refuse_speeds = 999
        with self.assertRaises(OSError):
            with hub_at(door, pump=70) as hub:
                hub.start()
        self.assertNotIn('open colours', door.log)
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))

    def test_the_list_of_a_full_hub_takes_two_reads_and_is_joined(self):
        door = MadeUpHub({channel: QX for channel in range(1, 25)}, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
        with hub_at(door) as hub:
            found = hub.plugged()
        self.assertEqual([device.channel for device in found], list(range(1, 25)))
        self.assertEqual(door.log.count('read 36'), 2)

    def test_a_program_that_ends_without_leaving_still_hands_back(self):
        door = made_up_plain_b()
        hub = hub_at(door)
        hub.start()
        hub._last_resort()                                # what runs when the program exits
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))
        hub.stop()
        self.assertEqual(door.log.count('hand back'), 1)  # and not a second time

    def test_handing_back_a_hub_this_session_never_took(self):
        door = made_up_plain_b()
        door.mode = 'software'                            # left so by a session that died
        with hub_at(door) as hub:
            self.assertTrue(hub.hand_back())
        self.assertEqual((door.log, door.mode), (['hand back'], 'hardware'))


FROZEN = (linkhub.WARP_FROZEN, linkhub.WARP_MEDIUM, False)


class WarpTests(unittest.TestCase):
    """Time Warp, the switch in each fan (docs/TIMEWARP.md). The made-up hub answers it as
    two real hubs were HEARD to (docs/windows/hub.md, "Time Warp: what the
    hubs take and what they answer"): the write and the apply are taken for a QX and an LX; with an RX
    among the fans named the write is taken and the apply refused with status 7, and no
    fan is changed; the place reads back the last write and nothing else."""

    def test_the_place_reads_back_the_last_write_and_not_what_every_fan_is_in(self):
        door = made_up_plain_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertEqual(hub.warp(), {})                                    # never written
            hub.set_warp({1: FROZEN, 3: FROZEN})
            hub.set_warp({3: None})
            self.assertEqual(hub.warp(), {3: linkhub.WARP_OUT})                 # the fan taken out, listed as out
            self.assertEqual(door.warp, {1: FROZEN})                            # while channel 1 is still in it
            self.assertEqual(hub.warped, {1: FROZEN})                           # which is why the hub file keeps count itself

    def test_only_a_fan_is_ever_named_and_only_on_a_hub_that_was_taken(self):
        door = MadeUpHub({**PLAIN_A, 14: SCREEN_CAP}, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES)      # the cooler with a screen cap on it
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            with self.assertRaises(RuntimeError):
                hub.set_warp({1: FROZEN})                                       # not before the hub is taken
            hub.start()
            before = len(door.log)
            for channel in (13, 14, 25, 9):                                     # the cooler with its pump, its cap, the power supply, nothing
                with self.subTest(channel=channel), self.assertRaises(ValueError):
                    hub.set_warp({1: FROZEN, channel: FROZEN})
            self.assertEqual(door.log[before:], [])                             # and nothing was sent for the fan beside it either
            self.assertEqual(door.warp, {})

    def test_a_hub_that_refuses_the_write_is_not_told_to_apply_and_it_is_no_error(self):
        door = made_up_plain_b()
        door.refuse_warp = 1
        with hub_at(door) as hub:
            hub.start()
            self.assertFalse(hub.set_warp({1: FROZEN}))
            self.assertNotIn('apply', door.log)
            self.assertEqual((hub.warp_said['write'].status, hub.warp_said['apply']), (3, None))
            self.assertTrue(hub.paint((0, 110, 255)))                           # the lights go on
            self.assertEqual(hub.set_speeds({1: 40})[1], 40)                    # and the fans
            door.refuse_apply = 1
            self.assertFalse(hub.set_warp({1: FROZEN}))                         # written, and the apply refused
            self.assertEqual(hub.warp_said['apply'].status, 3)

    def test_handing_back_takes_every_fan_out_first(self):
        door = made_up_plain_b()
        with hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN, 4: FROZEN})
            hub.set_warp({4: None})
        self.assertEqual(door.log[-6:], ['close 37', 'open 37', 'warp', 'close 37', 'apply', 'hand back'])
        self.assertEqual(door.warp_writes[-1], {1: linkhub.WARP_OUT})           # the one still in it, and only that one
        self.assertEqual((door.warp, door.mode), ({}, 'hardware'))

    def test_an_error_inside_and_a_program_that_just_ends_take_every_fan_out_too(self):
        door = made_up_plain_b()
        with self.assertRaises(ZeroDivisionError), hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN})
            1 / 0
        self.assertEqual((door.warp, door.log[-1]), ({}, 'hand back'))
        door = made_up_plain_b()
        hub = hub_at(door)
        hub.start()
        hub.set_warp({3: FROZEN, 13: FROZEN})
        hub._last_resort()                                                      # what runs when the program exits
        self.assertEqual((door.warp, door.log[-2:], door.mode), ({}, ['apply', 'hand back'], 'hardware'))
        self.assertEqual(hub.warped, {})

    def test_a_fan_the_hub_may_hold_after_a_refused_apply_is_taken_out_at_the_hand_back_all_the_same(self):
        door = made_up_plain_b()
        door.refuse_apply = 1
        with hub_at(door) as hub:
            hub.start()
            self.assertFalse(hub.set_warp({1: FROZEN}))
            self.assertEqual(hub.warped, {1: FROZEN})                           # not known to be out, so kept as in
        self.assertEqual(door.warp_writes[-1], {1: linkhub.WARP_OUT})
        self.assertEqual(door.log[-2:], ['apply', 'hand back'])

    def test_a_hub_that_will_not_take_them_out_is_handed_back_all_the_same(self):
        door = made_up_plain_b()
        with hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN})
            door.refuse_warp = 5
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))
        door = made_up_plain_b()
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01), hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN})
            door.deaf = {'close 37': 99}                                        # it answers nothing about Time Warp any more
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))


QUESTION, COLOUR_PACKET = 0.005, 0.004      # seconds a made-up hub is given for each: near what the real ones took
COLOUR_WORDS = ('colours', 'more colours')


def timed(door):
    """Give a made-up hub a clock of its own: every packet it is sent moves `door.now` on,
    a colour packet by COLOUR_PACKET and anything else by QUESTION. No real time passes."""
    door.now, send = 0.0, door.send

    def sending(sent):
        send(sent)
        door.now += COLOUR_PACKET if door.log[-1] in COLOUR_WORDS else QUESTION
    door.send = sending
    return door


def questions_between_frames(log):
    """For each frame after the first in a hub's log, how many packets that were not
    colours came before it since the frame before."""
    counts, since, begun = [], 0, False
    for word in log:
        if word == 'colours':               # a frame's first packet
            if begun:
                counts.append(since)
            begun, since = True, 0
        elif word != 'more colours':
            since += 1
    return counts


SERIAL_A, SERIAL_B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'


class ReachingTests(unittest.TestCase):
    def test_a_hub_is_picked_by_its_serial_or_the_start_of_it(self):
        both = [SERIAL_B, SERIAL_A]
        self.assertEqual(linkhub.pick(both, SERIAL_A), SERIAL_A)
        self.assertEqual(linkhub.pick(both, 'b4'), SERIAL_B)
        self.assertEqual(linkhub.pick(list(reversed(both)), 'b4'), SERIAL_B)      # whatever the order

    def test_no_name_is_refused_even_with_one_hub_so_the_order_never_picks(self):
        for serials in ([SERIAL_A], [SERIAL_A, SERIAL_B], []):
            with self.assertRaises(LookupError):
                linkhub.pick(serials, '')

    def test_a_name_no_hub_has_and_a_name_two_share_are_refused(self):
        with self.assertRaises(LookupError):
            linkhub.pick([SERIAL_A, SERIAL_B], 'C9')
        with self.assertRaises(LookupError) as refused:
            linkhub.pick(['AB11' + SERIAL_A, 'AB22' + SERIAL_B], 'ab')
        self.assertIn('more than one', str(refused.exception))

    def test_a_serial_is_written_short(self):
        self.assertEqual(linkhub.short(SERIAL_A), '7A00...0041')
        self.assertNotIn(SERIAL_A, str(self.refusal()))

    def refusal(self):
        try:
            linkhub.pick([SERIAL_A, SERIAL_B], 'ZZ')
        except LookupError as error:
            return error


class FrontTests(unittest.TestCase):
    def setUp(self):
        self.doors = {SERIAL_A: made_up_plain_a(), SERIAL_B: made_up_plain_b()}

    def front(self, *argv, listen='0'):
        said = []
        code = linkhub.main(list(argv) + ['--listen', listen], find=lambda: dict.fromkeys(self.doors),
                            open_door=lambda serial, write=True: self.doors[serial], say=said.append,
                            sleep=lambda seconds: None)
        return code, '\n'.join(said)

    def test_a_hub_another_program_drives_is_left_alone(self):
        self.doors[SERIAL_B].chatter = 100000
        code, said = self.front('colour', '--hub', 'B4', listen='0.05')
        self.assertEqual(code, 2)
        self.assertEqual(self.doors[SERIAL_B].log, [])
        self.assertIn('another program', said)

    def test_ctrl_c_while_painting_hands_back(self):
        door = self.doors[SERIAL_B]
        said = []

        def interrupted(seconds):
            if door.frames:
                raise KeyboardInterrupt

        code = linkhub.main(['colour', '--hub', 'B4', '--seconds', '60', '--listen', '0'],
                            find=lambda: dict.fromkeys(self.doors), open_door=lambda serial, write=True: door,
                            say=said.append, sleep=interrupted)
        self.assertEqual(code, 130)
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))


if __name__ == '__main__':
    unittest.main()

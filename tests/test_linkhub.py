"""The hub file against a made-up hub: no hub, no Windows, the same on every PC.

Where a reply below is marked HEARD it is a real one, byte for byte, as two real
hubs on Windows gave it to iCUE (docs/windows/hub.md); only
its trailing zeros are left off. Where it is marked BUILT nobody has heard that
reply yet: it is put together from the layout read in the hub service's source.
"""
import collections
import struct
import threading
import time
import unittest
from unittest import mock

from ledlab import linkhub

# HEARD. Hub A (the cooler's): its speeds and its temperatures.
A_SPEEDS = bytes.fromhex(
    '0000080025001a01000000e00100e20100e20100e50101000001000001000001000001000001000001000001000000f8'
    '0701000001000001000001000001000001000001000001000001000001000001')
A_TEMPERATURES = bytes.fromhex(
    '0000080010003400000100fc0000fd0000000100fc00010000010000010000010000010000010000010000010000000e'
    '0101000001000001000001000001000001000001000001000001000001000001000000ab010100000100000100000100'
    '000100000100000100000100000100000100000100000100000100000100000100000100000100000100000100000100'
    '0001000001000001000001000001000001')
# HEARD. Hub B (eleven fans): the same two.
B_SPEEDS = bytes.fromhex(
    '0000080025001a010000005a0400480400ff04004904005b070001050045040100000100000100000100000100000003'
    '0500000500fc0400fd0401000001000001000001000001000001000001000001000001')
B_TEMPERATURES = bytes.fromhex(
    '0000080010003400500100ed000100000100000100000100000100000100000100000100000100000100000100000100'
    '000100000100000100000100000100000100000100000100000100000100000100000100000100000100000100000100'
    '000100000100000100000100000100000100000100000100000100000100000100000100000100000100000100000100'
    '0001000001000001000001000001000001')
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

    def test_a_packet_for_the_power_supply_names_it(self):
        sent = linkhub.packet(linkhub.READ, bytes((0x28,)), to=linkhub.SUPPLY)
        self.assertEqual(sent[:6], bytes((0, 25, 1, 0x08, 0x01, 0x28)))

    def test_the_two_modes_and_the_firmware_question_as_the_hub_service_sends_them(self):
        self.assertEqual(linkhub.packet(linkhub.SOFTWARE)[:7], bytes((0, 0, 1, 0x01, 0x03, 0x00, 0x02)))
        self.assertEqual(linkhub.packet(linkhub.HANDBACK)[:7], bytes((0, 0, 1, 0x01, 0x03, 0x00, 0x01)))
        self.assertEqual(linkhub.packet(linkhub.FIRMWARE)[:5], bytes((0, 0, 1, 0x02, 0x13)))

    def test_what_does_not_fit_one_packet_is_refused(self):
        linkhub.packet(linkhub.WRITE_COLOURS, bytes(508))
        with self.assertRaises(ValueError):
            linkhub.packet(linkhub.WRITE_COLOURS, bytes(509))

    def test_a_heard_reply_is_read(self):
        reply = linkhub.read_reply(whole(A_SPEEDS))
        self.assertEqual((reply.who, reply.error, reply.command, reply.status), (0, 0, 0x08, 0))
        self.assertTrue(reply.ok)
        self.assertEqual(reply.type, linkhub.SPEEDS_TYPE)
        self.assertEqual(len(reply.data), 508)

    def test_a_reply_with_windows_report_number_in_front_reads_the_same(self):
        plain = linkhub.read_reply(whole(SUPPLY_VOLTS))
        self.assertEqual(linkhub.read_reply(b'\0' + whole(SUPPLY_VOLTS)), plain)
        self.assertEqual((plain.who, plain.command, plain.type), (linkhub.SUPPLY, 0x08, 0x23))

    def test_a_reply_with_its_error_or_its_status_set_is_not_ok(self):
        self.assertFalse(linkhub.read_reply(bytes((0, 1, 6, 0))).ok)
        self.assertFalse(linkhub.read_reply(bytes((0, 0, 6, 3))).ok)
        self.assertTrue(linkhub.read_reply(whole(FIRST_TAKEN)).ok)
        with self.assertRaises(ValueError):
            linkhub.read_reply(b'\0\0')

    def test_a_small_colour_frame_is_one_packet(self):
        colours = bytes(range(1, 103)) * 1                # 34 lights
        (only,) = linkhub.colour_packets(colours)
        self.assertEqual(only[:5], bytes((0, 0, 1, 0x06, 0x00)))
        self.assertEqual(only[5:11], bytes((104, 0, 0, 0, 0x12, 0x00)))      # the length counts the type
        self.assertEqual(only[11:11 + 102], colours)

    def test_the_first_packet_holds_508_bytes_and_the_rest_goes_in_a_second(self):
        # Hub A: four fans of 34 lights and the cooler's 44 are 180 lights, 540 bytes.
        colours = bytes(index % 251 for index in range(540))
        first, second = linkhub.colour_packets(colours)
        self.assertEqual(first[3:5], linkhub.WRITE_COLOURS)
        self.assertEqual(second[3:5], linkhub.MORE_COLOURS)
        self.assertEqual(first[5:11], bytes((0x1e, 0x02, 0, 0, 0x12, 0x00)))    # 542
        self.assertEqual(first[11:513], colours[:502])
        self.assertEqual(second[5:5 + 38], colours[502:])
        self.assertEqual(second[5 + 38:], bytes(513 - 43))
        self.assertEqual((len(first), len(second)), (513, 513))

    def test_hub_b_takes_two_packets_too_and_a_long_frame_three(self):
        self.assertEqual(len(linkhub.colour_packets(bytes(552))), 2)       # 184 lights
        self.assertEqual(len(linkhub.colour_packets(bytes(502))), 1)       # the most one packet holds
        self.assertEqual(len(linkhub.colour_packets(bytes(503))), 2)
        self.assertEqual(len(linkhub.colour_packets(bytes(1011))), 3)

    def test_a_plain_write_carries_its_type_and_goes_to_whom_it_is_for(self):
        (only,) = linkhub.write_packets(linkhub.WRITE, linkhub.WRITE, linkhub.SET_SPEEDS_TYPE, bytes((1, 5, 0, 70, 0)))
        self.assertEqual(only[:16], bytes((0, 0, 1, 0x06, 0x01, 7, 0, 0, 0, 0x07, 0x00, 1, 5, 0, 70, 0)))


# Two real hubs' lists, as each hub gave its own to this file once iCUE was quit:
# 25 channels; for a thing plugged in, eight bytes `00 00 kind model 00 00 05 length` and an
# id of letters and digits (26 of them for a fan or the cooler, 24 for the screen cap, 34 for
# the power supply); for an empty channel eight zeros. What is on each channel is as the hubs
# said. Only the ids are made up, at their real lengths: the real ones are serial numbers.
QX, LX, RX, TITAN_360, HX1200I, SCREEN_CAP = (1, 0), (2, 0), (15, 0), (17, 2), (11, 1), (6, 0)
HUB_A = {1: QX, 2: QX, 3: QX, 4: QX, 13: TITAN_360, 14: SCREEN_CAP, 25: HX1200I}
HUB_B = {1: QX, 2: RX, 3: LX, 4: RX, 5: LX, 6: LX, 7: RX, 13: LX, 14: LX, 15: LX, 16: LX}
ID_LENGTHS = {6: 24, 11: 34}
WARP_FANS = (QX, LX)        # the fans real hubs applied Time Warp for; for an RX they refused
# A real hub as it listed itself to this file: twelve fans, seven QX and five LX, and the power
# supply it is built into on channel 25 (an HX1500i). 328 lights, a frame of two packets.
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


class DeviceTests(unittest.TestCase):
    def test_hub_a_four_fans_the_cooler_with_its_cap_and_the_power_supply(self):
        found = linkhub.devices(listing(HUB_A))
        self.assertEqual([device.channel for device in found], [1, 2, 3, 4, 13, 14, 25])
        self.assertEqual([device.lights for device in found], [34, 34, 34, 34, 44, 0, 0])
        self.assertEqual([device.channel for device in found if device.pump], [13])
        self.assertEqual([device.channel for device in found if device.supply], [25])
        self.assertEqual([device.channel for device in found if device.speed], [1, 2, 3, 4, 13, 25])
        self.assertEqual(found[4].name, 'iCUE LINK TITAN 360')
        self.assertTrue(all(device.known for device in found))
        # 180 lights are 540 bytes: with the six in front, the two packets a frame was heard to be.
        self.assertEqual(linkhub.lights(found), 180)
        self.assertEqual(len(linkhub.colour_packets(bytes(3 * linkhub.lights(found)))), 2)

    def test_hub_b_eleven_fans_and_no_pump(self):
        found = linkhub.devices(listing(HUB_B))
        self.assertEqual([device.channel for device in found], [1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16])
        self.assertEqual(sorted({device.name for device in found}),
                         ['iCUE LINK LX RGB', 'iCUE LINK QX RGB', 'iCUE LINK RX RGB'])
        self.assertFalse(any(device.pump for device in found))
        self.assertTrue(all(device.speed for device in found))
        self.assertEqual(linkhub.lights(found), 184)
        self.assertEqual(len(linkhub.colour_packets(bytes(3 * linkhub.lights(found)))), 2)

    def test_a_cooler_without_a_screen_cap_has_its_own_twenty_lights(self):
        plugged = dict(HUB_A)
        del plugged[14]
        cooler = linkhub.devices(listing(plugged))[4]
        self.assertEqual((cooler.channel, cooler.lights, cooler.pump), (13, 20, True))

    def test_an_id_is_kept_as_text(self):
        first = linkhub.devices(listing(HUB_A))[0]
        self.assertEqual(first.id, '0100MADEUP0100000000000000')
        self.assertEqual((first.kind, first.model), QX)

    def test_hub_as_list_is_as_long_as_the_real_one(self):
        self.assertEqual(len(listing(HUB_A)), 391)          # what hub A's own list came to

    def test_a_kind_never_heard_of_is_kept_with_no_lights_and_is_no_error(self):
        found = linkhub.devices(listing({1: QX, 2: (99, 3), 3: QX}))
        self.assertEqual([device.channel for device in found], [1, 2, 3])
        stranger = found[1]
        self.assertEqual((stranger.lights, stranger.pump, stranger.speed, stranger.known), (0, False, False, False))
        self.assertEqual(stranger.name, 'kind 99, model 3')
        self.assertEqual(linkhub.lights(found), 68)

    def test_a_model_never_heard_of_of_a_cooler_is_still_a_pump(self):
        (cooler,) = linkhub.devices(listing({13: (17, 9)}))
        self.assertTrue(cooler.pump)
        self.assertFalse(cooler.known)
        self.assertEqual(cooler.lights, 20)

    def test_a_list_cut_short_gives_what_came_before_the_cut(self):
        whole_list = listing(HUB_A)
        self.assertEqual(linkhub.devices(b''), [])
        self.assertEqual(linkhub.devices(whole_list[:2]), [])
        self.assertEqual([device.channel for device in linkhub.devices(whole_list[:3 + 4 * 34 + 5])], [1, 2, 3, 4])

    def test_a_list_that_took_two_reads_is_read_joined(self):
        whole_list = listing(HUB_B)
        self.assertGreater(len(whole_list), 400)
        first, second = whole_list[:300], whole_list[300:]
        self.assertEqual(linkhub.devices(first + second), linkhub.devices(whole_list))


def answering(values):
    return {channel: value for channel, value in values.items() if value is not None}


class TableTests(unittest.TestCase):
    def test_hub_a_speeds_as_heard(self):
        what, values = linkhub.table(whole(A_SPEEDS))
        self.assertEqual(what, 'rpm')
        self.assertEqual(len(values), 26)
        self.assertEqual(answering(values), {1: 480, 2: 482, 3: 482, 4: 485, 13: 2040, 25: 0})

    def test_the_power_supplys_fan_standing_still_is_zero_and_not_missing(self):
        _, values = linkhub.table(whole(A_SPEEDS))
        self.assertEqual(values[25], 0)
        self.assertIsNone(values[24])
        self.assertIsNone(values[0])

    def test_hub_a_temperatures_as_heard_in_tenths_of_a_degree(self):
        what, values = linkhub.table(whole(A_TEMPERATURES))
        self.assertEqual(what, 'temperature_c')
        self.assertEqual(len(values), 52)
        self.assertEqual(answering(values), {0: 25.6, 1: 25.2, 2: 25.3, 3: 25.6, 4: 25.2, 13: 27.0, 25: 42.7})

    def test_hub_b_speeds_and_temperatures_as_heard(self):
        _, speeds = linkhub.table(whole(B_SPEEDS))
        self.assertEqual(answering(speeds), {1: 1114, 2: 1096, 3: 1279, 4: 1097, 5: 1883, 6: 1281, 7: 1093,
                                             13: 1283, 14: 1280, 15: 1276, 16: 1277})
        _, temperatures = linkhub.table(whole(B_TEMPERATURES))
        self.assertEqual(answering(temperatures), {0: 33.6, 1: 23.7})

    def test_a_reply_read_already_and_one_with_the_report_number_give_the_same(self):
        expected = linkhub.table(whole(B_SPEEDS))
        self.assertEqual(linkhub.table(linkhub.read_reply(whole(B_SPEEDS))), expected)
        self.assertEqual(linkhub.table(b'\0' + whole(B_SPEEDS)), expected)

    def test_other_replies_are_not_tables(self):
        self.assertIsNone(linkhub.table(whole(FIRST_TAKEN)))              # the answer to a colour packet
        self.assertIsNone(linkhub.table(whole(OPENED)))
        self.assertIsNone(linkhub.table(whole(SUPPLY_VOLTS)))             # the power supply's, not the hub's
        self.assertIsNone(linkhub.table(b'\0\0\x08'))                     # too short to be anything
        refused = bytearray(whole(A_SPEEDS))
        refused[3] = 3
        self.assertIsNone(linkhub.table(bytes(refused)))                  # the hub said no

    def test_a_count_the_reply_cannot_hold_is_refused(self):
        self.assertIsNone(linkhub.table(A_SPEEDS[:40]))
        none_at_all = bytearray(whole(A_SPEEDS))
        none_at_all[6] = 0
        self.assertIsNone(linkhub.table(bytes(none_at_all)))


RED, BLUE = (255, 0, 0), (0, 0, 255)


class ColourTests(unittest.TestCase):
    def setUp(self):
        self.hub_a = linkhub.devices(listing(HUB_A))
        self.hub_b = linkhub.devices(listing(HUB_B))

    def test_the_lights_sit_in_the_order_of_the_channels_and_only_lit_devices_take_room(self):
        self.assertEqual(linkhub.layout(self.hub_a), [(1, 0, 34), (2, 34, 34), (3, 68, 34), (4, 102, 34), (13, 136, 44)])
        places = linkhub.layout(self.hub_b)
        self.assertEqual([channel for channel, _, _ in places], [1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16])
        self.assertEqual(places[-1], (16, 166, 18))

    def test_the_order_does_not_hang_on_the_order_the_devices_came_in(self):
        self.assertEqual(linkhub.layout(list(reversed(self.hub_a))), linkhub.layout(self.hub_a))

    def test_one_colour_for_everything(self):
        colours = linkhub.frame(self.hub_a, RED)
        self.assertEqual(colours, bytes(RED) * 180)
        self.assertEqual(len(linkhub.frame(self.hub_b, BLUE)), 552)

    def test_a_device_not_named_stays_dark(self):
        colours = linkhub.frame(self.hub_a, {2: RED})
        self.assertEqual(colours[:102], bytes(102))
        self.assertEqual(colours[102:204], bytes(RED) * 34)
        self.assertEqual(colours[204:], bytes(540 - 204))

    def test_a_devices_lights_one_by_one(self):
        cooler = bytes(range(132))                          # 44 lights
        colours = linkhub.frame(self.hub_a, {13: cooler, 1: BLUE})
        self.assertEqual(colours[408:], cooler)
        self.assertEqual(colours[:102], bytes(BLUE) * 34)

    def test_the_wrong_number_of_bytes_and_a_channel_without_lights_are_refused(self):
        with self.assertRaises(ValueError):
            linkhub.frame(self.hub_a, {1: bytes(99)})
        with self.assertRaises(ValueError):
            linkhub.frame(self.hub_a, {25: RED})            # the power supply has no lights
        with self.assertRaises(ValueError):
            linkhub.frame(self.hub_a, {7: RED})             # nothing is plugged in there

    def test_a_hub_with_no_lights_has_an_empty_frame(self):
        self.assertEqual(linkhub.frame(linkhub.devices(listing({25: HX1200I})), RED), b'')


WHITE = (255, 255, 255)
EIGHT_AND_TWO = {**{channel: QX for channel in range(1, 9)}, 13: QX, 14: QX}      # 272 lights on one port, 68 on the other


def load(colours):
    """What a run of lights draws, counted in lights at full white."""
    return sum(colours) / 765


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.hub_a = linkhub.devices(listing(HUB_A))
        self.hub_b = linkhub.devices(listing(HUB_B))
        self.heavy = linkhub.devices(listing(EIGHT_AND_TWO))

    def test_the_budget_is_what_238_lights_draw_at_full_white(self):
        self.assertEqual(linkhub.PORT_BUDGET, 238)

    def test_a_channel_is_on_one_of_two_ports(self):
        self.assertEqual([linkhub.port(channel) for channel in (1, 12, 13, 24)], [1, 1, 2, 2])

    def test_the_two_real_hubs_at_full_white_are_inside_it_and_untouched(self):
        for found in (self.hub_a, self.hub_b):          # 136 and 44 lights; 112 and 72
            colours = linkhub.frame(found, WHITE)
            self.assertEqual(linkhub.budgeted(found, colours), (colours, {}))

    def test_eight_and_eight_is_inside_it_too(self):
        cooler_side = {**{channel: QX for channel in range(1, 5)}, 5: RX, 6: RX, 7: RX, 8: TITAN_360, 9: SCREEN_CAP}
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
            linkhub.budgeted(self.hub_a, bytes(552))

    def test_a_hub_sends_every_frame_within_the_budget_and_says_where_it_dimmed(self):
        door = MadeUpHub(EIGHT_AND_TWO, B_SPEEDS, B_TEMPERATURES)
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


class NewestTests(unittest.TestCase):
    def test_the_newest_frame_wins_and_none_is_queued(self):
        waiting = linkhub.Newest()
        for colours in (b'one', b'two', b'three'):
            waiting.put(colours)
        self.assertEqual(waiting.take(0), b'three')
        self.assertIsNone(waiting.take(0))
        self.assertEqual(waiting.overtaken, 2)

    def test_nothing_waiting_gives_none_after_the_wait(self):
        self.assertIsNone(linkhub.Newest().take(0.01))

    def test_a_frame_put_from_elsewhere_ends_the_wait(self):
        waiting, got = linkhub.Newest(), []
        taker = threading.Thread(target=lambda: got.append(waiting.take(None)), daemon=True)
        taker.start()
        for _ in range(10000):                  # the put comes only once the taker waits for it
            with waiting._waiting:
                if waiting._waiting._waiters:
                    break
            time.sleep(0.001)
        else:
            self.fail('the taker never began to wait')
        waiting.put(b'late')
        taker.join(5)                           # with no wake-up it would wait for ever
        self.assertFalse(taker.is_alive(), 'the frame did not end the wait')
        self.assertEqual(got, [b'late'])
        self.assertEqual(waiting.overtaken, 0)


class SpeedTests(unittest.TestCase):
    def setUp(self):
        self.hub_a = linkhub.devices(listing(HUB_A))        # four fans, the cooler's pump on 13, the supply on 25
        self.hub_b = linkhub.devices(listing(HUB_B))        # eleven fans

    def test_the_floors_as_the_run_gives_them(self):
        self.assertEqual((linkhub.FAN_FLOOR, linkhub.PUMP_FLOOR, linkhub.PUMP_USUAL), (20, 50, 70))

    def test_a_fan_is_never_set_under_twenty_nor_over_a_hundred(self):
        setting = linkhub.speeds(self.hub_b, {1: 0, 2: 19, 3: 20, 4: 55.4, 5: 100, 6: 250, 7: -5})
        self.assertEqual(setting, {1: 20, 2: 20, 3: 20, 4: 55, 5: 100, 6: 100, 7: 20})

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
        with self.assertRaises(ValueError):
            linkhub.speeds(self.hub_a, {14: 50}, pump=70)       # the screen cap

    def test_the_power_supplys_fan_is_left_alone_unless_named_and_then_it_is_a_fan(self):
        self.assertNotIn(25, linkhub.speeds(self.hub_a, {1: 30, 2: 30, 3: 30, 4: 30}, pump=70))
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


def made_up_a():
    return MadeUpHub(HUB_A, A_SPEEDS, A_TEMPERATURES)


def made_up_b():
    return MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)


def hub_at(door, **more):
    """A Hub that does not wait: no listening first, no settling."""
    return linkhub.Hub(door, listen=0, sleep=lambda seconds: None, **more)


QUESTIONS = {'firmware', 'close 36', 'open 36', 'read 36', 'close 17', 'open 17', 'read 17', 'close 21', 'open 21', 'read 21'}


class HubTests(unittest.TestCase):
    def test_asking_takes_nothing_over_and_hands_nothing_back(self):
        door = made_up_a()
        with hub_at(door) as hub:
            answers = hub.ask()
        self.assertEqual(answers['firmware'], '4.1.656')
        self.assertEqual([device.channel for device in answers['devices']], [1, 2, 3, 4, 13, 14, 25])
        self.assertEqual(answers['rpm'][13], 2040)
        self.assertEqual(answers['temperature_c'][13], 27.0)
        self.assertLessEqual(set(door.log), QUESTIONS)
        self.assertEqual(door.mode, 'hardware')
        self.assertTrue(door.closed)

    def test_starting_takes_the_hub_and_the_pump_is_the_first_thing_written(self):
        door = made_up_a()
        with hub_at(door, pump=70) as hub:
            found = hub.start()
            self.assertEqual(door.mode, 'software')
            self.assertTrue(hub.driving)
            self.assertEqual(len(found), 7)
        log = door.log
        self.assertLessEqual(set(log[:log.index('take over')]), QUESTIONS)      # only questions before it
        self.assertLess(log.index('take over'), log.index('speeds'))
        self.assertLess(log.index('speeds'), log.index('open colours'))
        self.assertEqual(door.speed_writes, [{13: 70}])

    def test_leaving_always_hands_the_hub_back_and_closes_the_door(self):
        door = made_up_a()
        with hub_at(door, pump=70) as hub:
            hub.start()
        self.assertEqual(door.log[-1], 'hand back')
        self.assertEqual(door.mode, 'hardware')
        self.assertTrue(door.closed)
        self.assertFalse(hub.took or hub.driving)

    def test_an_error_inside_still_hands_back(self):
        door = made_up_a()
        with self.assertRaises(ZeroDivisionError):
            with hub_at(door, pump=70) as hub:
                hub.start()
                1 / 0
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))

    def test_ctrl_c_inside_still_hands_back(self):
        door = made_up_b()
        with self.assertRaises(KeyboardInterrupt):
            with hub_at(door) as hub:
                hub.start()
                raise KeyboardInterrupt
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))

    def test_a_hub_gone_silent_while_being_started_is_still_handed_back(self):
        door = made_up_b()
        door.deaf = {'open colours': 9}
        with self.assertRaises(linkhub.Silent):
            with hub_at(door) as hub:
                hub.ANSWER = 0.01
                hub.start()
        self.assertIn('take over', door.log)
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))

    def test_a_hand_back_that_gets_no_answer_is_sent_again(self):
        door = made_up_b()
        door.deaf = {'hand back': 1}
        with hub_at(door) as hub:
            hub.ANSWER = 0.01
            hub.start()
        self.assertEqual(door.log[-2:], ['hand back', 'hand back'])
        self.assertEqual(door.mode, 'hardware')

    def test_a_hub_with_a_pump_is_not_taken_without_the_pumps_speed(self):
        door = made_up_a()
        with self.assertRaises(linkhub.PumpNotGiven):
            with hub_at(door) as hub:
                hub.start()
        self.assertNotIn('take over', door.log)
        self.assertNotIn('hand back', door.log)          # nothing was taken, so nothing is handed back
        self.assertLessEqual(set(door.log), QUESTIONS)
        self.assertTrue(door.closed)

    def test_a_hub_that_does_not_say_what_is_plugged_in_is_not_taken_without_it_either(self):
        door = MadeUpHub({}, A_SPEEDS, A_TEMPERATURES)
        with self.assertRaises(linkhub.PumpNotGiven):
            with hub_at(door) as hub:
                hub.start()
        self.assertNotIn('take over', door.log)
        door = MadeUpHub({}, A_SPEEDS, A_TEMPERATURES)
        with hub_at(door, pump=70) as hub:
            hub.start()
        self.assertIn('take over', door.log)
        self.assertEqual(door.speed_writes, [])

    def test_a_hub_without_a_pump_needs_no_pumps_speed_and_gets_no_speed_write(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertTrue(hub.driving)
        self.assertEqual(door.speed_writes, [])
        self.assertIn('open colours', door.log)

    def test_a_hub_that_answers_someone_else_is_left_alone(self):
        door = made_up_a()
        door.chatter = 1000
        with self.assertRaises(linkhub.Busy):
            with linkhub.Hub(door, pump=70, listen=0.05):
                self.fail('a busy hub was entered')
        self.assertEqual(door.log, [])                    # nothing was sent
        self.assertTrue(door.closed)

    def test_a_quiet_hub_is_entered_after_the_listening(self):
        door = made_up_b()
        with linkhub.Hub(door, listen=0.05) as hub:
            self.assertEqual(hub.firmware(), '4.1.656')

    def test_one_colour_goes_out_as_the_two_packets_of_hub_as_frame(self):
        door = made_up_a()
        with hub_at(door, pump=70) as hub:
            hub.start()
            self.assertTrue(hub.paint(RED))
            self.assertEqual(door.log[-2:], ['colours', 'more colours'])
        self.assertEqual(door.frames, [bytes(RED) * 180])

    def test_colours_and_speeds_are_refused_on_a_hub_that_was_not_taken(self):
        door = made_up_b()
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
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertEqual(hub.set_speeds({1: 5, 2: 60}), {1: 20, 2: 60})
            self.assertEqual(door.log[-4:], ['close 18', 'open 18', 'speeds', 'close 18'])
        self.assertEqual(door.speed_writes, [{1: 20, 2: 60}])

    def test_every_speed_write_on_hub_a_carries_the_pump(self):
        door = made_up_a()
        with hub_at(door, pump=10) as hub:               # asked for 10: the floor makes it 50
            hub.start()
            hub.set_speeds({1: 30})
        self.assertEqual(door.speed_writes, [{13: 50}, {1: 30, 13: 50}])

    def test_a_speed_write_the_hub_refuses_is_sent_again(self):
        door = made_up_b()
        door.refuse_speeds = 2
        with hub_at(door) as hub:
            hub.start()
            hub.set_speeds({1: 40})
        self.assertEqual(door.log.count('speeds refused'), 2)
        self.assertEqual(door.speed_writes, [{1: 40}])

    def test_a_pump_whose_speed_the_hub_will_not_take_ends_the_start_and_hands_back(self):
        door = made_up_a()
        door.refuse_speeds = 999
        with self.assertRaises(OSError):
            with hub_at(door, pump=70) as hub:
                hub.start()
        self.assertNotIn('open colours', door.log)
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))

    def test_the_list_of_a_full_hub_takes_two_reads_and_is_joined(self):
        door = MadeUpHub({channel: QX for channel in range(1, 25)}, B_SPEEDS, B_TEMPERATURES)
        with hub_at(door) as hub:
            found = hub.plugged()
        self.assertEqual([device.channel for device in found], list(range(1, 25)))
        self.assertEqual(door.log.count('read 36'), 2)

    def test_a_program_that_ends_without_leaving_still_hands_back(self):
        door = made_up_b()
        hub = hub_at(door)
        hub.start()
        hub._last_resort()                                # what runs when the program exits
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))
        hub.stop()
        self.assertEqual(door.log.count('hand back'), 1)  # and not a second time

    def test_handing_back_a_hub_this_session_never_took(self):
        door = made_up_b()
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

    def test_a_fan_that_cannot_is_refused_at_the_apply_and_takes_the_others_named_with_it(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertFalse(hub.set_warp({2: FROZEN}))                         # an RX, as heard
            self.assertEqual((hub.warp_said['write'].status, hub.warp_said['apply'].status), (0, 7))
            self.assertFalse(hub.set_warp({1: FROZEN, 2: FROZEN, 3: FROZEN}))   # and with a QX and an LX beside it
            self.assertEqual(door.warp, {})
            self.assertTrue(hub.set_warp({1: FROZEN, 3: FROZEN}))               # the two alone are taken
            self.assertEqual(door.warp, {1: FROZEN, 3: FROZEN})

    def test_the_place_reads_back_the_last_write_and_not_what_every_fan_is_in(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertEqual(hub.warp(), {})                                    # never written
            hub.set_warp({1: FROZEN, 3: FROZEN})
            hub.set_warp({3: None})
            self.assertEqual(hub.warp(), {3: linkhub.WARP_OUT})                 # the fan taken out, listed as out
            self.assertEqual(door.warp, {1: FROZEN})                            # while channel 1 is still in it
            self.assertEqual(hub.warped, {1: FROZEN})                           # which is why the hub file keeps count itself

    def test_the_data_of_a_write_is_a_count_and_four_bytes_a_fan(self):
        self.assertEqual(linkhub.warp_data({15: FROZEN}), bytes((1, 15, 1, 1, 0)))        # as the hub service writes one frozen fan
        both = linkhub.warp_data({13: (linkhub.WARP_COUNTER, linkhub.WARP_FAST, False), 3: (linkhub.WARP_FROZEN, linkhub.WARP_SLOW, True)})
        self.assertEqual(both, bytes((2, 3, 1, 0, 1, 13, 3, 2, 0)))                         # in the order of the channels
        self.assertEqual(linkhub.warp_data({1: linkhub.WARP_OUT}), bytes((1, 1, 0, 0, 0)))
        self.assertEqual(linkhub.warp_data({}), bytes((0,)))

    def test_a_mode_a_speed_or_a_channel_no_fan_has_is_refused(self):
        for wrong in ({0: FROZEN}, {300: FROZEN}, {1: (4, 0, False)}, {1: (1, 3, False)}):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                linkhub.warp_data(wrong)

    def test_the_write_goes_out_as_the_hub_service_sends_it(self):
        (sent,) = linkhub.write_packets(linkhub.WRITE, linkhub.WRITE, linkhub.WARP_TYPE, linkhub.warp_data({15: FROZEN}))
        self.assertEqual(sent[:16], bytes((0, 0, 1, 0x06, 0x01, 7, 0, 0, 0, 0x35, 0, 1, 15, 1, 1, 0)))     # length 7: the type and five bytes
        self.assertEqual((linkhub.WARP, linkhub.APPLY), (0x37, bytes((0x15, 0x01))))
        self.assertEqual(linkhub.packet(linkhub.APPLY)[:6], bytes((0, 0, 1, 0x15, 0x01, 0)))

    def test_the_hubs_settings_are_read_from_its_reply(self):
        reply = whole(bytes((0, 0, 0x08, 0)) + bytes((0x35, 0, 2, 3, 1, 1, 0, 13, 2, 0, 1)))
        self.assertEqual(linkhub.warps(reply), {3: FROZEN, 13: (linkhub.WARP_CLOCKWISE, linkhub.WARP_SLOW, True)})
        self.assertEqual(linkhub.warps(linkhub.read_reply(reply)), linkhub.warps(reply))
        self.assertEqual(linkhub.warps(whole(bytes((0, 0, 0x08, 0, 0x35, 0, 0)))), {})                      # no fan is in it
        for other in (bytes((0, 0, 0x08, 3, 0x35, 0, 0)), bytes((0, 0, 0x08, 0, 0x25, 0, 1, 1, 1, 1, 0)), bytes((0, 0, 0x08, 0, 0x35, 0, 200))):
            self.assertIsNone(linkhub.warps(whole(other)))                                                 # refused, another table, cut short

    def test_which_fans_are_known_to_do_it(self):
        with hub_at(made_up_b()) as hub:
            found = hub.plugged()
        self.assertEqual([device.channel for device in found if device.warps], [1, 3, 5, 6, 13, 14, 15, 16])    # the QX and the LX
        with hub_at(made_up_a(), pump=linkhub.PUMP_USUAL) as hub:
            self.assertEqual([device.channel for device in hub.plugged() if device.warps], [1, 2, 3, 4])        # never the cooler

    def test_a_fan_is_put_into_time_warp_and_the_hub_is_told_to_apply_it(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            before = len(door.log)
            self.assertTrue(hub.set_warp({1: FROZEN}))
            self.assertEqual(door.log[before:], ['close 37', 'open 37', 'warp', 'close 37', 'apply'])
            self.assertEqual(door.warp, {1: FROZEN})
            self.assertEqual(hub.warped, {1: FROZEN})
            self.assertTrue(all(hub.warp_said[which].ok for which in ('open', 'write', 'apply')))
            self.assertEqual(hub.warp(), {1: FROZEN})                           # asked of the hub itself
            self.assertEqual(door.log[-4:], ['close 37', 'open 37', 'read 37', 'close 37'])

    def test_a_fan_not_named_keeps_what_it_had_and_none_takes_one_out(self):
        door = made_up_b()
        turning = (linkhub.WARP_CLOCKWISE, linkhub.WARP_SLOW, False)
        with hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN, 3: FROZEN})
            self.assertTrue(hub.set_warp({3: turning}))
            self.assertEqual(door.warp, {1: FROZEN, 3: turning})
            self.assertTrue(hub.set_warp({1: None}))
            self.assertEqual(door.warp_writes[-1], {1: linkhub.WARP_OUT})
            self.assertEqual((door.warp, hub.warped), ({3: turning}, {3: turning}))
            self.assertTrue(hub.set_warp({}))                                   # nothing named, nothing sent
            self.assertEqual(len(door.warp_writes), 3)

    def test_only_a_fan_is_ever_named_and_only_on_a_hub_that_was_taken(self):
        door = made_up_a()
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
        door = made_up_b()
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

    def test_a_hub_slow_to_apply_is_waited_for(self):
        door = made_up_b()
        send = door.send

        def slow(sent):
            if sent[3:5] == linkhub.APPLY:
                time.sleep(0.15)                                                # as a hub holding eleven fans' lights would be
            send(sent)
        door.send = slow
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.05), hub_at(door) as hub:
            hub.start()
            self.assertTrue(hub.set_warp({1: FROZEN}))

    def test_handing_back_takes_every_fan_out_first(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN, 5: FROZEN})
            hub.set_warp({5: None})
        self.assertEqual(door.log[-6:], ['close 37', 'open 37', 'warp', 'close 37', 'apply', 'hand back'])
        self.assertEqual(door.warp_writes[-1], {1: linkhub.WARP_OUT})           # the one still in it, and only that one
        self.assertEqual((door.warp, door.mode), ({}, 'hardware'))

    def test_an_error_inside_and_a_program_that_just_ends_take_every_fan_out_too(self):
        door = made_up_b()
        with self.assertRaises(ZeroDivisionError), hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN})
            1 / 0
        self.assertEqual((door.warp, door.log[-1]), ({}, 'hand back'))
        door = made_up_b()
        hub = hub_at(door)
        hub.start()
        hub.set_warp({3: FROZEN, 13: FROZEN})
        hub._last_resort()                                                      # what runs when the program exits
        self.assertEqual((door.warp, door.log[-2:], door.mode), ({}, ['apply', 'hand back'], 'hardware'))
        self.assertEqual(hub.warped, {})

    def test_a_fan_the_hub_may_hold_after_a_refused_apply_is_taken_out_at_the_hand_back_all_the_same(self):
        door = made_up_b()
        door.refuse_apply = 1
        with hub_at(door) as hub:
            hub.start()
            self.assertFalse(hub.set_warp({1: FROZEN}))
            self.assertEqual(hub.warped, {1: FROZEN})                           # not known to be out, so kept as in
        self.assertEqual(door.warp_writes[-1], {1: linkhub.WARP_OUT})
        self.assertEqual(door.log[-2:], ['apply', 'hand back'])

    def test_a_hub_that_will_not_take_them_out_is_handed_back_all_the_same(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN})
            door.refuse_warp = 5
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))
        door = made_up_b()
        with mock.patch.object(linkhub.Hub, 'ANSWER', 0.01), hub_at(door) as hub:
            hub.start()
            hub.set_warp({1: FROZEN})
            door.deaf = {'close 37': 99}                                        # it answers nothing about Time Warp any more
        self.assertEqual((door.log[-1], door.mode), ('hand back', 'hardware'))

    def test_a_reading_in_hand_asks_its_table_again_after_a_change(self):
        door = made_up_a()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            speeds = hub.table(linkhub.SPEEDS)
            reading = hub.reading((linkhub.SPEEDS,))
            hub.paint((255, 0, 0))
            hub.paint((255, 0, 0))                                              # close, open: the read is next
            self.assertTrue(hub.set_warp({1: FROZEN}))                          # and the hub's one place is used for this
            for _ in range(4):
                hub.paint((255, 0, 0))
            self.assertTrue(reading.done)
            self.assertEqual(reading.tables[linkhub.SPEEDS], speeds)

    def test_the_newest_frame_wins_on_a_slow_hub(self):
        door = made_up_b()
        door.slow = 0.02
        newest, stop = linkhub.Newest(), threading.Event()
        frames = [bytes((shade, 0, 0)) * 184 for shade in range(1, 11)]
        with hub_at(door) as hub:
            hub.start()
            worker = threading.Thread(target=hub.run, args=(newest, stop))
            worker.start()
            for colours in frames:                        # ten at once: far faster than the hub takes them
                newest.put(colours)
            end = time.monotonic() + 5
            while (not door.frames or door.frames[-1] != frames[-1]) and time.monotonic() < end:
                time.sleep(0.01)
            stop.set()
            worker.join()
        self.assertEqual(door.frames[-1], frames[-1])     # the last one asked for is what shows
        self.assertLess(len(door.frames), len(frames))    # and the ones it overtook were never sent
        self.assertEqual(len(door.frames) + newest.overtaken, len(frames))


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


class ReadingTests(unittest.TestCase):
    """Speeds and temperatures read without holding the lights (docs/windows/ours.md, "The
    once-a-second wait, before and after").
    Read all at once, the two tables are eight questions in a row, and the real hubs'
    lights waited about 50 ms for them, once a second."""

    RED = bytes((255, 0, 0))

    def frames_until(self, hub, reading, most=50):
        count = 0
        while not reading.done:
            self.assertTrue(hub.paint(self.RED))
            count += 1
            self.assertLess(count, most, 'the reading never came to its end')
        return count

    def test_a_power_supplys_volts_and_amps_are_asked_of_the_supply_one_question_behind_a_frame(self):
        """The two places of a power supply behind a hub are asked like a table, each of the four questions of the
        supply (25) and not of the hub (0), and what comes back is its reply to the read as it came, for
        whoever knows a power supply's rails."""
        door = made_up_twelve()
        asked = []
        send = door.send
        door.send = lambda sent: (asked.append((sent[1], bytes(sent[3:6]))), send(sent))[1]
        with hub_at(door) as hub:
            hub.start()
            del asked[:]
            reading = hub.reading((linkhub.SPEEDS, linkhub.SUPPLY_VOLTS, linkhub.SUPPLY_AMPS))
            frames = self.frames_until(hub, reading)
        self.assertEqual(frames, 12)                                    # three places of four questions, one behind each frame
        questions = [(who, body) for who, body in asked if body[:2] not in (linkhub.WRITE_COLOURS, linkhub.MORE_COLOURS)][:12]
        self.assertEqual([who for who, _ in questions], [linkhub.HUB] * 4 + [linkhub.SUPPLY] * 8)
        self.assertEqual([body for _, body in questions[4:8]],
                         [linkhub.CLOSE, linkhub.OPEN + b'\x28', linkhub.READ + b'\x28', linkhub.CLOSE])
        self.assertEqual(questions[10][1], linkhub.READ + b'\x29')
        self.assertEqual(reading.tables[linkhub.SPEEDS][13], 900)
        self.assertEqual(reading.tables[linkhub.SUPPLY_VOLTS], whole(SUPPLY_VOLTS))
        self.assertEqual(reading.tables[linkhub.SUPPLY_AMPS], whole(SUPPLY_AMPS))
        self.assertEqual(questions_between_frames(door.log)[-11:], [1] * 11)

    def test_a_power_supply_that_does_not_answer_is_no_hub_that_stopped_answering(self):
        """Nothing answering for the supply gives None for that place, its other questions and its other place
        are left for this reading (the lights wait for it once, not once a place), and the reading goes on with
        the hub's own. A hub that does not answer for itself still ends the session."""
        door = made_up_twelve()
        door.deaf['read 28'] = 1
        with hub_at(door) as hub:
            hub.ANSWER = 0.0
            hub.start()
            reading = hub.reading((linkhub.SUPPLY_VOLTS, linkhub.SUPPLY_AMPS, linkhub.SPEEDS))
            tables = reading.finish()
            self.assertIsNone(tables[linkhub.SUPPLY_VOLTS])
            self.assertIsNone(tables[linkhub.SUPPLY_AMPS])
            self.assertEqual(tables[linkhub.SPEEDS][1], 900)
            self.assertEqual([word for word in door.log if word.endswith(' 28')], ['close 28', 'open 28', 'read 28'])
            self.assertEqual([word for word in door.log if word.endswith(' 29')], [])
            again = hub.reading((linkhub.SUPPLY_VOLTS, linkhub.SUPPLY_AMPS)).finish()        # the next reading asks both anew
            self.assertEqual((again[linkhub.SUPPLY_VOLTS], again[linkhub.SUPPLY_AMPS]), (whole(SUPPLY_VOLTS), whole(SUPPLY_AMPS)))
            door.deaf['read 17'] = 1
            with self.assertRaises(linkhub.Silent):
                hub.reading((linkhub.SPEEDS,)).finish()

    def test_a_power_supply_is_given_less_time_to_answer_than_the_hub(self):
        """A supply that says nothing is waited for on the thread that sends the lights, so each of its questions
        is given a tenth of a second and not the hub's half."""
        door = made_up_twelve()
        door.deaf['read 28'] = 1
        waits, receive = [], door.receive
        door.receive = lambda seconds: (waits.append(seconds), receive(seconds))[1]
        with hub_at(door) as hub:
            hub.start()
            del waits[:]
            self.assertIsNone(hub.reading((linkhub.SUPPLY_VOLTS,)).finish()[linkhub.SUPPLY_VOLTS])
            asked = list(waits)
            hub.reading((linkhub.SPEEDS,)).finish()
            own = waits[len(asked):]
        self.assertLess(hub.SUPPLY_ANSWER, hub.ANSWER)
        self.assertTrue(asked and max(asked) <= hub.SUPPLY_ANSWER, asked)
        self.assertTrue(own and max(own) > hub.SUPPLY_ANSWER, own)         # the hub's own questions keep the hub's time

    def test_a_supplys_refusal_comes_back_as_it_came_for_its_reader_to_judge(self):
        door = MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)               # no power supply is plugged into this one
        with hub_at(door) as hub:
            hub.start()
            tables = hub.reading((linkhub.SUPPLY_VOLTS,)).finish()
        self.assertEqual(tables[linkhub.SUPPLY_VOLTS][:4], bytes((linkhub.SUPPLY, 0, 8, 3)))    # status 3: refused

    def test_a_table_of_another_kind_than_its_place_is_no_table_of_it(self):
        door = made_up_twelve()
        door.speeds = door.temperatures                                 # the place for speeds answers with temperatures
        with hub_at(door) as hub:
            hub.start()
            tables = hub.reading().finish()
        self.assertEqual(tables[linkhub.SPEEDS], {})
        self.assertEqual(tables[linkhub.TEMPERATURES][25], 41.2)

    def test_a_reading_gives_what_the_tables_give(self):
        for made_up in (made_up_a, made_up_b):
            with self.subTest(hub=made_up.__name__), hub_at(made_up(), pump=linkhub.PUMP_USUAL) as hub:
                hub.start()
                speeds, temperatures = hub.table(linkhub.SPEEDS), hub.table(linkhub.TEMPERATURES)
                reading = hub.reading()
                self.assertFalse(reading.done)
                self.assertEqual(self.frames_until(hub, reading), 8)       # four questions a table, one behind each frame
                self.assertEqual(reading.tables, {linkhub.SPEEDS: speeds, linkhub.TEMPERATURES: temperatures})
                self.assertTrue(any(value is not None for value in reading.tables[linkhub.SPEEDS].values()))

    def test_one_question_goes_behind_each_frame_and_never_two(self):
        door = made_up_a()                                              # 180 lights: two packets a frame
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            hub.paint(self.RED)
            reading = hub.reading()
            self.frames_until(hub, reading)
            for _ in range(5):
                hub.paint(self.RED)                                     # and when it is whole, nothing more is asked
        self.assertEqual(questions_between_frames(door.log), [0] + [1] * 8 + [0] * 4)
        asked = [word for word in door.log[door.log.index('colours'):] if word not in COLOUR_WORDS and word != 'hand back']
        self.assertEqual(asked, ['close 17', 'open 17', 'read 17', 'close 17', 'close 21', 'open 21', 'read 21', 'close 21'])
        for at, word in enumerate(door.log):                            # never between the two packets of one frame
            if word == 'colours':
                self.assertEqual(door.log[at + 1], 'more colours')

    def test_a_frame_can_be_sent_with_nothing_behind_it_so_its_time_can_be_taken(self):
        door = timed(made_up_a())
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            with self.assertRaises(RuntimeError):
                hub.light(self.RED * 180)                               # not before the hub is taken, as show()
            hub.start()
            reading = hub.reading()
            before = door.now
            self.assertTrue(hub.light(self.RED * 180))
            self.assertAlmostEqual(door.now - before, 2 * COLOUR_PACKET)    # the frame's two packets, and no question
            self.assertEqual(door.log[-2:], ['colours', 'more colours'])
            self.assertFalse(reading.done)
            reading.step()                                              # whoever sent it asks on, when the time is taken
            self.assertEqual(door.log[-1], 'close 17')
            self.assertTrue(hub.show(self.RED * 180))                   # show() is the frame and one question, as it was
            self.assertEqual(door.log[-3:], ['colours', 'more colours', 'open 17'])
        self.assertEqual(door.frames, [self.RED * 180] * 2)

    def test_a_frame_with_nothing_behind_it_is_kept_inside_the_budget_too(self):
        door = made_up_b()
        with hub_at(door) as hub:
            hub.start()
            self.assertTrue(hub.light(bytes((255, 255, 255)) * 184))
            sent, dimmed = linkhub.budgeted(hub.devices, bytes((255, 255, 255)) * 184)
            self.assertEqual(door.frames[-1], sent)
            self.assertEqual(hub.dimmed, dimmed)

    def test_with_a_reading_every_second_the_lights_never_wait_longer_than_a_frame_and_a_question(self):
        for made_up, packets in ((made_up_a, 2), (made_up_b, 2)):
            door = timed(made_up())
            with self.subTest(hub=made_up.__name__), hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
                hub.start()
                frame = packets * COLOUR_PACKET
                waits, readings, reading, last, due = [], [], None, None, door.now + 1.0
                while len(readings) < 5:
                    if door.now >= due:                                 # every second, as the keeper reads
                        due += 1.0
                        reading = hub.reading()
                    self.assertTrue(hub.paint(self.RED))
                    if last is not None:
                        waits.append(door.now - last)
                    last = door.now
                    if reading is not None and reading.done:
                        readings.append(reading.tables)
                        reading = None
                self.assertAlmostEqual(min(waits), frame)
                self.assertLessEqual(max(waits), frame + QUESTION + 1e-9)       # the wait it allows: a frame and one question
                self.assertEqual(sum(1 for wait in waits if wait > frame + 1e-9), 5 * 8)
                for tables in readings:
                    self.assertEqual(set(tables), {linkhub.SPEEDS, linkhub.TEMPERATURES})
                    self.assertTrue(all(tables.values()))

    def test_asked_all_at_once_the_lights_wait_a_frame_and_eight_questions(self):
        door = timed(made_up_b())                                       # asked all at once: why a reading is spread out
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            hub.paint(self.RED)
            before = door.now
            hub.table(linkhub.SPEEDS), hub.table(linkhub.TEMPERATURES)
            hub.paint(self.RED)
            self.assertAlmostEqual(door.now - before, 2 * COLOUR_PACKET + 8 * QUESTION)

    def test_a_speed_is_set_at_once_and_the_table_in_hand_is_asked_again(self):
        door = made_up_b()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            speeds = hub.table(linkhub.SPEEDS)
            reading = hub.reading()
            hub.paint(self.RED), hub.paint(self.RED)                    # 'close 17' and 'open 17' are asked
            at = len(door.log)
            hub.set_speeds({1: 60})                                     # fans before lights: not put off for a frame
            self.assertEqual(door.log[at:], ['close 18', 'open 18', 'speeds', 'close 18'])
            self.assertEqual(door.speed_writes[-1], {1: 60})
            at = len(door.log)
            self.assertEqual(self.frames_until(hub, reading), 8)        # the speeds from their start, then the temperatures
            asked = [word for word in door.log[at:] if word not in COLOUR_WORDS]
            self.assertEqual(asked[:4], ['close 17', 'open 17', 'read 17', 'close 17'])
            self.assertEqual(reading.tables[linkhub.SPEEDS], speeds)    # and not the nothing a closed place gives
            self.assertTrue(reading.tables[linkhub.TEMPERATURES])

    def test_the_list_read_in_the_middle_does_not_spoil_it_either(self):
        door = made_up_a()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            reading = hub.reading()
            for _ in range(6):                                          # into the temperatures: close, open
                hub.paint(self.RED)
            self.assertEqual(len(hub.plugged()), 7)
            self.frames_until(hub, reading)
            self.assertTrue(reading.tables[linkhub.SPEEDS])
            self.assertTrue(reading.tables[linkhub.TEMPERATURES])

    def test_with_no_frames_going_it_is_finished_at_once(self):
        door = made_up_b()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            at = len(door.log)
            tables = hub.reading().finish()
            self.assertEqual(len(door.log) - at, 8)
            self.assertEqual(tables, {linkhub.SPEEDS: hub.table(linkhub.SPEEDS), linkhub.TEMPERATURES: hub.table(linkhub.TEMPERATURES)})

    def test_a_new_reading_takes_the_place_of_one_in_hand(self):
        door = made_up_b()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            first = hub.reading()
            hub.paint(self.RED), hub.paint(self.RED), hub.paint(self.RED)       # the speeds are open and read
            second = hub.reading()
            self.frames_until(hub, second)
            self.assertFalse(first.done)
            self.assertTrue(second.tables[linkhub.SPEEDS])
            self.assertTrue(second.tables[linkhub.TEMPERATURES])

    def test_a_hub_that_does_not_answer_a_question_is_said_and_not_waited_out_in_silence(self):
        door = made_up_b()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            hub.ANSWER = 0.01
            reading = hub.reading()
            hub.paint(self.RED), hub.paint(self.RED)
            door.deaf['read 17'] = 1
            with self.assertRaises(linkhub.Silent):
                hub.paint(self.RED)
            self.assertFalse(reading.done)

    def test_run_asks_on_when_no_frame_comes(self):
        door = made_up_b()
        newest, stop = linkhub.Newest(), threading.Event()
        with hub_at(door, pump=linkhub.PUMP_USUAL) as hub:
            hub.start()
            reading = hub.reading()
            worker = threading.Thread(target=hub.run, args=(newest, stop))
            worker.start()
            end = time.monotonic() + 5
            while not reading.done and time.monotonic() < end:
                time.sleep(0.005)
            stop.set()
            worker.join()
        self.assertTrue(reading.done)
        self.assertEqual(door.frames, [])
        self.assertTrue(reading.tables[linkhub.TEMPERATURES])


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
        self.doors = {SERIAL_A: made_up_a(), SERIAL_B: made_up_b()}

    def front(self, *argv, listen='0'):
        said = []
        code = linkhub.main(list(argv) + ['--listen', listen], find=lambda: dict.fromkeys(self.doors),
                            open_door=lambda serial, write=True: self.doors[serial], say=said.append,
                            sleep=lambda seconds: None)
        return code, '\n'.join(said)

    def test_ask_asks_every_hub_and_takes_none(self):
        code, said = self.front('ask')
        self.assertEqual(code, 0)
        for expected in ('7A00...0041', 'B400...00D6', 'firmware 4.1.656', 'iCUE LINK TITAN 360', 'a pump',
                         'channel 13', '2040 rpm', '27.0 C', 'iCUE LINK LX RGB'):
            self.assertIn(expected, said)
        for door in self.doors.values():
            self.assertLessEqual(set(door.log), QUESTIONS)
            self.assertTrue(door.closed)

    def test_ask_names_what_answers_in_a_table_and_is_not_in_the_list(self):
        self.doors[SERIAL_A].plugged = {1: QX}
        _, said = self.front('ask', '--hub', '7a')
        self.assertIn('not in the list', said)
        self.assertIn('channel 13: 2040 rpm', said)

    def test_ask_every_so_often_goes_on_asking_and_only_one_hub_when_named(self):
        code, _ = self.front('ask', '--hub', 'B4', '--every', '0.01', '--for', '0.05')
        self.assertEqual(code, 0)
        self.assertGreater(self.doors[SERIAL_B].log.count('read 17'), 2)
        self.assertEqual(self.doors[SERIAL_A].log, [])

    def test_colour_paints_one_hub_and_hands_it_back(self):
        code, said = self.front('colour', '--hub', 'B4', '--rgb', '0,255,0', '--seconds', '0.05')
        door = self.doors[SERIAL_B]
        self.assertEqual(code, 0)
        self.assertTrue(door.frames)
        self.assertEqual(set(door.frames), {bytes((0, 255, 0)) * 184})
        self.assertEqual((door.log[-1], door.mode, door.closed), ('hand back', 'hardware', True))
        self.assertEqual(door.speed_writes, [])           # fans are left as they are unless asked
        self.assertIn('handed back', said)
        self.assertEqual(self.doors[SERIAL_A].log, [])

    def test_colour_on_the_hub_with_the_pump_gives_the_pump_seventy_first(self):
        code, said = self.front('colour', '--hub', '7A', '--seconds', '0.02')
        door = self.doors[SERIAL_A]
        self.assertEqual(code, 0)
        self.assertEqual(door.speed_writes, [{13: 70}])
        self.assertLess(door.log.index('speeds'), door.log.index('colours'))
        self.assertIn('the pump on channel 13 set to 70 %', said)

    def test_colour_with_fans_sets_every_fan_and_keeps_the_floors(self):
        self.front('colour', '--hub', '7A', '--seconds', '0.02', '--fans', '5', '--pump', '10')
        self.assertEqual(self.doors[SERIAL_A].speed_writes, [{13: 50}, {1: 20, 2: 20, 3: 20, 4: 20, 13: 50}])

    def test_colour_says_how_many_frames_the_hub_acknowledged_a_second(self):
        code, said = self.front('colour', '--hub', 'B4', '--seconds', '0.05', '--every', '0')
        door = self.doors[SERIAL_B]
        self.assertEqual(code, 0)
        self.assertIn(f'the hub acknowledged {len(door.frames)}', said)
        self.assertIn('a second', said)

    def test_handback_sends_the_hand_back_and_nothing_else(self):
        code, said = self.front('handback', '--hub', 'b4')
        self.assertEqual((code, self.doors[SERIAL_B].log), (0, ['hand back']))
        self.assertIn('handed back', said)

    def test_a_name_that_picks_no_hub_sends_nothing(self):
        code, said = self.front('colour', '--hub', 'ZZ')
        self.assertEqual(code, 2)
        self.assertIn('ZZ', said)
        self.assertEqual([door.log for door in self.doors.values()], [[], []])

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

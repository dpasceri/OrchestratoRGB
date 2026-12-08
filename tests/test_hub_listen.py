"""How the Windows hub listener reads a hub's replies: no hub, and on any system.

The replies are made up here the way real hubs were heard to give them
(docs/windows/hub.md, "What a reply looks like"): 512 bytes, who answers, an error byte, the
command answered, a status byte, then for a table its type, its count and three
bytes a channel.
"""
import importlib.util
from pathlib import Path
import struct
import unittest

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'hub_listen.py'
spec = importlib.util.spec_from_file_location('hub_listen', PATH)
listen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(listen)

SILENT = (1, 0)         # a channel with nothing on it: its status is not 0


def reply(kind, entries, who=0, error=0, command=8, status=0):
    body = bytes([who, error, command, status]) + struct.pack('<H', kind) + bytes([len(entries)])
    for state, value in entries:
        body += struct.pack('<Bh', state, value)
    return body.ljust(512, b'\0')


def channels(count, answering):
    return [(0, answering[channel]) if channel in answering else SILENT for channel in range(count)]


class TableTests(unittest.TestCase):
    def test_the_listener_reads_tables_with_the_hub_files_reader(self):
        from ledlab import linkhub
        self.assertIs(listen.table, linkhub.table)

    def test_speeds_as_the_hub_with_the_cooler_gave_them(self):
        heard = {1: 479, 2: 484, 3: 481, 4: 484, 13: 2062, 25: 0}
        kind, values = listen.table(reply(0x25, channels(26, heard)))
        self.assertEqual(kind, 'rpm')
        self.assertEqual(len(values), 26)
        self.assertEqual({channel: value for channel, value in values.items() if value is not None}, heard)

    def test_a_fan_standing_still_is_zero_and_not_missing(self):
        _, values = listen.table(reply(0x25, channels(26, {25: 0})))
        self.assertEqual(values[25], 0)
        self.assertIsNone(values[24])

    def test_temperatures_come_in_tenths_of_a_degree(self):
        kind, values = listen.table(reply(0x10, channels(52, {0: 256, 13: 273, 25: 419})))
        self.assertEqual(kind, 'temperature_c')
        self.assertEqual((values[0], values[13], values[25]), (25.6, 27.3, 41.9))
        self.assertIsNone(values[1])

    def test_only_the_hubs_own_clean_read_replies_are_tables(self):
        good = channels(26, {1: 500})
        self.assertIsNone(listen.table(reply(0x25, good, who=25)))        # another device's reply
        self.assertIsNone(listen.table(reply(0x25, good, command=9)))     # not the first packet of a read
        self.assertIsNone(listen.table(reply(0x25, good, error=1)))
        self.assertIsNone(listen.table(reply(0x25, good, status=3)))
        self.assertIsNone(listen.table(reply(0x24, good)))                # a table this does not read
        self.assertIsNone(listen.table(b'\0\0\x08'))                      # too short to be anything

    def test_a_count_the_reply_cannot_hold_is_refused(self):
        cut = reply(0x25, channels(26, {1: 500}))[:40]
        self.assertIsNone(listen.table(cut))
        self.assertIsNone(listen.table(reply(0x25, [])))


class CountingTests(unittest.TestCase):
    def test_each_whole_second_watched_gets_its_count_even_an_empty_one(self):
        times = [0.01, 0.5, 0.99, 1.0, 3.2, 3.9]
        self.assertEqual(listen.a_second(times, 4), [3, 1, 0, 2])

    def test_a_reply_after_the_last_whole_second_is_not_counted(self):
        self.assertEqual(listen.a_second([0.2, 2.4], 2.5), [1, 0])


class NamingTests(unittest.TestCase):
    def test_a_serial_is_printed_short(self):
        self.assertEqual(listen.short('0123456789ABCDEF0123456789ABCDEF'), '0123...CDEF')
        self.assertEqual(listen.short(None), 'None')


if __name__ == '__main__':
    unittest.main()

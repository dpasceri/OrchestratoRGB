"""The tool that measures a slave's fans for the master's gauge
(tools/windows/fan_speeds_measure.py), against the two made-up hubs.

The made-up hubs give the same speeds whatever they are told, so this says nothing of
how fast a real fan turns. It proves what the tool does to a hub: the pump first, every
fan told each percent in turn, the coolant watched, the hubs handed back on every way
out, and nothing driven that another program drives.
"""
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from ledlab import linkhub
from test_linkhub import A_SPEEDS, A_TEMPERATURES, B_SPEEDS, B_TEMPERATURES, HUB_A, HUB_B, MadeUpHub

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'fan_speeds_measure.py'
spec = importlib.util.spec_from_file_location('fan_speeds_measure', PATH)
tool = importlib.util.module_from_spec(spec)
sys.modules['fan_speeds_measure'] = tool
spec.loader.exec_module(tool)

SERIAL_A, SERIAL_B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'
A_FANS, B_FANS, PUMP = [1, 2, 3, 4], [1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16], 13


def coolant_at(degrees):
    """Hub A's temperatures as heard, with the coolant (the pump's channel) at `degrees`."""
    out = bytearray(A_TEMPERATURES)
    struct.pack_into('<Bh', out, 4 + 3 + 3 * PUMP, 0, round(degrees * 10))
    return bytes(out)


class Clock:
    """Made-up time: it passes only when the tool sleeps."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class MeasureTests(unittest.TestCase):
    def setUp(self):
        self.a, self.b = MadeUpHub(HUB_A, A_SPEEDS, A_TEMPERATURES), MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)
        self.doors = {SERIAL_A: self.a, SERIAL_B: self.b}
        self.said, self.clock = [], Clock()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.out = Path(self.folder.name) / 'measured.json'

    def run_tool(self, *argv):
        return tool.main(['--out', str(self.out), *argv], find=lambda: dict.fromkeys(self.doors), open_door=lambda serial: self.doors[serial],
                         say=self.said.append, sleep=self.clock.sleep, clock=self.clock, listen=0.01)

    def test_the_pump_goes_first_then_every_fan_of_both_hubs_is_told_each_percent_in_turn(self):
        self.assertEqual(self.run_tool('--percents', '20,50,100', '--seconds', '30'), 0)
        self.assertEqual(self.a.speed_writes[0], {PUMP: 70})                    # the pump alone, before any fan
        self.assertEqual(self.a.speed_writes[1:], [{**dict.fromkeys(A_FANS, percent), PUMP: 70} for percent in (20, 50, 100)])
        self.assertEqual(self.b.speed_writes, [dict.fromkeys(B_FANS, percent) for percent in (20, 50, 100)])
        self.assertEqual((self.a.log[-1], self.b.log[-1]), ('hand back', 'hand back'))
        self.assertEqual((self.a.mode, self.b.mode), ('hardware', 'hardware'))
        self.assertEqual(self.clock.now, 90.0)                                  # half a minute at each of the three

    def test_a_fans_speed_is_the_mean_of_its_last_seconds_and_the_means_are_by_kind_and_size(self):
        self.run_tool('--percents', '20,50', '--seconds', '30', '--size', 'B400-1=140')
        kept = json.loads(self.out.read_text(encoding='utf-8'))
        self.assertEqual(kept['stopped early'], None)
        self.assertEqual([step['percent'] for step in kept['steps']], [20, 50])
        self.assertEqual(kept['fans']['B400-1'], {'kind': 'qx', 'size': 140})
        self.assertEqual(kept['fans']['7A00-1'], {'kind': 'qx', 'size': 120})
        self.assertEqual({(fan['kind'], fan['size']) for fan in kept['fans'].values()}, {('qx', 120), ('qx', 140), ('rx', 120), ('lx', 120)})
        self.assertEqual(len(kept['fans']), 15)                                 # the pump, the cap and the power supply are no fans
        step = kept['steps'][0]
        self.assertEqual(len(step['readings']['7A00-1']), 30)                   # asked once a second
        self.assertEqual(step['fans']['7A00-1']['moved'], 0)                    # a made-up fan stands at one speed
        self.assertEqual(sorted(kept['means']), ['lx 120', 'qx 120', 'qx 140', 'rx 120'])
        self.assertEqual([row[2] for row in kept['means']['qx 120']], [4, 4])   # the four on hub A; the 140 is not among them
        self.assertEqual([row[2] for row in kept['means']['lx 120']], [7, 7])
        self.assertTrue(any(line.startswith("('qx', 140): ((20, ") and line.endswith('# B400-1') for line in self.said), self.said)

    def test_a_coolant_over_forty_ends_the_run_at_once_and_the_hubs_are_handed_back(self):
        self.a.temperatures = coolant_at(40.1)
        self.assertEqual(self.run_tool('--percents', '20,50,100', '--seconds', '30'), 2)
        self.assertEqual(self.a.speed_writes, [{PUMP: 70}, {**dict.fromkeys(A_FANS, 20), PUMP: 70}])    # no further percent was told
        self.assertEqual((self.a.mode, self.b.mode), ('hardware', 'hardware'))
        self.assertIn('ENDED EARLY: the coolant is at 40.1 C, over 40', self.said)
        self.assertLess(self.clock.now, 2.0)
        self.assertEqual(json.loads(self.out.read_text(encoding='utf-8'))['means'], {})     # a percent that was cut short is no figure

    def test_a_coolant_of_forty_or_under_does_not_end_it(self):
        self.a.temperatures = coolant_at(40.0)
        self.assertEqual(self.run_tool('--percents', '20', '--seconds', '5'), 0)

    def test_a_hub_that_another_program_drives_is_not_taken_and_no_speed_is_written(self):
        self.b.chatter = 10 ** 6
        self.assertEqual(self.run_tool('--percents', '20', '--seconds', '5'), 2)
        self.assertEqual((self.a.speed_writes, self.b.speed_writes), ([], []))
        self.assertNotIn('take over', self.a.log + self.b.log)
        self.assertTrue(any(line.startswith('ENDED EARLY: Busy') for line in self.said), self.said)

    def test_no_fan_is_told_under_the_hub_files_floor_whatever_is_asked(self):
        self.run_tool('--percents', '5', '--seconds', '2')
        self.assertEqual(self.b.speed_writes, [dict.fromkeys(B_FANS, 20)])
        self.assertEqual(self.a.speed_writes[1], {**dict.fromkeys(A_FANS, 20), PUMP: 70})

    def test_a_hub_named_is_taken_alone_and_the_other_is_not_so_much_as_opened(self):
        self.assertEqual(self.run_tool('--percents', '55', '--seconds', '5', '--hub', 'b400'), 0)
        self.assertEqual(self.b.speed_writes, [dict.fromkeys(B_FANS, 55)])
        self.assertEqual((self.a.log, self.a.speed_writes), ([], []))
        self.assertEqual(self.b.log[-1], 'hand back')

    def test_the_mean_of_the_last_seconds(self):
        readings = [(float(second), 1000 + 10 * second) for second in range(1, 31)]
        self.assertEqual(tool.settled(readings, 10.0), (1255.0, 90))            # seconds 21 to 30
        self.assertEqual(tool.settled([(1.0, None), (2.0, None)], 10.0), (None, None))
        self.assertEqual(tool.settled([], 10.0), (None, None))


if __name__ == '__main__':
    unittest.main()

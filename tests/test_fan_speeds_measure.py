"""The tool that measures a slave's fans for the master's gauge
(tools/windows/fan_speeds_measure.py), against the two made-up hubs.

The made-up hubs give the same speeds whatever they are told, so this says nothing of
how fast a real fan turns. It proves what the tool does to a hub: the pump first, every
fan told each percent in turn, the hubs handed back at the end and at once when the
coolant passes forty, and no fan told under the hub file's floor whatever is asked.
"""
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

from orchestratorgb.devices import linkhub
from test_linkhub import PLAIN_A, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES, PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES, MadeUpHub

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'fan_speeds_measure.py'
spec = importlib.util.spec_from_file_location('fan_speeds_measure', PATH)
tool = importlib.util.module_from_spec(spec)
sys.modules['fan_speeds_measure'] = tool
spec.loader.exec_module(tool)

SERIAL_A, SERIAL_B = '7A00MADEUPSERIALOFHUBA0000000041', 'B400MADEUPSERIALOFHUBB00000000D6'
A_FANS, B_FANS, PUMP = [1, 2, 3], [1, 2, 3, 4, 13, 14], 13         # the made-up hubs' fans, and the cooler's pump


def coolant_at(degrees):
    """Hub A's temperatures, with the coolant (the pump's channel) at `degrees`."""
    out = bytearray(PLAIN_A_TEMPERATURES)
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
        self.a, self.b = MadeUpHub(PLAIN_A, PLAIN_A_SPEEDS, PLAIN_A_TEMPERATURES), MadeUpHub(PLAIN_B, PLAIN_B_SPEEDS, PLAIN_B_TEMPERATURES)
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

    def test_a_coolant_over_forty_ends_the_run_at_once_and_the_hubs_are_handed_back(self):
        self.a.temperatures = coolant_at(40.1)
        self.assertEqual(self.run_tool('--percents', '20,50,100', '--seconds', '30'), 2)
        self.assertEqual(self.a.speed_writes, [{PUMP: 70}, {**dict.fromkeys(A_FANS, 20), PUMP: 70}])    # no further percent was told
        self.assertEqual((self.a.mode, self.b.mode), ('hardware', 'hardware'))
        self.assertIn('ENDED EARLY: the coolant is at 40.1 C, over 40', self.said)
        self.assertLess(self.clock.now, 2.0)
        self.assertEqual(json.loads(self.out.read_text(encoding='utf-8'))['means'], {})     # a percent that was cut short is no figure

    def test_no_fan_is_told_under_the_hub_files_floor_whatever_is_asked(self):
        self.run_tool('--percents', '5', '--seconds', '2')
        self.assertEqual(self.b.speed_writes, [dict.fromkeys(B_FANS, 20)])
        self.assertEqual(self.a.speed_writes[1], {**dict.fromkeys(A_FANS, 20), PUMP: 70})


if __name__ == '__main__':
    unittest.main()

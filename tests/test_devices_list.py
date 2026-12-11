"""The list of a PC's devices for a person (tools/windows/devices.py), from what the keeper found on the two made-up hubs.

It proves that the list is made from the keeper's file and names every device with its
kind and its lights.
"""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

from orchestratorgb.engine import keeper
from test_keeper import Clock, SERIAL_A, SERIAL_B, degrees
from test_linkhub import PLAIN_A, PLAIN_A_SPEEDS, MadeUpHub, made_up_plain_b

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'devices.py'
spec = importlib.util.spec_from_file_location('devices_list', PATH)
devices = importlib.util.module_from_spec(spec)
sys.modules['devices_list'] = devices
spec.loader.exec_module(devices)


class ListTests(unittest.TestCase):
    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        doors = {SERIAL_A: MadeUpHub(PLAIN_A, PLAIN_A_SPEEDS, degrees(27.0)), SERIAL_B: made_up_plain_b()}
        clock = Clock(doors[SERIAL_A])
        keeper.Keeper(find=lambda: dict.fromkeys(doors), open_door=lambda serial, write=True: doors[serial], where=self.where,
                      clock=clock, sleep=clock.sleep, listen=0).run(seconds=2)       # the keeper writes what it found
        self.doors = doors

    def said(self, *more):
        lines = []
        code = devices.main(['--folder', str(self.where), *more], say=lines.append)
        return code, lines

    def test_every_device_is_listed_with_its_kind_and_its_lights(self):
        code, lines = self.said()
        self.assertEqual(code, 0, lines)
        self.assertIn('11 devices, 10 with lights, 226 lights', lines[0])       # the power supply has none
        self.assertIn('The case: not said yet', lines[0])
        rows = {line.split()[0]: line for line in lines[2:]}
        self.assertEqual(len(rows), 11)
        self.assertRegex(rows['7A00-1'], r'7A00-1 +iCUE LINK QX RGB +qx +34 +not known yet +red \(255,0,0\)')
        self.assertRegex(rows['7A00-13'], r'iCUE LINK H150i +other +20 +not known yet')     # a cooler no drawing has a kind for
        self.assertRegex(rows['7A00-25'], r'HX1000i +other +0 +not known yet +no lights')
        self.assertRegex(rows['B400-2'], r'iCUE LINK RX RGB +rx \(its rings not seen yet\) +8 ')
        self.assertRegex(rows['B400-3'], r'iCUE LINK LX RGB +lx +18 +not known yet +blue ')


if __name__ == '__main__':
    unittest.main()

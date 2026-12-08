"""The list of a PC's devices for a person (tools/windows/devices.py), from what the keeper found on the two made-up hubs.

It proves that the list is made from the keeper's file and the map alone, names every
device with its kind and its lights, gives each lit device the colour it has in the "all"
picture, and says where a device sits only when the map has an entry for it.
"""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

from ledlab import keeper, machine
from test_keeper import Clock, SERIAL_A, SERIAL_B, degrees
from test_linkhub import A_SPEEDS, B_SPEEDS, B_TEMPERATURES, HUB_A, HUB_B, MadeUpHub

PATH = Path(__file__).resolve().parents[1] / 'tools' / 'windows' / 'devices.py'
spec = importlib.util.spec_from_file_location('devices_list', PATH)
devices = importlib.util.module_from_spec(spec)
sys.modules['devices_list'] = devices
spec.loader.exec_module(devices)


class ListTests(unittest.TestCase):
    def setUp(self):
        self.where = Path(self.enterContext(tempfile.TemporaryDirectory()))
        doors = {SERIAL_A: MadeUpHub(HUB_A, A_SPEEDS, degrees(27.0)), SERIAL_B: MadeUpHub(HUB_B, B_SPEEDS, B_TEMPERATURES)}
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
        self.assertIn('18 devices, 17 with lights, 364 lights', lines[0])       # the cooler's screen cap has its own 24 (kinds.apart)
        self.assertIn('The case: not said yet', lines[0])
        rows = {line.split()[0]: line for line in lines[2:]}
        self.assertEqual(len(rows), 18)
        self.assertRegex(rows['7A00-1'], r'7A00-1 +iCUE LINK QX RGB +qx +34 +not known yet +red \(255,0,0\)')
        self.assertRegex(rows['7A00-13'], r'iCUE LINK TITAN 360 +titan \(its rings not seen yet\) +20 +not known yet')
        self.assertRegex(rows['7A00-14'], r"a cooler's screen cap +cap \(its rings not seen yet\) +24 +not known yet")
        self.assertRegex(rows['7A00-25'], r'HX1200i +other +0 +not known yet +no lights')
        self.assertRegex(rows['B400-2'], r'iCUE LINK RX RGB +rx \(its rings not seen yet\) +8 ')
        self.assertRegex(rows['B400-16'], r'iCUE LINK LX RGB +lx +18 +not known yet +rose ')

    def test_every_lit_device_has_a_colour_no_other_has_and_it_is_the_all_pictures(self):
        found = json.loads((self.where / 'found.json').read_text(encoding='utf-8'))
        rows = [row for row in devices.listed(found, machine.read(self.where)) if row['lights']]
        self.assertEqual(len({row['colour'] for row in rows}), 17)
        # seventeen lit devices, the cooler's cap one of its own: once round the wheel, and
        # two neighbours share one of the sixteen words (their colours are not the same)
        self.assertEqual(sorted({row['word'] for row in rows}), sorted(devices.WORDS))
        self.assertEqual(len(rows), 17)
        everyone = [row['name'] for row in rows]
        order = {'picture': 'all', 'device': None, 'colour': (255, 255, 255), 'until': 0.0}
        picture = machine.picture(order, [(row['name'], row['lights']) for row in rows[:5]], everyone)     # hub A's row
        at = 0
        for row in rows[:5]:
            body = picture[3 * (at + 2):3 * (at + 3)]                   # its third light: the first two are white and dim white
            self.assertEqual(body, bytes(int(part * .4) for part in row['colour']), row['name'])
            at += row['lights']

    def test_a_place_is_said_only_for_a_device_someone_placed(self):
        machine.set_case('7000d', self.where)
        machine.put('B400-3', 'front-2', 'out', 90, folder=self.where)
        machine.put('7A00-2', 'top-1', 'in', 0, 'inner', folder=self.where)
        code, lines = self.said()
        self.assertEqual(code, 0, lines)
        self.assertIn('The case: 7000d', lines[0])
        rows = {line.split()[0]: line for line in lines[2:]}
        self.assertIn('front-2, facing out, first light at 90 degrees', rows['B400-3'])
        self.assertIn('top-1 (inner), facing in, first light at 0 degrees', rows['7A00-2'])
        self.assertEqual(sum('not known yet' in line for line in rows.values()), 16)

    def test_as_a_table_for_a_page(self):
        code, lines = self.said('--markdown')
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines[0], '| Device | The hub says | Kind | Lights | Where it sits | Its colour in "all" |')
        self.assertEqual(len(lines), 2 + 18)
        self.assertEqual(lines[2], '| 7A00-1 | iCUE LINK QX RGB | qx | 34 | not known yet | red (255,0,0) |')

    def test_no_hub_is_touched_and_nothing_is_written(self):
        before = {path.name: path.read_bytes() for path in self.where.iterdir()}
        packets = [len(door.log) for door in self.doors.values()]
        self.said()
        self.assertEqual({path.name: path.read_bytes() for path in self.where.iterdir()}, before)
        self.assertEqual([len(door.log) for door in self.doors.values()], packets)

    def test_without_the_keepers_file_it_says_so(self):
        (self.where / 'found.json').unlink()
        code, lines = self.said()
        self.assertEqual(code, 2)
        self.assertIn('is not there: the keeper writes it', lines[0])


if __name__ == '__main__':
    unittest.main()

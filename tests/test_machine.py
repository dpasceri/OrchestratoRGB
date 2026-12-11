"""A machine's own map (orchestratorgb/map/machine.py) and the places of a kind of case (orchestratorgb/map/kinds.py):
the plain case's places as its drawing has them, every light's place worked out from a made-up
map in it, and the slave's side of mapping over the beat's line, where every order is done as
if it were typed there and nothing is answered."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from orchestratorgb.link import beat
from orchestratorgb.map import kinds, machine


def fan_box(spot, layer='outer'):
    """The space a 120 mm fan, 25 thick, takes in a place: (least, most) on each axis."""
    middle = [spot.at[k] - (kinds.STACK * spot.out[k] if layer == 'inner' else 0) for k in range(3)]
    reach = [12.5 if spot.out[k] else 60.0 for k in range(3)]
    return tuple((middle[k] - reach[k], middle[k] + reach[k]) for k in range(3))


class PlainCaseTests(unittest.TestCase):
    """The plain case, for a PC whose case nobody has drawn: a place on every side a fan can
    sit, each on the right side and in the right order, none of it a real case's millimetres."""

    ROWS = {'front': (4, (1, 0, 0)), 'top': (4, (0, 1, 0)), 'rear': (2, (-1, 0, 0)), 'bottom': (4, (0, -1, 0)),
            'glass': (4, (0, 0, 1)), 'tray': (4, (0, 0, -1))}
    # The box, as case-plain.js draws it (CASE_PLAIN_BODY): its faces along x, y and z.
    BOX = ((-275.0, 275.0), (20.0, 600.0), (-124.0, 124.0))

    def test_its_places_are_the_3d_models_own(self):
        # case-plain.js draws the box and says where its places are; the map's table has the same numbers.
        if not shutil.which('node'):
            self.skipTest('no node here to read the 3D model with')
        read = ("const plain = await import('./orchestratorgb/page/case-plain.js');"
                "console.log(JSON.stringify({mounts: plain.CASE_PLAIN_MOUNTS, cooler: plain.CASE_PLAIN_COOLER, body: plain.CASE_PLAIN_BODY,"
                " inset: plain.PLAIN_INSET, step: plain.PLAIN_STEP}));")
        model = json.loads(subprocess.run(['node', '--input-type=module', '-e', read], cwd=Path(__file__).parent.parent,
                                          check=True, capture_output=True, text=True, timeout=120).stdout)
        drawn = {f'{row}-{i}': kinds.Place(tuple(float(n) for n in at), tuple(mount['facing']))
                 for row, mount in model['mounts'].items() for i, at in enumerate(mount['fans'], 1)}
        for name in ('cpu', 'cpu-cap'):
            drawn[name] = kinds.Place(tuple(float(n) for n in model['cooler'][name]), tuple(model['cooler']['facing']))
        self.assertEqual(drawn, kinds.CASES['plain'])
        self.assertEqual(list(drawn), list(kinds.CASES['plain']))                    # and in the same order
        body = model['body']
        self.assertEqual(((body['rear'], body['front']), (body['bottom'], body['top']), (-body['half'], body['half'])), self.BOX)
        self.assertEqual((model['inset'], model['step']), (20, 120))

    def test_every_light_of_a_fan_in_it_has_a_place_and_a_row_of_fans_lies_in_its_order(self):
        # What a look is drawn from (machine.lights): in the plain case a placed fan's lights have places,
        # round the middle of its place, and the fans of a side lie one after another the way their
        # names count. That is what a theme needs of a case nobody has drawn.
        held = {'case': 'plain', 'devices': {f'B400-{n}': {'place': place, 'facing': 'out', 'turn': 0, 'layer': 'outer'}
                                              for n, place in enumerate((p for p in kinds.CASES['plain'] if kinds.side_of(p) != 'cpu'), 1)}}
        found = [(name, 'lx', 18) for name in held['devices']]
        middles = {}
        for device, ring, _, at in machine.lights(found, held):
            self.assertIsNotNone(at, device)
            spot = kinds.CASES['plain'][held['devices'][device]['place']]
            self.assertAlmostEqual(sum((a - b) ** 2 for a, b in zip(at, spot.at)) ** .5, kinds.KINDS['lx'].rings[ring].radius, places=2)
            middles.setdefault(held['devices'][device]['place'], []).append(at)
        self.assertEqual(len(middles), 22)
        centre = {place: tuple(round(sum(at[k] for at in lights) / len(lights), 3) for k in range(3)) for place, lights in middles.items()}
        self.assertEqual(centre, {place: kinds.CASES['plain'][place].at for place in centre})
        self.assertGreater(centre['front-1'][1], centre['front-4'][1])              # down the front
        self.assertGreater(centre['top-1'][0], centre['top-4'][0])                  # from the front to the back along the top
        self.assertGreater(centre['glass-1'][0], centre['glass-4'][0])
        self.assertGreater(centre['tray-1'][1], centre['tray-4'][1])


class MapperTests(unittest.TestCase):
    """The slave's side of mapping over the beat's line: what a master's order does here.
    The report is the map as it then stands, in the map's rows. It is never sent to the
    master (a slave answers nothing); a master runs this same class on its own copy."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.where = self.folder.name
        self.now = [1_800_000_000.0]
        self.mapper = machine.Mapper(self.where, lambda: self.now[0])
        self.found = [('AB12-1', 'qx', 34), ('AB12-3', 'lx', 18), ('34CD-13', 'titan', 44), ('34CD-25', 'other', 0)]

    def take(self, line=None):
        if line is not None:
            self.mapper.take(beat.from_leader(line))
        report = self.mapper.report()
        beat.told(report['case'], report['devices'])                # every report is a map the rules take
        return report

    def test_before_anyone_said_anything_the_map_is_empty_and_says_so(self):
        self.assertEqual(self.mapper.report(), {'case': '', 'test': '', 'test_device': '', 'devices': []})
        machine.set_case('7000d', self.where)
        self.assertEqual(self.take()['case'], '7000d')    # a case and nothing found yet
        self.assertEqual(self.take()['devices'], [])

    def test_what_is_plugged_in_is_told_as_whatever_holds_the_hubs_found_it(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found + [('bad name', 'qx', 34), ('AB12-3', 'lx', 18), ('AB12-9', 'Not A Kind', 8), ('AB12-8', 'rx', 9999)])
        self.assertEqual(self.take()['devices'], ['AB12-1 qx 34', 'AB12-3 lx 18', '34CD-13 titan 44', '34CD-25 other 0'])
        self.assertEqual(self.mapper.refused, 0)

    def test_an_entry_is_written_as_if_typed_here_and_told_back(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found)
        report = self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))
        self.assertEqual(report['devices'][1], 'AB12-3 lx 18 front-2 out 90 outer')
        self.assertEqual(machine.read(self.where)['devices'], {'AB12-3': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}})
        self.take(beat.entry('AB12-3', 'top-1', 'in', 0, 'inner'))  # said again, it moves
        self.assertEqual(machine.read(self.where)['devices']['AB12-3'], {'place': 'top-1', 'facing': 'in', 'turn': 0, 'layer': 'inner'})
        report = self.take(beat.forget('AB12-3'))
        self.assertEqual(report['devices'][1], 'AB12-3 lx 18')
        self.assertEqual(machine.read(self.where)['devices'], {})
        self.take(beat.forget('AB12-3'))                            # twice is fine
        self.assertEqual(self.mapper.refused, 0)

    def test_a_device_put_where_another_sits_takes_its_place_in_one_write(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found)
        self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))
        self.take(beat.entry('AB12-1', 'front-2', 'in', 30, 'inner'))       # the other layer of the same place: both stay
        self.assertEqual(set(machine.read(self.where)['devices']), {'AB12-1', 'AB12-3'})
        report = self.take(beat.entry('AB12-1', 'front-2', 'in', 30, 'outer'))
        self.assertEqual(report['devices'][:2], ['AB12-1 qx 34 front-2 in 30 outer', 'AB12-3 lx 18'])
        self.assertEqual(set(machine.read(self.where)['devices']), {'AB12-1'})

    def test_which_way_a_fan_blows_comes_as_its_own_message_and_stays_through_a_turn(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found)
        # Which way a fan blows comes in a message of its own, is told back on the fan's row, and stays
        # when the mapper turns the fan (an entry message says nothing of it).
        self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))
        told = self.take(beat.air('AB12-3', 'intake'))
        self.assertIn('AB12-3 lx 18 front-2 out 90 outer intake', told['devices'])
        told = self.take(beat.entry('AB12-3', 'front-2', 'in', 120, 'outer'))
        self.assertIn('AB12-3 lx 18 front-2 in 120 outer intake', told['devices'])
        told = self.take(beat.air('AB12-3', ''))
        self.assertIn('AB12-3 lx 18 front-2 in 120 outer', told['devices'])
        refused = self.mapper.refused
        self.take(beat.air('AB12-1', 'exhaust'))                    # a fan that sits nowhere: nothing to say it of
        self.assertEqual(self.mapper.refused, refused + 1)

    def test_what_this_machine_would_refuse_by_hand_changes_nothing(self):
        self.mapper.found(self.found)
        self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))      # no case said yet
        self.assertEqual((self.mapper.refused, machine.read(self.where)['devices']), (1, {}))
        machine.set_case('7000d', self.where)
        self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))
        before = machine.map_file(self.where).read_bytes()
        for line in (beat.entry('AB12-1', 'nowhere', 'out', 0, 'outer'),       # not a place of this case
                     beat.entry('34CD-13', 'cpu', 'out', 0, 'inner'),          # the cooler's head has no inner place
                     beat.entry('AB12-1', 'front-9', 'out', 0, 'outer')):
            self.take(line)
            self.assertEqual(machine.map_file(self.where).read_bytes(), before)
        self.assertEqual(self.mapper.refused, 4)
        # An entry that is refused evicts no one: the cooler sits on its head, and a fan
        # sent to the head's inner place, which there is none of, leaves it there.
        self.take(beat.entry('34CD-13', 'cpu', 'out', 0, 'outer'))
        self.take(beat.entry('AB12-3', 'cpu', 'out', 0, 'inner'))
        self.assertEqual(machine.read(self.where)['devices']['34CD-13']['place'], 'cpu')
        self.assertEqual(machine.read(self.where)['devices']['AB12-3']['place'], 'front-2')
        self.mapper.take({'name': 'beat'})                          # not a message for the map
        self.mapper.take({'name': 'entry'})                         # nor a whole one
        self.assertEqual(self.mapper.refused, 7)

    def test_a_test_is_ordered_as_by_hand_ends_by_itself_and_is_told(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found)
        report = self.take(beat.test('split', 'AB12-3', 5))
        self.assertEqual((report['test'], report['test_device']), ('split', 'AB12-3'))
        self.assertEqual(machine.order(self.where, lambda: self.now[0]),
                         {'picture': 'split', 'device': 'AB12-3', 'colour': (255, 255, 255), 'until': self.now[0] + 300, 'sits': ()})
        report = self.take(beat.test('all', '', 60))
        self.assertEqual((report['test'], report['test_device']), ('all', ''))
        self.now[0] += 3601
        self.assertEqual(self.take()['test'], '')         # its time is up
        self.take(beat.test('one', 'AB12-1', 1))
        self.assertEqual(self.take(beat.test('off'))['test'], '')
        self.assertIsNone(machine.order(self.where, lambda: self.now[0]))
        self.take(beat.test('one', '', 1))                          # "one" of none: refused here, as by hand
        self.assertEqual((self.mapper.refused, self.take()['test']), (1, ''))

    def test_a_question_for_the_map_is_no_order_and_changes_nothing(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found)
        before = self.mapper.report()
        for gone in ({'name': 'ask'}, {'name': 'hello'}, {'name': 'map', 'case': 'plain', 'test': '', 'test_device': '', 'devices': []}):
            self.mapper.take(gone)
        self.assertEqual((self.mapper.refused, self.mapper.report()), (3, before))

    def test_a_map_file_that_cannot_be_read_is_told_as_nothing_and_never_guessed(self):
        self.mapper.found(self.found)
        machine.map_file(self.where).write_text('not a map', encoding='utf-8')
        report = self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))
        self.assertEqual((report['case'], report['devices'][1], self.mapper.refused), ('', 'AB12-3 lx 18', 1))
        self.assertEqual(machine.map_file(self.where).read_text(encoding='utf-8'), 'not a map')

    def test_a_device_that_is_unplugged_keeps_its_entry_and_is_not_told(self):
        machine.set_case('7000d', self.where)
        self.mapper.found(self.found)
        self.take(beat.entry('AB12-3', 'front-2', 'out', 90, 'outer'))
        self.mapper.found(self.found[:1])
        self.assertEqual(self.take()['devices'], ['AB12-1 qx 34'])
        self.assertIn('AB12-3', machine.read(self.where)['devices'])


if __name__ == '__main__':
    unittest.main()

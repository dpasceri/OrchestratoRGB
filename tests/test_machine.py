"""A machine's own map (ledlab/machine.py) and what a kind of device and of case is
(ledlab/kinds.py): entries only as someone wrote them, every light's place worked out from
them, and the test pictures a person tells the devices apart by."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from ledlab import beat, kinds, linkhub, machine


class KindsTests(unittest.TestCase):
    def test_a_kinds_rings_hold_as_many_lights_as_the_hub_counts(self):
        counted = {key: sum(ring.count for ring in kind.rings) for key, kind in kinds.KINDS.items()}
        self.assertEqual(counted, {'qx': 34, 'lx': 18, 'rx': 8, 'titan': 20, 'cap': 24})
        for number, key in kinds.OF_HUB.items():        # and the hub file says the same of each
            told = linkhub.KINDS[number][0][2]          # (a cap's own count is none there: its 24 are counted with the cooler's)
            self.assertEqual(linkhub.CAP_LIGHTS if key == 'cap' else told, counted[key], number)

    def test_what_a_hub_reports_is_a_kind_known_here_or_only_counted(self):
        self.assertEqual(kinds.kind_of(1, 34), 'qx')
        self.assertEqual(kinds.kind_of(2, 18), 'lx')
        self.assertEqual(kinds.kind_of(15, 8), 'rx')
        self.assertEqual(kinds.kind_of(17, 44), 'titan')            # a cooler with its screen cap's lights counted in
        self.assertEqual(kinds.kind_of(17, 20), 'titan')            # ... and one without a cap
        self.assertEqual(kinds.kind_of(17, 30), 'other')
        self.assertEqual((kinds.kind_of(6, 0), kinds.kind_of(6, 24)), ('cap', 'cap'))      # the cap: the hub counts none for it
        self.assertEqual(kinds.rings('titan', 44), (kinds.Ring(20, 36.0, 1), kinds.Ring(24, 29.2, 1)))     # not yet taken apart
        self.assertEqual(kinds.rings('titan', 20), (kinds.Ring(20, 36.0, 1),))
        self.assertEqual(kinds.kind_of(99, 12), 'other')
        self.assertEqual(kinds.rings('other', 12), (kinds.Ring(12, 0.0, 1),))
        self.assertEqual(kinds.rings('other', 0), ())

    def test_a_coolers_screen_cap_is_given_its_own_lights(self):
        # The hub counts the cap's 24 with the cooler's 20 and lists the cap after it with none. For the
        # map they are two devices, so each is lit, placed and turned by itself. The lights keep the
        # hub's order.
        hub = [('34CD-4', 'qx', 34), ('34CD-13', 'titan', 44), ('34CD-14', 'cap', 0), ('34CD-25', 'other', 0)]
        self.assertEqual(kinds.apart(hub), [('34CD-4', 'qx', 34), ('34CD-13', 'titan', 20), ('34CD-14', 'cap', 24), ('34CD-25', 'other', 0)])
        self.assertEqual(sum(count for _, _, count in kinds.apart(hub)), sum(count for _, _, count in hub))
        self.assertEqual(kinds.apart(kinds.apart(hub)), kinds.apart(hub))                    # once is enough
        for left in ([('34CD-13', 'titan', 44), ('34CD-25', 'other', 0)],                    # no cap listed after it
                     [('34CD-13', 'titan', 20), ('34CD-14', 'cap', 0)],                      # a cooler that counts only its own
                     [('34CD-14', 'cap', 0), ('34CD-13', 'titan', 44)], []):                # the cap before it: not what a hub says
            self.assertEqual(kinds.apart(left), left)
        # Which rings the split picture lights: the ones furthest out.
        self.assertEqual([kinds.lit_rings(*kind) for kind in (('qx', 34), ('lx', 18), ('rx', 8), ('titan', 20), ('cap', 24), ('other', 9))],
                         [[True, True, False, False], [True, False], [True], [True], [True], [True]])
        # Each has a place of its own on the board, and neither has an inner one.
        self.assertEqual((kinds.CASES['7000d']['cpu'].out, kinds.CASES['7000d']['cpu-cap'].out), ((0, 0, 1), (0, 0, 1)))

    def test_the_7000ds_places_are_the_3d_models_own(self):
        model = (Path(__file__).parent.parent / 'ledlab' / 'case-7000d.js').read_text(encoding='utf-8')
        for line in ('column(4, 120, 300, y => [204.5, y, 0])', 'column(3, 120, -15, x => [x, 556, 0])',
                     'column(4, 120, 310.5, y => [153.2, y, -98.5])', 'REAR_FAN_7000D = Object.freeze([40.8, 420.3])'):
            self.assertIn(line, model)
        self.assertIn('rear: -264.5', model)
        column = lambda n, pitch, centre: [centre + (i - (n - 1) / 2) * pitch for i in range(n)]
        places = kinds.CASES['7000d']
        self.assertEqual([places[f'front-{i}'].at for i in (4, 3, 2, 1)], [(204.5, y, 0.0) for y in column(4, 120, 300)])
        self.assertEqual([places[f'top-{i}'].at for i in (3, 2, 1)], [(x, 556.0, 0.0) for x in column(3, 120, -15)])
        self.assertEqual([places[f'tray-{i}'].at for i in (4, 3, 2, 1)], [(153.2, y, -98.5) for y in column(4, 120, 310.5)])
        self.assertEqual(places['rear-1'].at, (-264.5 + 13.5, 420.3, 40.8))
        self.assertEqual({places[name].out for name in ('front-1', 'top-1', 'rear-1', 'tray-1')},
                         {(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, -1)})

    def test_the_coolers_two_places_are_the_middles_of_its_lit_parts_as_the_3d_model_draws_them(self):
        # The cooler as case-second-cooler.js stands it in the 7000D with its default arguments, its
        # root at the case's origin: 'cpu' the middle of its cap's lit side, which the cooler's own 20
        # lights are taken to light, 'cpu-cap' the middle of the ring round its screen, the cap's 24.
        if not shutil.which('node'):
            self.skipTest('no node here to build the 3D model with')
        build = ("const T = await import('./ledlab/vendor/three/three.module.min.js');"
                 "const {createSecondCooler} = await import('./ledlab/case-second-cooler.js');"
                 "const cooler = createSecondCooler(T), middles = {}; cooler.root.updateMatrixWorld(true);"
                 "cooler.root.traverse(o => {if (o.isMesh) middles[o.name] = new T.Box3().setFromObject(o).getCenter(new T.Vector3()).toArray();});"
                 "console.log(JSON.stringify(middles));")
        drawn = json.loads(subprocess.run(['node', '--input-type=module', '-e', build], cwd=Path(__file__).parent.parent,
                                          check=True, capture_output=True, text=True, timeout=120).stdout)
        places = kinds.CASES['7000d']
        for place, part in (('cpu', 'TITAN · Cap side light'), ('cpu-cap', 'TITAN · Screen ring light')):
            for axis, (held, middle) in enumerate(zip(places[place].at, drawn[part])):
                self.assertAlmostEqual(held, middle, delta=.01, msg=f'{place} on axis {axis}')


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

    def test_it_has_a_place_on_every_side_a_fan_can_sit_named_as_the_7000ds_are(self):
        places = kinds.CASES['plain']
        self.assertEqual(list(places), [f'{row}-{i}' for row, (count, _) in self.ROWS.items() for i in range(1, count + 1)] + ['cpu', 'cpu-cap'])
        for row, (count, out) in self.ROWS.items():
            self.assertEqual({places[f'{row}-{i}'].out for i in range(1, count + 1)}, {out}, row)
        self.assertEqual(len({out for _, out in self.ROWS.values()}), 6)            # every side of a box
        self.assertEqual((places['cpu'].out, places['cpu-cap'].out), ((0, 0, 1), (0, 0, 1)))
        # Every name the 7000D has means the same here: a map made in the plain case reads the same way.
        self.assertEqual(set(kinds.CASES['7000d']) - set(places), set())
        for case, held in kinds.CASES.items():
            for place in held:
                self.assertIn(kinds.side_of(place), kinds.SIDES, (case, place))
        self.assertEqual(set(kinds.ABOUT), set(kinds.CASES))

    def test_each_row_runs_in_the_order_its_names_say_on_one_step(self):
        # front-1 the top one, top-1 the one nearest the front, rear-1 the top one, bottom-1 and
        # glass-1 the ones nearest the front, tray-1 the top one: each next one 120 mm on.
        places = kinds.CASES['plain']
        runs_along = {'front': (1, -120), 'top': (0, -120), 'rear': (1, -120), 'bottom': (0, -120), 'glass': (0, -120), 'tray': (1, -120)}
        for row, (count, _) in self.ROWS.items():
            axis, step = runs_along[row]
            for i in range(1, count):
                here, there = places[f'{row}-{i}'].at, places[f'{row}-{i + 1}'].at
                self.assertEqual(tuple(round(b - a, 6) for a, b in zip(here, there)), tuple(step if k == axis else 0 for k in range(3)), (row, i))
        # The same order in the 7000D, where its rows have these names.
        seven = kinds.CASES['7000d']
        for row, (axis, _) in runs_along.items():
            ordered = [seven[name].at[axis] for name in seven if kinds.side_of(name) == row]
            self.assertEqual(ordered, sorted(ordered, reverse=True), row)

    def test_every_fan_is_inside_the_box_20_mm_in_from_its_own_side_and_in_no_other_fans_way(self):
        places = kinds.CASES['plain']
        fans = {name: spot for name, spot in places.items() if kinds.side_of(name) != 'cpu'}
        for name, spot in fans.items():
            axis = next(k for k in range(3) if spot.out[k])
            face = self.BOX[axis][1] if spot.out[axis] > 0 else self.BOX[axis][0]
            self.assertEqual(spot.at[axis] + 20 * spot.out[axis], face, name)        # its middle 20 mm in from the outside of its side
            for layer in machine.LAYERS:
                for (least, most), (low, high) in zip(fan_box(spot, layer), self.BOX):
                    self.assertTrue(low <= least and most <= high, (name, layer))
        # No two fans against the case take the same space (a second fan further in may: no case has a
        # radiator on every side at once).
        names = sorted(fans)
        for i, one in enumerate(names):
            for other in names[i + 1:]:
                apart = any(a[1] <= b[0] or b[1] <= a[0] for a, b in zip(fan_box(fans[one]), fan_box(fans[other])))
                self.assertTrue(apart, (one, other))
        for name in ('cpu', 'cpu-cap'):
            for at, (low, high) in zip(places[name].at, self.BOX):
                self.assertTrue(low < at < high, name)

    def test_its_places_are_the_3d_models_own_read_from_its_lines(self):
        # The same numbers as case-plain.js writes them, read without node (as the 7000D's are above),
        # so a PC that has none still holds the two alike.
        model = (Path(__file__).parent.parent / 'ledlab' / 'case-plain.js').read_text(encoding='utf-8')
        for line in ('CASE_PLAIN_BODY = Object.freeze({rear: -275, front: 275, bottom: 20, top: 600, half: 124})',
                     'PLAIN_STEP = 120, PLAIN_INSET = 20',
                     'at(centre + ((n - 1) / 2 - i) * PLAIN_STEP)',
                     'front: Object.freeze({facing: Object.freeze([1, 0, 0]), fans: row(4, 310, y => [FRONT - PLAIN_INSET, y, 0])})',
                     'top: Object.freeze({facing: Object.freeze([0, 1, 0]), fans: row(4, 0, x => [x, TOP - PLAIN_INSET, 0])})',
                     'rear: Object.freeze({facing: Object.freeze([-1, 0, 0]), fans: row(2, 370, y => [REAR + PLAIN_INSET, y, 30])})',
                     'bottom: Object.freeze({facing: Object.freeze([0, -1, 0]), fans: row(4, 0, x => [x, FLOOR + PLAIN_INSET, 0])})',
                     'glass: Object.freeze({facing: Object.freeze([0, 0, 1]), fans: row(4, 0, x => [x, 130, HALF - PLAIN_INSET])})',
                     'tray: Object.freeze({facing: Object.freeze([0, 0, -1]), fans: row(4, 310, y => [150, y, -HALF + PLAIN_INSET])})',
                     "cpu: Object.freeze([-110, 390, -11]), 'cpu-cap': Object.freeze([-110, 390, 4])"):
            self.assertIn(line, model)
        row = lambda n, centre: [centre + ((n - 1) / 2 - i) * 120 for i in range(n)]
        (rear, front), (floor, top), (_, half) = self.BOX
        places = kinds.CASES['plain']
        self.assertEqual([places[f'front-{i}'].at for i in (1, 2, 3, 4)], [(front - 20, y, 0.0) for y in row(4, 310)])
        self.assertEqual([places[f'top-{i}'].at for i in (1, 2, 3, 4)], [(x, top - 20, 0.0) for x in row(4, 0)])
        self.assertEqual([places[f'rear-{i}'].at for i in (1, 2)], [(rear + 20, y, 30.0) for y in row(2, 370)])
        self.assertEqual([places[f'bottom-{i}'].at for i in (1, 2, 3, 4)], [(x, floor + 20, 0.0) for x in row(4, 0)])
        self.assertEqual([places[f'glass-{i}'].at for i in (1, 2, 3, 4)], [(x, 130.0, half - 20) for x in row(4, 0)])
        self.assertEqual([places[f'tray-{i}'].at for i in (1, 2, 3, 4)], [(150.0, y, -half + 20) for y in row(4, 310)])
        self.assertEqual((places['cpu'].at, places['cpu-cap'].at), ((-110.0, 390.0, -11.0), (-110.0, 390.0, 4.0)))

    def test_its_places_are_the_3d_models_own(self):
        # case-plain.js draws the box and says where its places are; the map's table has the same numbers.
        if not shutil.which('node'):
            self.skipTest('no node here to read the 3D model with')
        read = ("const plain = await import('./ledlab/case-plain.js');"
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

    def test_a_map_in_it_is_made_and_read_as_any_other_and_says_what_it_is(self):
        with tempfile.TemporaryDirectory() as where:
            said = []
            run = lambda *words: machine.main(['--folder', where, *words], say=said.append)
            self.assertEqual(run('cases'), 0)
            self.assertEqual([line.split(':')[0].strip() for line in said], ['7000d', 'plain'])
            self.assertRegex(said[1], 'a case nobody has drawn.*right side.*right order.*not at the real millimetres')
            said.clear()
            self.assertEqual(run('case', 'plain'), 0)
            self.assertRegex(said[0], "^this machine's case is plain: a plain box.*not at the real millimetres")
            self.assertEqual(run('set', 'B400-3', 'glass-1', 'out', '0'), 0)
            self.assertEqual(run('set', 'B400-4', 'bottom-4', 'in', '90'), 0)
            self.assertEqual(run('set', 'B400-5', 'bottom-4', 'in', '90', 'inner'), 0)
            self.assertEqual(run('set', 'B400-6', 'bottom-5', 'in', '0'), 2)        # it has four on the floor
            self.assertEqual(run('set', 'B400-13', 'cpu', 'out', '0', 'inner'), 2)   # the cooler's head has no inner place here either
            said.clear()
            self.assertEqual(run('places'), 0)
            self.assertRegex(said[0], '^case: plain, a plain box.*not at the real millimetres')
            self.assertEqual(said[1:3], ['the front, 1 the top one:', '  front-1'])
            self.assertIn('the glass side, 1 the one nearest the front:', said)
            self.assertIn('  glass-1: B400-3', said)
            self.assertIn('  bottom-4: B400-4, B400-5 (inner)', said)
            self.assertEqual(len([line for line in said if line.startswith('  ')]), 24)
            self.assertEqual(machine.read(where), {'case': 'plain', 'devices': {
                'B400-3': {'place': 'glass-1', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
                'B400-4': {'place': 'bottom-4', 'facing': 'in', 'turn': 90, 'layer': 'outer'},
                'B400-5': {'place': 'bottom-4', 'facing': 'in', 'turn': 90, 'layer': 'inner'}}})
            # Said to be a 7000D after all: an entry would stay where that case has a place of the same
            # name; these three sit on the floor and against the glass, which it has no places on, and go.
            self.assertEqual(machine.set_case('7000d', where), ['B400-3', 'B400-4', 'B400-5'])
            said.clear()
            self.assertEqual(run('places'), 0)
            self.assertRegex(said[0], '^case: 7000d, the Corsair 7000D AIRFLOW')
            self.assertEqual(run('case', 'a-case-nobody-knows'), 2)
            self.assertRegex(said[-1], 'not a kind of case known here: 7000d, plain .*plain is for a case nobody has drawn')


class TimeWarpKindsTests(unittest.TestCase):
    def test_the_kinds_time_warp_takes_are_the_ones_the_hub_file_puts_into_it(self):
        """kinds.WARPS, by the map's names, for whoever draws a machine from its map; the
        hub file says the same by the hub's own numbers (linkhub.WARP_KINDS)."""
        self.assertEqual({kinds.OF_HUB[number] for number in linkhub.WARP_KINDS}, set(kinds.WARPS))
        self.assertEqual({key for number, key in kinds.OF_HUB.items() if number not in linkhub.WARP_KINDS} & set(kinds.WARPS), set())


class MapTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.where = self.folder.name

    def test_a_machine_nobody_mapped_has_no_case_and_no_entry(self):
        self.assertEqual(machine.read(self.where), {'case': None, 'devices': {}})
        with self.assertRaisesRegex(machine.Wrong, 'which kind of case'):
            machine.put('AB12-3', 'front-2', 'out', 90, folder=self.where)

    def test_an_entry_is_written_as_someone_saw_it_and_read_back(self):
        machine.set_case('7000d', self.where)
        machine.put('AB12-3', 'front-2', 'out', 90, folder=self.where)
        machine.put('34CD-13', 'cpu', 'out', 0, folder=self.where)
        self.assertEqual(machine.read(self.where), {'case': '7000d', 'devices': {
            'AB12-3': {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'},
            '34CD-13': {'place': 'cpu', 'facing': 'out', 'turn': 0, 'layer': 'outer'}}})
        machine.put('AB12-3', 'top-1', 'in', 359, folder=self.where)        # moved: its entry is replaced
        self.assertEqual(machine.read(self.where)['devices']['AB12-3'],
                         {'place': 'top-1', 'facing': 'in', 'turn': 359, 'layer': 'outer'})
        machine.forget('34CD-13', self.where)
        self.assertEqual(list(machine.read(self.where)['devices']), ['AB12-3'])
        with self.assertRaisesRegex(machine.Wrong, 'has no entry'):
            machine.forget('34CD-13', self.where)

    def test_what_is_not_an_entry_is_refused_and_writes_nothing(self):
        machine.set_case('7000d', self.where)
        machine.put('AB12-3', 'front-2', 'out', 90, folder=self.where)
        before = machine.map_file(self.where).read_text(encoding='utf-8')
        for device, place, facing, turn, why in (
                ('ab12-3', 'front-1', 'out', 0, 'not a device'), ('AB12', 'front-1', 'out', 0, 'not a device'),
                ('AB12-345', 'front-1', 'out', 0, 'not a device'), ('../x', 'front-1', 'out', 0, 'not a device'),
                ('AB12-4', 'front-9', 'out', 0, 'not a place'), ('AB12-4', 'front-1', 'up', 0, 'facing is out or in'),
                ('AB12-4', 'front-1', 'out', 360, 'turn is'), ('AB12-4', 'front-1', 'out', -1, 'turn is'),
                ('AB12-4', 'front-1', 'out', 1.5, 'turn is'), ('AB12-4', 'front-1', 'out', True, 'turn is'),
                ('AB12-4', 'front-2', 'out', 0, 'AB12-3 is the outer one in front-2 already')):
            with self.assertRaisesRegex(machine.Wrong, why):
                machine.put(device, place, facing, turn, folder=self.where)
        for layer, why in (('middle', 'layer is outer or inner'), (None, 'layer is outer or inner')):
            with self.assertRaisesRegex(machine.Wrong, why):
                machine.put('AB12-4', 'front-1', 'out', 0, layer, self.where)
        with self.assertRaisesRegex(machine.Wrong, 'no inner place'):
            machine.put('34CD-13', 'cpu', 'out', 0, 'inner', self.where)
        self.assertEqual(machine.map_file(self.where).read_text(encoding='utf-8'), before)

    def test_a_file_that_is_not_a_map_is_said_so_and_not_guessed_at(self):
        for held in ('', 'not json', '[]', '{"case": "7000d"}', '{"case": "a-case-nobody-knows", "devices": {}}',
                     '{"case": "7000d", "devices": {"AB12-3": {"place": "front-2"}}}',
                     '{"case": "7000d", "devices": {"AB12-3": {"place": "front-2", "facing": "out", "turn": 400, "layer": "outer"}}}',
                     '{"case": "7000d", "devices": {"AB12-3": {"place": "front-2", "facing": "out", "turn": 40}}}',
                     json.dumps({'case': '7000d', 'devices': {f'AB12-{i}': {} for i in range(65)}})):
            machine.map_file(self.where).write_text(held, encoding='utf-8')
            with self.assertRaises(machine.Wrong):
                machine.read(self.where)

    def test_another_kind_of_case_keeps_only_the_entries_it_has_a_place_for(self):
        machine.set_case('7000d', self.where)
        machine.put('AB12-3', 'front-2', 'out', 90, folder=self.where)
        self.assertEqual(machine.set_case('7000d', self.where), [])
        with self.assertRaisesRegex(machine.Wrong, 'not a kind of case'):
            machine.set_case('a-case-nobody-knows', self.where)

    def test_by_hand(self):
        said = []
        run = lambda *words: machine.main(['--folder', self.where, *words], say=said.append)
        self.assertEqual(run('places'), 2)
        self.assertEqual(run('case', '7000d'), 0)
        self.assertEqual(run('set', 'AB12-3', 'front-2', 'out', '90'), 0)
        self.assertEqual(run('set', 'AB12-4', 'front-2', 'out', '90'), 2)
        said.clear()
        self.assertEqual(run('show'), 0)
        self.assertEqual(run('set', 'AB12-7', 'top-1', 'in', '0'), 0)
        self.assertEqual(run('set', 'AB12-8', 'top-1', 'in', '0', 'inner'), 0)       # the second fan of a push and pull
        self.assertEqual(run('set', 'AB12-9', 'top-1', 'in', '0', 'inner'), 2)       # a third has no room
        said.clear()
        self.assertEqual(run('show'), 0)
        self.assertEqual(said, ['case: 7000d', '  AB12-3: front-2, facing out, first light at 90 degrees',
                                '  AB12-7: top-1, facing in, first light at 0 degrees',
                                '  AB12-8: top-1 (inner), facing in, first light at 0 degrees'])
        said.clear()
        self.assertEqual(run('places'), 0)
        self.assertIn('  front-2: AB12-3', said)
        self.assertIn('  top-1: AB12-7, AB12-8 (inner)', said)
        for device in ('AB12-7', 'AB12-8'):
            self.assertEqual(run('forget', device), 0)
        self.assertIn('  cpu', said)
        self.assertEqual(run('forget', 'AB12-3'), 0)
        self.assertEqual(machine.read(self.where)['devices'], {})


class LightsTests(unittest.TestCase):
    def setUp(self):
        self.held = {'case': '7000d', 'devices': {
            'AB12-3': {'place': 'front-2', 'facing': 'out', 'turn': 0, 'layer': 'outer'},
            'AB12-5': {'place': 'top-1', 'facing': 'in', 'turn': 90, 'layer': 'outer'},
            'AB12-6': {'place': 'top-1', 'facing': 'in', 'turn': 90, 'layer': 'inner'}}}

    def test_every_light_of_a_placed_fan_has_a_place_on_its_ring(self):
        row = machine.lights([('AB12-3', 'lx', 18)], self.held)
        self.assertEqual(len(row), 18)
        self.assertEqual([(ring, i) for _, ring, i, _ in row], [(0, i) for i in range(12)] + [(1, i) for i in range(6)])
        middle = kinds.CASES['7000d']['front-2'].at
        for _, ring, _, at in row:
            radius = kinds.KINDS['lx'].rings[ring].radius
            self.assertAlmostEqual(sum((a - b) ** 2 for a, b in zip(at, middle)) ** .5, radius, places=2)
            self.assertEqual(at[0], middle[0])                      # a front fan's lights stand in its own plane
        self.assertEqual(row[0][3], (204.5, 360 + 55.4, 0.0))      # the first light: up, with a turn of 0
        # A quarter round, clockwise for someone outside the front looking at the lit face: toward the cable side.
        self.assertEqual(row[3][3], (204.5, 360.0, -55.4))

    def test_the_turn_and_the_facing_are_the_entrys(self):
        row = machine.lights([('AB12-5', 'lx', 18)], self.held)
        middle = kinds.CASES['7000d']['top-1'].at
        # A top fan lies flat: "up" is the front. Its lit face looks into the case, so for someone
        # looking up at it from inside, a turn of 90 puts the first light a quarter round clockwise
        # from the front: to their right, which is the cable side.
        self.assertEqual(row[0][3], (middle[0], middle[1], -55.4))
        self.assertEqual(row[3][3], (middle[0] - 55.4, middle[1], 0.0))

    def test_two_fans_in_one_place_with_a_radiator_between_them(self):
        # A top in push pull on a radiator: the inner fan hangs a fan and a radiator lower.
        outer = machine.lights([('AB12-5', 'lx', 18)], self.held)
        inner = machine.lights([('AB12-6', 'lx', 18)], self.held)
        for (_, _, _, above), (_, _, _, below) in zip(outer, inner):
            self.assertEqual((below[0], round(above[1] - below[1], 3), below[2]), (above[0], kinds.STACK, above[2]))

    def test_a_device_nobody_placed_or_of_a_kind_not_known_here_has_lights_and_no_place(self):
        row = machine.lights([('AB12-9', 'qx', 34), ('AB12-3', 'other', 5), ('34CD-25', 'other', 0)], self.held)
        self.assertEqual(len(row), 39)
        self.assertTrue(all(at is None for _, _, _, at in row))
        self.assertEqual([device for device, _, _, _ in row[:34]], ['AB12-9'] * 34)


class TestPictureTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.where = self.folder.name
        self.row = [('AB12-1', 34), ('AB12-2', 8), ('AB12-3', 18)]
        self.everyone = ['34CD-1', '34CD-13', 'AB12-1', 'AB12-2', 'AB12-3', 'AB12-10']

    def test_one_lights_that_device_and_leaves_the_rest_dark(self):
        order = {'picture': 'one', 'device': 'AB12-2', 'colour': (255, 255, 255), 'until': 0}
        got = machine.picture(order, self.row, self.everyone)
        self.assertEqual(got, bytes(3 * 34) + b'\xff' * 24 + bytes(3 * 18))
        order['device'] = '34CD-1'                  # a device of the other hub: this hub is dark
        self.assertEqual(machine.picture(order, self.row, self.everyone), bytes(3 * 60))

    def test_all_gives_each_device_its_own_colour_and_marks_its_first_two_lights(self):
        order = {'picture': 'all', 'device': None, 'colour': (255, 255, 255), 'until': 0}
        got = machine.picture(order, self.row, self.everyone)
        self.assertEqual(len(got), 3 * 60)
        at, bodies = 0, []
        for device, count in self.row:
            lights = [got[3 * (at + i):3 * (at + i) + 3] for i in range(count)]
            self.assertEqual(lights[0], b'\xff\xff\xff', device)    # the first light
            self.assertEqual(lights[1], b'\x60\x60\x60', device)    # the second: which way the ring runs
            self.assertEqual(len(set(lights[2:])), 1)
            bodies.append(lights[2])
            at += count
        self.assertEqual(len(set(bodies)), 3)
        colours = [machine.colour_of(device, self.everyone) for device in self.everyone]
        self.assertEqual(len(set(colours)), len(self.everyone))     # no two alike, over both hubs
        self.assertEqual(machine.colour_of('34CD-1', self.everyone), (255, 0, 0))
        self.assertEqual(machine.colour_of('AB12-10', self.everyone), machine.colour_of('AB12-10', reversed(self.everyone)))

    def test_split_is_one_white_light_with_a_short_tail_on_the_outer_ring_and_says_nothing_else(self):
        order = {'picture': 'split', 'device': None, 'colour': (255, 255, 255), 'until': 0}
        tail, dark, white = bytes(machine.SPLIT_TAIL), bytes(machine.DARK), bytes(machine.SPLIT_START)
        self.assertEqual((tail, dark, white), (bytes((0, 110, 0)), bytes(3), bytes((255, 255, 255))))
        spell = lambda letters: b''.join({'W': white, 'g': tail, '.': dark}[letter] for letter in letters.replace(' ', ''))
        got = machine.picture(order, self.row, self.everyone)
        # A device with no place is lit as one screwed on upright with its lit face seen: the light at
        # the bottom white, the two before it (up the right of whoever looks at its lit face) green.
        # An RX and an LX (no datum known) count from the top. A QX's first light is at half past
        # four on its own face and its back ring is counted the other way round: the same place on
        # both outer rings. The hub rings are dark.
        qx = spell('gW.........g ..Wgg....... ...... ....')
        rx = spell('..ggW...')
        lx = spell('....ggW..... ......')
        self.assertEqual(got, qx + rx + lx)
        self.assertEqual([machine.split_colour(i, 12) for i in (0, 3, 4, 5, 6, 7)],
                         [(0, 0, 0), (0, 0, 0), (0, 110, 0), (0, 110, 0), (255, 255, 255), (0, 0, 0)])
        self.assertEqual([machine.tail(count) for count in (1, 4, 8, 12, 18, 20, 24)], [2, 2, 2, 2, 3, 3, 4])
        self.assertEqual(machine.picture(dict(order, sits=()), self.row, self.everyone), got)       # an order that says where nothing sits
        # A row that says the kinds gives the same; a kind not known here, or one that
        # does not hold that many lights, is one ring.
        named = [('AB12-1', 34, 'qx'), ('AB12-2', 8, 'rx'), ('AB12-3', 18, 'lx')]
        self.assertEqual(machine.picture(order, named, self.everyone), got)
        self.assertEqual(machine.picture(order, [('AB12-9', 10, 'other')], self.everyone), spell('...ggW....'))
        self.assertEqual(machine.picture(order, [('AB12-9', 7)], self.everyone), spell('.ggW...'))               # an odd ring: the first from straight down
        self.assertEqual(machine.picture(order, [('AB12-9', 20, 'qx')], self.everyone), spell('.......gggW.........'))
        # The cooler and its screen cap, each a device of its own; and a cooler whose row still has the
        # cap's lights counted in. The cap is as a fan: its white light at the bottom. The cooler's
        # lights shine through its side wall, which is all of it that shows through the glass, and run
        # together there: so its tail and its white light MEET half way up the side, green above and
        # white below.
        self.assertEqual((kinds.mark('titan'), kinds.mark('cap'), kinds.mark('qx'), kinds.mark('lx'), kinds.mark('rx'), kinds.mark('other')),
                         ((90, True), (180, False), (180, False), (180, False), (180, False), (180, False)))
        self.assertEqual(machine.picture(order, [('34CD-13', 20, 'titan'), ('34CD-14', 24, 'cap')], self.everyone),
                         spell('...gggW.............') + spell('........ggggW...........'))
        self.assertEqual([machine.split_colour(i, 20, 0, 1, 1, 90, True) for i in (2, 3, 5, 6, 7)],        # lights at 36, 54, 90, 108, 126 degrees
                         [machine.DARK, machine.SPLIT_TAIL, machine.SPLIT_TAIL, machine.SPLIT_START, machine.DARK])
        self.assertEqual(machine.picture(order, [('34CD-13', 44)], self.everyone), spell('...gggW.............') + dark * 24)
        self.assertEqual(machine.picture(order, [('AB12-9', 1)], self.everyone), white)
        # With a device named only that one is lit: "inner or outer ring and turn off the other".
        order['device'] = 'AB12-3'
        self.assertEqual(machine.picture(order, self.row, self.everyone), bytes(3 * 42) + lx)
        order['device'] = '34CD-14'
        self.assertEqual(machine.picture(order, [('34CD-13', 20, 'titan'), ('34CD-14', 24, 'cap')], self.everyone),
                         dark * 20 + spell('........ggggW...........'))

    def test_split_follows_the_map_white_at_the_bottom_and_its_tail_on_the_places_side(self):
        # The picture is drawn from where the map says each light is. Held against the code a
        # look is drawn from (lights): in every place, facing either way, at every turn of one
        # light, the white light is the one at the kind's mark (straight down; or the first
        # light from there back toward the top), the tail is the next few before it, and
        # every other light is dark: on the outer rings. The inner rings are dark. On the
        # cooler the white light is the first one past half way up the place's side and the
        # tail ends there: the two meet at the mark.
        # In every kind of case: the plain one has places that look out of the floor and out of
        # the glass side too.
        import math
        checked = 0
        for case, place, spot in ((case, place, spot) for case, places in kinds.CASES.items() for place, spot in places.items()):
            machine.set_case(case, self.where)
            up, side = machine.frame(spot.out)
            self.assertEqual(sum(a * b for a, b in zip(up, side)), 0)
            self.assertEqual((sum(a * b for a, b in zip(up, spot.out)), sum(a * b for a, b in zip(side, spot.out))), (0, 0))
            for kind, count in (('qx', 34), ('lx', 18), ('rx', 8), ('titan', 20), ('cap', 24)):
                for facing in machine.FACINGS:
                    for turn in range(0, 360, machine.step(kind, count)):
                        machine.write({'case': case, 'devices': {}}, self.where)
                        machine.put('AB12-3', place, facing, turn, folder=self.where)
                        told = machine.sits('AB12-3', self.where)
                        self.assertEqual(told, (('AB12-3', turn, machine.runs(spot.out, facing)),))
                        order = {'picture': 'split', 'device': 'AB12-3', 'colour': (255, 255, 255), 'until': 0, 'sits': told}
                        sent = machine.picture(order, [('AB12-3', count, kind)], ['AB12-3'])
                        where = machine.lights([('AB12-3', kind, count)], machine.read(self.where))
                        at = 0
                        for ring, lit in zip(kinds.KINDS[kind].rings, kinds.lit_rings(kind, count)):
                            between, whites = 360 / ring.count, 0
                            for i in range(ring.count):
                                colour, spot_of = sent[3 * (at + i):3 * (at + i) + 3], where[at + i][3]
                                away = [spot_of[k] - spot.at[k] for k in range(3)]
                                high, across = sum(a * b for a, b in zip(away, up)), sum(a * b for a, b in zip(away, side))
                                angle = math.degrees(math.atan2(across, high)) % 360        # clockwise from up, toward the side
                                mark, meet = kinds.mark(kind)
                                before = ((mark + (between if meet else 0) - angle) % 360) / between    # lights before the mark (or the light past it)
                                before = round(before) % ring.count if abs(before - round(before)) < 0.01 else before    # (the positions are rounded to a thousandth)
                                wanted = (machine.DARK if not lit else machine.SPLIT_START if before < 1 else
                                          machine.SPLIT_TAIL if before < 1 + machine.tail(ring.count) else machine.DARK)
                                self.assertEqual(tuple(colour), wanted, (case, place, kind, facing, turn, i, angle))
                                whites += tuple(colour) == machine.SPLIT_START
                            self.assertEqual(whites, 1 if lit else 0)                # one white light, wherever it is turned
                            at += ring.count
                        checked += 1
        self.assertEqual(checked, (14 + 24) * 2 * (12 + 12 + 8 + 20 + 24))            # the 7000D's fourteen places and the plain case's twenty-four

    def test_a_qx_has_lights_on_both_faces_and_the_back_rings_mirror_the_front_ones(self):
        # Seen on a real QX with the same lights lit on both outer rings: the two lit halves were each
        # other's mirror, their white lights side by side. Each ring runs clockwise seen on its own face,
        # from half past four on its own face.
        self.assertEqual(kinds.KINDS['qx'].datum, 135)
        self.assertEqual([kinds.KINDS[key].datum for key in ('lx', 'rx', 'titan')], [None, None, None])
        self.assertEqual(kinds.ring_turns('qx', 34, 135), [(135, 1), (225, -1), (135, 1), (225, -1)])
        self.assertEqual(kinds.ring_turns('qx', 34, 0), [(0, 1), (90, -1), (0, 1), (90, -1)])
        self.assertEqual(kinds.ring_turns('lx', 18, 40), [(40, 1), (40, 1)])
        self.assertEqual((kinds.first_turn('qx'), kinds.first_turn('lx'), kinds.first_turn('other')), (135, 0, 0))
        self.assertEqual((kinds.by_count(34), kinds.by_count(18), kinds.by_count(8), kinds.by_count(44), kinds.by_count(7)),
                         ('qx', 'lx', 'rx', 'titan', 'other'))
        # Upright in the rear place, its lit face out: seen from outside, the front ring's light i is
        # 135 + 30 i degrees clockwise from the top. The back ring's light i is where the front ring's
        # would be seen in a mirror that stands upright: the same height, the other side.
        machine.set_case('7000d', self.where)
        machine.put('AB12-1', 'rear-1', 'out', 135, folder=self.where)
        where = [spot for _, _, _, spot in machine.lights([('AB12-1', 'qx', 34)], machine.read(self.where))]
        middle = kinds.CASES['7000d']['rear-1'].at
        front, back, hub, back_hub = where[:12], where[12:24], where[24:30], where[30:]
        for ring, other in ((front, back), ):
            for mine, theirs in zip(ring, other):
                self.assertAlmostEqual(mine[1], theirs[1], places=2)                              # the same height
                self.assertAlmostEqual(mine[2] - middle[2], -(theirs[2] - middle[2]), places=2)  # the other side
        import math
        self.assertAlmostEqual(front[0][1] - middle[1], 54.0 * math.cos(math.radians(135)), places=2)     # half past four: below the middle
        self.assertGreater(front[0][2], middle[2])              # ... and to the right of someone outside, behind the case: the glass side
        self.assertLess(back[0][2], middle[2])                  # the back ring's first light: half past four for someone inside
        # And so the split picture shows the same on both outer rings: every lit light on the glass
        # side there, the two white ones at the same height. The hub rings are dark.
        order = {'picture': 'split', 'device': 'AB12-1', 'colour': (255, 255, 255), 'until': 0, 'sits': machine.sits('AB12-1', self.where)}
        sent = machine.picture(order, [('AB12-1', 34, 'qx')], ['AB12-1'])
        shown = [tuple(sent[3 * i:3 * i + 3]) for i in range(34)]
        for i, spot in enumerate(where):
            if shown[i] != machine.DARK:
                self.assertGreater(spot[2], middle[2], i)
                self.assertLess(i, 24)
        whites = [where[i] for i in range(34) if shown[i] == machine.SPLIT_START]
        self.assertEqual(len(whites), 2)
        self.assertAlmostEqual(whites[0][1], whites[1][1], places=2)
        self.assertAlmostEqual(whites[0][2], whites[1][2], places=2)
        self.assertLess(whites[0][1], middle[1])                # at the bottom
        # A photograph of a real QX lit by an older version of this file (every ring the same way round,
        # half of each lit): the entry said 330, the truth was 135. It lit lights 8 to 11 and 0 green and 1
        # white on both outer rings. As those truly sit (this file's places): two mirror halves, the
        # whites side by side at the bottom.
        truth = {'case': '7000d', 'devices': {'AB12-1': {'place': 'tray-1', 'facing': 'out', 'turn': 135, 'layer': 'outer'}}}
        sits_then, white_then = [8, 9, 10, 11, 0, 1], 1
        spots = [spot for _, _, _, spot in machine.lights([('AB12-1', 'qx', 34)], truth)]
        tray = kinds.CASES['7000d']['tray-1'].at
        self.assertTrue(all(spots[12 + i][0] > tray[0] for i in sits_then))                  # the back ring's: toward the front (the right, from the glass)
        self.assertTrue(all(spots[i][0] < tray[0] for i in sits_then))                       # the front ring's: the other side
        self.assertLess(spots[white_then][1], tray[1])                                       # both whites at the bottom ...
        self.assertLess(spots[12 + white_then][1], tray[1])
        self.assertAlmostEqual(spots[white_then][0] - tray[0], -(spots[12 + white_then][0] - tray[0]), places=2)     # ... side by side

    def test_which_way_a_fan_blows_is_its_owners_word_kept_beside_where_it_sits(self):
        # Which way a fan blows is said by hand. It is in an entry only once it is said, it stays when
        # the fan is turned or moved, and no light's place and no picture comes from it.
        machine.set_case('7000d', self.where)
        with self.assertRaises(machine.Wrong):
            machine.say_air('AB12-3', 'intake', self.where)                 # it sits nowhere yet
        machine.put('AB12-3', 'front-2', 'out', 90, folder=self.where)
        plain = {'place': 'front-2', 'facing': 'out', 'turn': 90, 'layer': 'outer'}
        self.assertEqual(machine.read(self.where)['devices'], {'AB12-3': plain})                # nothing said: nothing written
        before = machine.lights([('AB12-3', 'lx', 18)], machine.read(self.where)), machine.sits('AB12-3', self.where)
        machine.say_air('AB12-3', 'intake', self.where)
        self.assertEqual(machine.read(self.where)['devices'], {'AB12-3': dict(plain, air='intake')})
        self.assertEqual((machine.lights([('AB12-3', 'lx', 18)], machine.read(self.where)), machine.sits('AB12-3', self.where)), before)
        machine.put('AB12-3', 'top-1', 'in', 30, 'inner', folder=self.where)                    # moved and turned: the word stays
        self.assertEqual(machine.read(self.where)['devices']['AB12-3'], {'place': 'top-1', 'facing': 'in', 'turn': 30, 'layer': 'inner', 'air': 'intake'})
        machine.say_air('AB12-3', 'exhaust', self.where)
        self.assertEqual(machine.read(self.where)['devices']['AB12-3']['air'], 'exhaust')
        said = []
        self.assertEqual(machine.main(['--folder', self.where, 'show'], say=said.append), 0)
        self.assertIn('  AB12-3: top-1 (inner), facing in, first light at 30 degrees, exhaust', said)
        self.assertEqual(machine.main(['--folder', self.where, 'air', 'AB12-3', 'none'], say=said.append), 0)
        self.assertNotIn('air', machine.read(self.where)['devices']['AB12-3'])                  # taken back
        self.assertEqual(machine.main(['--folder', self.where, 'air', 'AB12-3', 'intake'], say=said.append), 0)
        self.assertEqual(said[-1], 'AB12-3: intake')
        for bad in ('in', 'Intake', 'both', None):
            with self.assertRaises(machine.Wrong):
                machine.say_air('AB12-3', bad, self.where)
        # A map file with a word that is not one of the two is not a map.
        held = json.loads(machine.map_file(self.where).read_text(encoding='utf-8'))
        held['devices']['AB12-3']['air'] = 'sideways'
        machine.map_file(self.where).write_text(json.dumps(held), encoding='utf-8')
        with self.assertRaises(machine.Wrong):
            machine.read(self.where)

    def test_the_frame_of_a_place_and_which_way_its_lights_run(self):
        places = kinds.CASES['7000d']
        glass, front, top = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
        self.assertEqual(machine.frame(places['front-2'].out), (top, glass))
        self.assertEqual(machine.frame(places['rear-1'].out), (top, glass))
        self.assertEqual(machine.frame(places['top-1'].out), (front, glass))     # a fan that lies flat: the front is its up
        self.assertEqual(machine.frame(places['tray-1'].out), (top, front))      # against the tray: the front is its side
        self.assertEqual(machine.frame(places['cpu'].out), (top, front))
        # Someone inside the case who looks at the front has the glass on their right, and sees the back of a fan that faces out.
        self.assertEqual((machine.runs(places['front-2'].out, 'out'), machine.runs(places['front-2'].out, 'in')), (-1, 1))
        self.assertEqual((machine.runs(places['rear-1'].out, 'out'), machine.runs(places['rear-1'].out, 'in')), (1, -1))
        self.assertEqual((machine.runs(places['cpu'].out, 'out'), machine.runs(places['cpu'].out, 'in')), (1, -1))
        # The plain case's two sides the 7000D has no place on. A fan on the floor lies flat as one
        # at the top does: the front is its up, the glass its side, and it is read from above, so one
        # whose lit face looks down and out of the case is seen from behind. A fan against the glass
        # is read from the glass side, as the cooler's head is.
        plain = kinds.CASES['plain']
        self.assertEqual((machine.frame(plain['bottom-1'].out), machine.frame(plain['top-1'].out)), ((front, glass), (front, glass)))
        self.assertEqual((machine.runs(plain['bottom-1'].out, 'out'), machine.runs(plain['bottom-1'].out, 'in')), (-1, 1))
        self.assertEqual((machine.runs(plain['top-1'].out, 'out'), machine.runs(plain['top-1'].out, 'in')), (1, -1))
        self.assertEqual(machine.frame(plain['glass-1'].out), (top, front))
        self.assertEqual((machine.runs(plain['glass-1'].out, 'out'), machine.runs(plain['glass-1'].out, 'in')), (1, -1))
        self.assertEqual((machine.runs(plain['tray-1'].out, 'out'), machine.runs(plain['tray-1'].out, 'in')), (-1, 1))
        self.assertEqual((machine.step('qx', 34), machine.step('lx', 18), machine.step('rx', 8), machine.step('titan', 44)), (30, 30, 45, 18))
        self.assertEqual((machine.step('other', 0), machine.step('other', 7)), (30, 51))

    def test_the_other_facing_leaves_the_white_light_at_the_bottom_and_moves_the_tail_across(self):
        # What the mapper's button for the facing sends: the other facing, the turn as it was. On the
        # real device (its lights where they are) the picture is then the one before in a mirror that
        # stands upright: the white light still at the bottom, the tail on the other side. A button that
        # sent the white light to the far end would say nothing of which way the fan really faces.
        for count in (8, 12, 20, 24):
            for turn in range(0, 360, 15):
                # where each light really is, clockwise from up for someone it faces, if the first entry was right
                angle = [(turn + 360 * i / count) % 360 for i in range(count)]
                was = [machine.split_colour(i, count, turn, 1) for i in range(count)]
                now = [machine.split_colour(i, count, turn, -1) for i in range(count)]
                head, other = angle[was.index(machine.SPLIT_START)], angle[now.index(machine.SPLIT_START)]
                self.assertLessEqual(abs(head - 180), 360 / count)              # at the bottom before ...
                self.assertLessEqual(abs(other - 180), 360 / count)             # ... and after
                self.assertTrue(all(angle[i] < 180 for i in range(count) if was[i] == machine.SPLIT_TAIL))      # the tail on the right
                self.assertTrue(all(angle[i] > 180 for i in range(count) if now[i] == machine.SPLIT_TAIL))      # ... then on the left
                self.assertEqual(was.count(machine.SPLIT_TAIL), now.count(machine.SPLIT_TAIL))
                self.assertEqual((was.count(machine.SPLIT_START), now.count(machine.SPLIT_START)), (1, 1))
                if 180 in angle:                                # a light straight down: the same one is white before and after
                    self.assertEqual(was.index(machine.SPLIT_START), now.index(machine.SPLIT_START))
                    self.assertEqual(angle[was.index(machine.SPLIT_START)], 180)
                else:                                           # none straight down: the nearest on either side of it, in turn
                    self.assertEqual((head, other), (max(a for a in angle if a < 180), min(a for a in angle if a > 180)))

    def test_the_order_says_what_the_map_says_of_the_devices_a_split_shows(self):
        wall = lambda: 1_800_000_000.0
        machine.start_test('split', 'AB12-3', folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall)['sits'], ())           # no map yet
        machine.set_case('7000d', self.where)
        machine.put('AB12-3', 'front-2', 'out', 90, folder=self.where)
        machine.put('AB12-1', 'top-1', 'in', 30, 'inner', folder=self.where)
        self.assertEqual(machine.order(self.where, wall)['sits'], (('AB12-3', 90, -1),))       # the one it shows
        machine.put('AB12-3', 'front-2', 'in', 120, folder=self.where)         # turned at the master: the next asking has it
        self.assertEqual(machine.order(self.where, wall)['sits'], (('AB12-3', 120, 1),))
        machine.start_test('split', folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall)['sits'], (('AB12-1', 30, -1), ('AB12-3', 120, 1)))
        machine.start_test('all', folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall)['sits'], ())           # the other pictures say nothing of the map
        machine.start_test('one', 'AB12-3', folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall)['sits'], ())
        # A map that cannot be read says nothing, and the test still stands; one that cannot be
        # read at this instant only (Windows, while it is replaced) is read again a moment later.
        machine.start_test('split', 'AB12-3', folder=self.where, wall=wall)
        good = machine.map_file(self.where).read_text(encoding='utf-8')
        machine.map_file(self.where).write_text('{not a map', encoding='utf-8')
        waits = []
        self.assertEqual(machine.sits('AB12-3', self.where, sleep=waits.append), ())
        self.assertEqual(waits, [machine.BUSY_WAIT])
        self.assertEqual(machine.order(self.where, wall)['picture'], 'split')
        mend = lambda seconds: machine.map_file(self.where).write_text(good, encoding='utf-8')
        self.assertEqual(machine.sits('AB12-3', self.where, sleep=mend), (('AB12-3', 120, 1),))

    def test_a_test_stands_until_its_time_is_up_or_it_is_called_off(self):
        now = [1_800_000_000.0]
        wall = lambda: now[0]
        self.assertIsNone(machine.order(self.where, wall))
        machine.start_test('one', 'AB12-2', minutes=2, folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall),
                         {'picture': 'one', 'device': 'AB12-2', 'colour': (255, 255, 255), 'until': now[0] + 120, 'sits': ()})
        now[0] += 119
        self.assertIsNotNone(machine.order(self.where, wall))
        now[0] += 2
        self.assertIsNone(machine.order(self.where, wall))          # its time is up
        machine.start_test('all', folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall)['picture'], 'all')
        machine.start_test('split', folder=self.where, wall=wall)
        self.assertEqual(machine.order(self.where, wall)['device'], None)
        machine.start_test('split', 'AB12-3', folder=self.where, wall=wall)
        self.assertEqual((machine.order(self.where, wall)['picture'], machine.order(self.where, wall)['device']), ('split', 'AB12-3'))
        machine.start_test('all', 'AB12-3', folder=self.where, wall=wall)      # "all" names no device
        self.assertIsNone(machine.order(self.where, wall)['device'])
        machine.end_test(self.where)
        self.assertIsNone(machine.order(self.where, wall))
        machine.end_test(self.where)                                # twice is fine

    def test_what_is_not_an_order_is_never_shown(self):
        now = 1_800_000_000.0
        for what, device, colour, minutes in (('everything', None, (1, 2, 3), 5), ('one', None, (1, 2, 3), 5),
                                              ('one', '../x', (1, 2, 3), 5), ('split', '../x', (1, 2, 3), 5),
                                              ('split', 7, (1, 2, 3), 5), ('all', None, (1, 2, 300), 5),
                                              ('all', None, (1, 2), 5), ('all', None, (1, 2, 3), 0),
                                              ('all', None, (1, 2, 3), 61)):
            with self.assertRaises(machine.Wrong):
                machine.start_test(what, device, colour, minutes, self.where, lambda: now)
        good = {'picture': 'all', 'device': None, 'colour': [1, 2, 3], 'until': now + 60}
        for held in ('', 'x', '[]', json.dumps({**good, 'until': now + 86400}), json.dumps({**good, 'until': 'never'}),
                     json.dumps({**good, 'picture': 'run'}), json.dumps({**good, 'device': 'AB12-1'}),
                     json.dumps({**good, 'picture': 'one'}), json.dumps({**good, 'more': 1}),
                     json.dumps({**good, 'picture': 'split', 'device': '../x'}), json.dumps({**good, 'picture': 'split', 'device': 3}),
                     json.dumps({**good, 'colour': [1, 2, 3.5]})):
            machine.order_file(self.where).write_text(held, encoding='utf-8')
            self.assertIsNone(machine.order(self.where, lambda: now), held)
        machine.order_file(self.where).write_text(json.dumps(good), encoding='utf-8')
        self.assertEqual(machine.order(self.where, lambda: now)['colour'], (1, 2, 3))

    def test_a_file_another_program_has_open_for_an_instant_is_tried_again(self):
        # Windows refuses to replace or take away a file at the instant another program reads it.
        tries, waits = [], []

        def refused_twice():
            tries.append(1)
            if len(tries) < 3:
                raise PermissionError('in use')
            return 'done'
        self.assertEqual(machine._when_free(refused_twice, waits.append), 'done')
        self.assertEqual((len(tries), waits), (3, [machine.BUSY_WAIT] * 2))

        def always():
            tries.append(1)
            raise PermissionError('in use')
        tries.clear()
        with self.assertRaises(PermissionError):
            machine._when_free(always, waits.append)
        self.assertEqual(len(tries), machine.BUSY_TRIES + 1)

        def gone():
            tries.append(1)
            raise FileNotFoundError('no such file')
        tries.clear()
        with self.assertRaises(FileNotFoundError):                  # any other refusal is passed on at once
            machine._when_free(gone, waits.append)
        self.assertEqual(len(tries), 1)

    def test_by_hand(self):
        said = []
        run = lambda *words: machine.main(['--folder', self.where, *words], say=said.append)
        self.assertEqual(run('test', 'one'), 2)
        self.assertEqual(run('test', 'one', 'AB12-2', '--minutes', '3'), 0)
        self.assertEqual(machine.order(self.where)['device'], 'AB12-2')
        self.assertEqual(run('test', 'all'), 0)
        self.assertEqual(machine.order(self.where)['picture'], 'all')
        self.assertEqual(run('test', 'all', 'AB12-2'), 2)
        self.assertEqual(run('test', 'split'), 0)
        self.assertEqual((machine.order(self.where)['picture'], machine.order(self.where)['device']), ('split', None))
        self.assertEqual(run('test', 'split', 'AB12-2'), 0)
        self.assertEqual(machine.order(self.where)['device'], 'AB12-2')
        self.assertEqual(run('test', 'split', 'nonsense'), 2)
        self.assertEqual(run('test', 'off'), 0)
        self.assertIsNone(machine.order(self.where))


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
        for gone in ({'name': 'ask'}, {'name': 'hello'}, {'name': 'map', 'case': '5000d', 'test': '', 'test_device': '', 'devices': []}):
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

"""The room table (orchestratorgb/themes/room.py): every light of a desk as a point in one
frame, made of the map's own pieces, kept as a PC's own and read by whoever paints by
place. And the room as bare points (tools/dots.py): every light a dot where it is. On a
made-up desk: a fan of four lights, a keyboard of three keys of which one is not drawn, a
mouse pad whose one light runs along an edge, and another PC of one ring stood turned on
the desk."""
from collections import namedtuple
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from orchestratorgb.themes import room

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import dots     # noqa: E402

FanLight = namedtuple('FanLight', 'i fan kind outer back index angle at')
FANS = tuple(FanLight(i, 7, 'lx', i < 2, False, i, 0.0, (100.0 + 10.0 * i, 200.0, 5.04)) for i in range(4))
TURNED = 90.0
CASE_AT = [-1000.0, 0.0, 500.0]


def moved(point):
    """A point of the other PC's own case in the room, as the map says it: `at` + [x cos t
    + z sin t, y, -x sin t + z cos t]."""
    t = math.radians(TURNED)
    x, y, z = point
    return [CASE_AT[0] + x * math.cos(t) + z * math.sin(t), CASE_AT[1] + y, CASE_AT[2] - x * math.sin(t) + z * math.cos(t)]


RING = [(50.0, 300.0, 0.0), (0.0, 350.0, 20.0), (-50.0, 300.0, 0.0)]       # in that PC's own case
PAGE = {'frame': 'words', 'spots': 'words',
        'this': {'keyboard': [[[-600.0, 30.0, 400.0]], [], [[-580.0, 30.0, 400.0]]],
                 'mousepad': [[[-900.0, 2.0, 300.0], [-900.0, 2.0, 400.0], [-900.0, 2.0, 500.0]]]},
        'cases': 'words', 'own': None,
        'slaves': [{'machine': '1', 'case': {'at': CASE_AT, 'turned': TURNED},
                    'devices': {'AB12-1': {'rings': [[moved(p) for p in RING]]}}}]}


class MakeTests(unittest.TestCase):
    def setUp(self):
        self.table = room.make(PAGE, FANS)

    def test_every_light_is_in_one_list_with_its_place(self):
        lights = self.table['lights']
        self.assertEqual([(l['pc'], l['device'], l['index']) for l in lights],
                         [('this', 'fan-7', 0), ('this', 'fan-7', 1), ('this', 'fan-7', 2), ('this', 'fan-7', 3),
                          ('this', 'keyboard', 0), ('this', 'keyboard', 1), ('this', 'keyboard', 2), ('this', 'mousepad', 0),
                          ('second', 'AB12-1', 0), ('second', 'AB12-1', 1), ('second', 'AB12-1', 2)])
        self.assertEqual(lights[0], {'pc': 'this', 'device': 'fan-7', 'index': 0, 'slot': 'buf', 'i': 0, 'at': [100.0, 200.0, 5.0]})
        self.assertEqual((lights[4]['slot'], lights[4]['i'], lights[4]['at']), ('kb', 0, [-600.0, 30.0, 400.0]))
        self.assertIsNone(lights[5]['at'], 'A key the page draws nowhere has no place')
        self.assertEqual(lights[8]['ring'], 0)
        self.assertEqual(self.table['cases'], {'second': {'at': CASE_AT, 'turned': TURNED}})
        self.assertIsNone(room.sound(self.table))

    def test_a_light_seen_in_several_places_keeps_them_all_and_stands_in_their_middle(self):
        pad = self.table['lights'][7]
        self.assertEqual(pad['at'], [-900.0, 2.0, 400.0])
        self.assertEqual(len(pad['spots']), 3)
        self.assertNotIn('spots', self.table['lights'][4], 'One place is the place itself')

    def test_a_pc_with_no_fans_and_none_beside_it_is_its_desk_alone(self):
        table = room.make({'this': PAGE['this'], 'own': None, 'slaves': []}, ())
        self.assertEqual({l['device'] for l in table['lights']}, {'keyboard', 'mousepad'})
        self.assertEqual(table['cases'], {})

    def test_what_is_not_a_table_is_said_in_words(self):
        good = self.table
        for broken, word in (
                ([], 'not a room table'), ({**good, 'version': 0}, 'not a room table'), ({**good, 'lights': {}}, 'no list of lights'),
                ({**good, 'lights': [{'pc': 'this', 'device': 'x', 'index': 0, 'at': [1.0, 2.0]}]}, 'a light is not one'),
                ({**good, 'lights': [{'pc': 'this', 'device': 'x', 'index': 0, 'at': [1.0, 2.0, float('nan')]}]}, 'a light is not one'),
                ({**good, 'lights': [{'pc': 'this', 'device': 'x', 'index': '0', 'at': None}]}, 'a light is not one'),
                ({**good, 'cases': {'second': {'at': [0.0, 0.0], 'turned': 0.0}}}, 'has no place')):
            self.assertIn(word, room.sound(broken) or '', broken)


class KeptTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.table = room.make(PAGE, FANS)

    def test_a_table_is_kept_in_the_pcs_folder_of_themes_and_read_back_whole(self):
        self.assertIsNone(room.read(self.folder), 'A PC that has made none has none')
        where = room.write(self.table, self.folder)
        self.assertEqual(where, self.folder / room.FILE)
        self.assertEqual(room.read(self.folder), self.table)
        self.assertEqual(json.loads(where.read_text()), self.table)

    def test_a_file_that_is_not_a_table_is_no_table_and_a_new_one_is_read_again(self):
        (self.folder / room.FILE).write_text('{"version": 1, "lights": 5')
        self.assertIsNone(room.read(self.folder))
        (self.folder / room.FILE).write_text(json.dumps({'version': 1, 'lights': [], 'cases': 3}))
        self.assertIsNone(room.read(self.folder))
        room.write(self.table, self.folder)
        self.assertEqual(len(room.read(self.folder)['lights']), 11)
        fewer = room.make({'this': {}, 'own': None, 'slaves': []}, FANS)
        room.write(fewer, self.folder)
        self.assertEqual(len(room.read(self.folder)['lights']), 4)

    def test_this_pcs_lights_come_by_where_a_scene_paints_them(self):
        slots = room.slots(self.table, FANS)
        self.assertEqual(slots['buf'], tuple(light.at for light in FANS))
        self.assertEqual(slots['kb'], ((-600.0, 30.0, 400.0), None, (-580.0, 30.0, 400.0)))
        self.assertEqual(slots['pad'], ((-900.0, 2.0, 400.0),))
        self.assertNotIn('stand', slots, 'A light the table does not have has no slot')

    def test_without_a_table_the_fans_are_there_and_nothing_else(self):
        self.assertEqual(room.slots({'version': 1, 'lights': [], 'cases': {}}, FANS), {'buf': tuple(light.at for light in FANS)})
        self.assertEqual(room.lights(self.table, 'second')[0]['device'], 'AB12-1')
        self.assertEqual(len(room.lights(self.table)), 11)

    def test_a_light_of_the_other_pcs_map_is_put_where_that_pc_stands(self):
        for own_place, in_room in zip(RING, PAGE['slaves'][0]['devices']['AB12-1']['rings'][0]):
            for a, b in zip(room.place(own_place, 'second', self.table), in_room):
                self.assertAlmostEqual(a, b, places=6)
        self.assertIsNone(room.place(None, 'second', self.table), 'A light with no place has none in the room')
        self.assertIsNone(room.place(RING[0], 'third', self.table), 'Nor has a light of a PC the table does not stand')


class DotsTests(unittest.TestCase):
    def setUp(self):
        self.table = room.make(PAGE, FANS)

    def test_a_painting_gives_each_light_its_colour_by_its_slot_and_the_other_pcs_by_its_ring(self):
        now = {'buf': [(10, 0, 0), (20, 0, 0), (30, 0, 0), (40, 0, 0)], 'kb': [(0, 1, 0), (0, 2, 0), (0, 3, 0)]}
        second = {('AB12-1', 0, 1): (0, 0, 9)}
        self.assertEqual(dots.colours(self.table, now, second),
                         [(10, 0, 0), (20, 0, 0), (30, 0, 0), (40, 0, 0), (0, 1, 0), (0, 2, 0), (0, 3, 0), None, None, (0, 0, 9), None])

    def test_every_light_is_a_dot_where_it_is_in_both_views(self):
        red, dim = (255, 0, 0), None
        colours = [red if light['device'] == 'mousepad' else dim for light in self.table['lights']]
        img = dots.picture(self.table, colours, 'a word')
        self.assertEqual(img.size, dots.SIZE)
        looking = dots.views([spot for light in self.table['lights'] for spot in dots.spots_of(light)])
        side = dots.SIZE[1]
        for k, name in enumerate(('corner', 'above')):
            for spot in self.table['lights'][7]['spots']:           # the pad's edge: a dot at each of its three places
                x, y, _ = looking[name](spot)
                self.assertTrue(0.0 < x < 1.0 and 0.0 < y < 1.0, 'Every point is inside its view')
                self.assertEqual(img.getpixel((round(k * side + x * side), round(y * side))), red, (name, spot))
        lit = sum(1 for pixel in img.getdata() if pixel == red)
        self.assertGreater(lit, 6 * 10)
        self.assertLess(lit, 6 * 400, 'Dots, and nothing drawn between them')

    def test_a_light_with_no_place_is_drawn_nowhere_and_a_film_has_every_moment(self):
        self.assertEqual(dots.spots_of(self.table['lights'][5]), [])
        self.assertEqual(len(dots.spots_of(self.table['lights'][7])), 3)
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        dots.moving(self.table, [0.0, 0.5, 1.0], folder / 'dots.webp',
                    lambda s: [(255 * s, 40, 40)] * len(self.table['lights']))
        from PIL import Image
        with Image.open(folder / 'dots.webp') as film:
            self.assertEqual(getattr(film, 'n_frames', 1), 3)

    def test_the_bare_table_reads_by_device(self):
        colours, tint = dots.tints(self.table)
        self.assertEqual(len(colours), len(self.table['lights']))
        self.assertEqual(set(tint), {'this: fans', 'this: keyboard', 'this: mousepad', 'second: fans'})
        self.assertEqual(len({tuple(round(c) for c in colour) for colour in tint.values()}), 4, 'Each its own colour')


if __name__ == '__main__':
    unittest.main()

"""The room table (orchestratorgb/themes/room.py): every light of a desk as a point in one
frame, and every screen as a surface in it, made of the map's own pieces, kept as a PC's
own and read by whoever paints by place. And the room as bare points (tools/dots.py):
every light a dot where it is, every screen the line round its picture. On a made-up
desk: a fan of four lights, a keyboard of three keys of which one is not drawn, a mouse
pad whose one light runs along an edge, and another PC of one ring stood turned on the
desk; and, where a test asks for them, a monitor bent on a round, a deck's glass with its
keys' pictures drawn up on their cushions, and a round screen on the other PC's cooler."""
from collections import namedtuple
import json
import math
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from orchestratorgb.devices.deck import panel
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


# The screens, as the map has them (tools/twin.py, SCREENS). The monitor's picture is 600 mm along a round of 1000 mm and
# 300 mm high, a point every 50 mm, facing +x with its left at +z. The deck's glass lies flat, its one picture a tenth of a
# millimetre a pixel, its top toward -x and its left at +z: the screen is drawn on it, each key's picture 5 mm above it.
BEND, WIDE, STEPS = 1000.0, 600.0, 12


def on_monitor(s, y):
    """The monitor's point `s` mm along its curve from the middle (toward its right) at height y."""
    return [-950.0 + BEND * (1.0 - math.cos(s / BEND)), y, 800.0 - BEND * math.sin(s / BEND)]


def on_glass(x, y, lift=0.0):
    """The deck's point at pixel (x, y) of its one picture, `lift` mm above the glass."""
    return [-700.0 + 0.1 * y, 30.0 + lift, 660.0 - 0.1 * x]


def window(box, lift=0.0, spread=1.0):
    """A part of the deck's glass as the page draws it: over its box of the picture, `lift` mm
    above the glass, and `spread` times as wide and as high about its middle (a key's picture
    is drawn over its whole cushion, which is wider than its window)."""
    left, top, right, bottom = box
    mid_x, mid_y, half_x, half_y = (left + right) / 2, (top + bottom) / 2, spread * (right - left) / 2, spread * (bottom - top) / 2
    left, top, right, bottom = mid_x - half_x, mid_y - half_y, mid_x + half_x, mid_y + half_y
    return {'grid': [[on_glass(left, top, lift), on_glass(right, top, lift)], [on_glass(left, bottom, lift), on_glass(right, bottom, lift)]],
            'round': False, 'pixels': None}


MONITOR = {'grid': [[on_monitor(-WIDE / 2 + WIDE * i / STEPS, y) for i in range(STEPS + 1)] for y in (500.0, 200.0)],
           'round': False, 'pixels': [1200, 600]}
COOLER = {'grid': [[[-1000.0, 420.0, 1700.0], [-1000.0, 420.0, 1650.0]], [[-1000.0, 370.0, 1700.0], [-1000.0, 370.0, 1650.0]]],
          'round': True, 'pixels': [480, 480]}
SCREENS = {'what': 'words', 'this': {'monitor': MONITOR, 'deck-screen': window(panel.SCREEN),
                                     **{f'deck-key-{key}': window(panel.key_box(key), 5.0, 1.22) for key in range(12)}},
           'second': {'cooler': COOLER}}
GLASSY = {**PAGE, 'screens': SCREENS}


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


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.table = room.make(GLASSY, FANS)
        self.mine = room.screens(self.table)

    def near(self, a, b, within=0.06):
        self.assertEqual(len(a), len(b))
        for p, q in zip(a, b):
            self.assertAlmostEqual(p, q, delta=within, msg=(a, b))

    def test_every_screen_is_in_the_table_as_a_surface_in_the_room_s_frame(self):
        self.assertEqual([(s['pc'], s['name'], s['shape'], s['pixels']) for s in self.table['screens']],
                         [('this', 'monitor', 'rect', [1200, 600]), ('this', 'deck', 'rect', [panel.W, panel.H]),
                          ('second', 'cooler', 'round', [480, 480])])
        self.assertIsNone(room.sound(self.table))
        self.assertEqual(self.table['screens'][0]['grid'], [[[round(v, 1) for v in p] for p in row] for row in MONITOR['grid']])
        self.assertEqual(sorted(self.mine), ['deck', 'monitor'])
        self.assertEqual(list(room.screens(self.table, 'second')), ['cooler'])
        self.assertEqual(room.screens(self.table, 'second')['cooler'].shape, 'round')
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        room.write(self.table, folder)
        self.assertEqual(room.read(folder)['screens'], self.table['screens'], 'Kept and read back whole')

    def test_a_table_made_before_the_screens_has_none_and_is_still_a_table(self):
        old = {key: value for key, value in self.table.items() if key != 'screens'}
        self.assertIsNone(room.sound(old))
        self.assertEqual(room.screens(old), {})
        self.assertEqual(room.make(PAGE, FANS)['screens'], [], 'A map that names no screen gives none')
        self.assertEqual(room.make({**PAGE, 'screens': {'what': 'words', 'this': {}, 'second': {}}}, FANS)['screens'], [])

    def test_a_point_of_the_picture_is_where_the_grid_puts_it(self):
        monitor = self.mine['monitor']
        self.assertEqual(monitor.pixels, (1200, 600))
        for (u, v), (j, i) in (((0, 0), (0, 0)), ((1, 0), (0, -1)), ((0, 1), (1, 0)), ((1, 1), (1, -1))):
            self.near(monitor.at(u, v), MONITOR['grid'][j][i])                  # its corners: left to right, top to bottom
        self.near(monitor.at(0.5, 0.5), on_monitor(0.0, 350.0))
        self.near(monitor.at(0.25, 0.0), on_monitor(-WIDE / 4, 500.0))         # a point of the grid itself
        self.near(monitor.at(0.3, 0.4), on_monitor(-WIDE / 2 + 0.3 * WIDE, 380.0), within=0.4)     # between two: straight, the curve's sag off
        # past an edge the surface goes on straight, along its last step
        a, b, c = monitor.at(1.0, 0.0), monitor.at(1.0 - 1.0 / STEPS, 0.0), monitor.at(1.0 + 1.0 / STEPS, 0.0)
        self.near(c, [2 * p - q for p, q in zip(a, b)])
        self.near(monitor.at(0.5, 1.5), on_monitor(0.0, 50.0))

    def test_a_grid_of_many_rows_and_a_skewed_one_are_read_as_they_are(self):
        # three rows of three, its middle row pushed 10 mm toward +x: a point between rows is on the bent surface
        bowed = room.Screen({'name': 'x', 'pc': 'this', 'grid': [[[0.0, 200.0, 0.0], [0.0, 200.0, -50.0], [0.0, 200.0, -100.0]],
                                                                 [[10.0, 100.0, 0.0], [10.0, 100.0, -50.0], [10.0, 100.0, -100.0]],
                                                                 [[0.0, 0.0, 0.0], [0.0, 0.0, -50.0], [0.0, 0.0, -100.0]]]})
        self.near(bowed.at(0.5, 0.5), (10.0, 100.0, -50.0))
        self.near(bowed.at(0.25, 0.25), (5.0, 150.0, -25.0))
        self.near(bowed.at(1.0, 0.75), (5.0, 50.0, -100.0))                  # the lower rows are read too
        self.near(bowed.at(0.0, 1.0), (0.0, 0.0, 0.0))
        self.near(bowed.size, (100.0, 2 * math.hypot(10.0, 100.0)))
        edge = dots.edge_of({'grid': [list(map(list, row)) for row in bowed.grid]})
        self.assertEqual(len(edge), 9)                                       # round all eight outer points, and closed
        self.assertIn([10.0, 100.0, -100.0], edge)                           # down its right side
        self.assertIn([10.0, 100.0, 0.0], edge)                              # and up its left
        self.assertNotIn([10.0, 100.0, -50.0], edge)                         # never through its middle
        # a picture whose sides lean: its up is square to its right, not along its leaning side
        leaning = room.Screen({'name': 'x', 'pc': 'this', 'grid': [[[0.0, 100.0, 30.0], [0.0, 100.0, -70.0]], [[0.0, 0.0, 0.0], [0.0, 0.0, -100.0]]]})
        self.near(leaning.right, (0.0, 0.0, -1.0), within=1e-9)
        self.near(leaning.up, (0.0, 1.0, 0.0), within=1e-9)
        self.assertAlmostEqual(sum(a * b for a, b in zip(leaning.up, leaning.right)), 0.0, places=12)
        self.near(leaning.out, (1.0, 0.0, 0.0), within=1e-9)

    def test_the_bend_is_the_round_through_three_points_of_the_top_row_and_a_flat_one_has_none(self):
        def arc(columns, bend=1500.0, wide=900.0):
            return room.Screen({'name': 'x', 'pc': 'this', 'grid': [
                [[round(bend * (1.0 - math.cos(s / bend)), 1), y, round(-bend * math.sin(s / bend), 1)]
                 for s in (-wide / 2 + wide * i / (columns - 1) for i in range(columns))] for y in (300.0, 0.0)]})
        for columns in (3, 4, 5, 6, 12, 49):                                 # an even count has no middle point: any three on the round do
            self.assertAlmostEqual(arc(columns).radius, 1500.0, delta=4.0, msg=columns)
        self.assertAlmostEqual(arc(25, bend=4000.0, wide=800.0).radius, 4000.0, delta=40.0)
        flat = [[[0.0, 300.0, -37.5 * i] for i in range(25)], [[0.0, 0.0, -37.5 * i] for i in range(25)]]
        self.assertEqual(room.Screen({'name': 'x', 'pc': 'this', 'grid': flat}).radius, 0.0)
        flat[0][12][0] = 0.1                                                 # a tenth off its line, as a table's rounding may leave it
        self.assertEqual(room.Screen({'name': 'x', 'pc': 'this', 'grid': flat}).radius, 0.0)
        self.assertEqual(room.Screen({'name': 'x', 'pc': 'this', 'grid': [[[0.0, 1.0, 0.0], [0.0, 1.0, 0.0]], [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]]}).radius, 0.0)

    def test_a_screen_says_its_size_its_ways_and_its_bend(self):
        monitor, deck, cooler = self.mine['monitor'], self.mine['deck'], room.screens(self.table, 'second')['cooler']
        self.near(monitor.size, (WIDE, 300.0), within=0.3)
        self.near(monitor.middle, on_monitor(0.0, 350.0))
        self.near(monitor.right, (0.0, 0.0, -1.0), within=1e-6)
        self.near(monitor.up, (0.0, 1.0, 0.0), within=1e-6)
        self.near(monitor.out, (1.0, 0.0, 0.0), within=1e-6)                  # it faces whoever looks at it
        self.assertAlmostEqual(monitor.radius, BEND, delta=2.0)
        self.assertEqual((deck.radius, cooler.radius), (0.0, 0.0))
        self.near(cooler.size, (50.0, 50.0))
        self.near(cooler.out, (1.0, 0.0, 0.0), within=1e-6)
        self.near(deck.out, (0.0, 1.0, 0.0), within=0.05)                     # the glass looks up

    def test_every_pixel_of_a_picture_has_its_place(self):
        cooler = room.screens(self.table, 'second')['cooler']
        rows = cooler.raster(2, 4)
        self.assertEqual((len(rows), len(rows[0])), (4, 2))
        self.near(rows[0][0], (-1000.0, 420.0 - 50.0 / 8, 1700.0 - 12.5))      # the middle of the first pixel, not its corner
        self.near(rows[3][1], (-1000.0, 370.0 + 50.0 / 8, 1650.0 + 12.5))
        self.near(self.mine['monitor'].raster(3, 1)[0][1], on_monitor(0.0, 350.0))

    def test_the_decks_glass_is_one_sheet_with_a_window_for_each_part_that_is_seen(self):
        deck, entry = self.mine['deck'], self.table['screens'][1]
        self.assertEqual(deck.pixels, (panel.W, panel.H))
        self.assertEqual(list(deck.windows), ['screen', *(f'key-{key}' for key in range(12))])
        self.assertEqual(deck.windows['screen'].box, tuple(panel.SCREEN))
        self.assertEqual(deck.windows['key-7'].box, panel.key_box(7))
        self.assertIsNone(deck.box)
        self.assertEqual(self.mine['monitor'].windows, {})
        # each window where the page draws it: the screen on the glass, a key's picture 5 mm up and spread over its cushion
        self.near(deck.windows['screen'].at(0.0, 0.0), on_glass(0, 0))
        left, top, right, bottom = panel.key_box(7)
        self.near(deck.windows['key-7'].middle, on_glass((left + right) / 2, (top + bottom) / 2, 5.0))
        self.near(deck.windows['key-7'].size, (1.22 * 16.0, 1.22 * 16.0), within=0.11)
        self.assertEqual(deck.windows['key-7'].windows, {}, 'A window has no windows of its own')
        # the sheet: the picture's own pixels across and along the glass exactly (the keys' spread pictures do not widen
        # it: of a key only its middle is fitted), and between the two heights
        for x, y in ((0, 0), (panel.W, 0), (0, panel.H), (panel.W, panel.H), (360, 640), ((left + right) / 2, (top + bottom) / 2)):
            there, flat = deck.at(x / panel.W, y / panel.H), on_glass(x, y)
            self.near((there[0], there[2]), (flat[0], flat[2]), within=0.11)
            self.assertTrue(30.0 - entry['off'] <= there[1] <= 35.0 + entry['off'], there)
        self.near(deck.size, (0.1 * panel.W, 0.1 * panel.H), within=0.2)     # (it leans up toward the keys' cushions: a hair longer)
        self.assertTrue(0.5 < entry['off'] <= 5.0, entry['off'])                # how far the worst fitted point is from it:
        fitted = [((0, 0), on_glass(0, 0)), ((panel.W, panel.SCREEN[3]), on_glass(panel.W, panel.SCREEN[3]))]       # the screen's corners,
        for key in range(12):                                                   # and each key's middle, up on its cushion
            left, top, right, bottom = panel.key_box(key)
            fitted.append((((left + right) / 2, (top + bottom) / 2), on_glass((left + right) / 2, (top + bottom) / 2, 5.0)))
        worst = max(math.dist(deck.at(x / panel.W, y / panel.H), point) for (x, y), point in fitted)
        self.assertAlmostEqual(worst, entry['off'], delta=0.15)

    def test_a_deck_of_which_only_some_parts_are_drawn_is_fitted_to_those(self):
        only = {'what': 'words', 'this': {'deck-screen': window(panel.SCREEN)}, 'second': {}}
        (deck,) = room.make({**PAGE, 'screens': only}, FANS)['screens']
        self.assertEqual([w['part'] for w in deck['windows']], ['screen'])
        self.assertEqual(deck['off'], 0.0)
        self.near(room.Screen(deck).at(1.0, 1.0), on_glass(panel.W, panel.H), within=0.11)
        self.assertIsNone(room.deck_glass({}, {'screen': panel.SCREEN}, (panel.W, panel.H)), 'No part drawn: no sheet')
        line = {'deck-screen': {'grid': [[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]], [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]]}}
        flat = room.deck_glass(line, {'screen': (0, 0, 10, 0)}, (10, 10))
        self.assertIsNone(flat, 'Corners that say no sheet (all on one line of the picture) give none')

    def test_what_is_not_a_screen_is_said_in_words(self):
        good = self.table
        monitor, deck = good['screens'][0], good['screens'][1]
        for broken, word in (
                ({**good, 'screens': {}}, 'not a list'),
                ({**good, 'screens': [{**monitor, 'grid': monitor['grid'][:1]}]}, 'a screen is not one'),
                ({**good, 'screens': [{**monitor, 'grid': [monitor['grid'][0], monitor['grid'][1][:3]]}]}, 'a screen is not one'),
                ({**good, 'screens': [{**monitor, 'grid': [[[1.0, 2.0], [3.0, 4.0, 5.0]], [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]]}]}, 'a screen is not one'),
                ({**good, 'screens': [{**monitor, 'shape': 'oval'}]}, 'a screen is not one'),
                ({**good, 'screens': [{**monitor, 'pixels': [1200, 0]}]}, 'a screen is not one'),
                ({**good, 'screens': [{k: v for k, v in monitor.items() if k != 'name'}]}, 'a screen is not one'),
                ({**good, 'screens': [{**deck, 'windows': [{'part': 'screen', 'grid': deck['windows'][0]['grid']}]}]}, 'a window of the screen deck'),
                ({**good, 'screens': [{**deck, 'windows': [{**deck['windows'][0], 'box': [0, 0, 0, 384]}]}]}, 'a window of the screen deck'),
                ({**good, 'screens': [{**deck, 'windows': [5]}]}, 'a window of the screen deck'),
                ({**good, 'screens': [{k: v for k, v in monitor.items() if k != 'pc'}]}, 'a screen is not one'),
                ({**good, 'screens': [{**monitor, 'grid': [[[1.0, 2.0, 10 ** 400], [3.0, 4.0, 5.0]], [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]]}]}, 'a screen is not one'),
                ({**good, 'screens': [{**deck, 'windows': {}}]}, 'a screen is not one'),
                ({**good, 'screens': [{**deck, 'windows': [{k: v for k, v in deck['windows'][0].items() if k != 'part'}]}]}, 'a window of the screen deck'),
                ({**good, 'screens': [{**deck, 'windows': [{**deck['windows'][0], 'grid': deck['windows'][0]['grid'][:1]}]}]}, 'a window of the screen deck'),
                ({**good, 'screens': [{**deck, 'windows': [{k: v for k, v in deck['windows'][0].items() if k != 'grid'}]}]}, 'a window of the screen deck'),
                ({**good, 'lights': [{'pc': 'this', 'device': 'x', 'index': 0, 'at': [1.0, 2.0, 10 ** 400]}]}, 'a light is not one')):
            self.assertIn(word, room.sound(broken) or '', broken)
        # a window that carries windows of its own is passed over, never read
        odd = {**good, 'screens': [{**deck, 'windows': [{**deck['windows'][0], 'windows': [5]}]}]}
        self.assertIsNone(room.sound(odd))
        self.assertEqual(room.screens(odd)['deck'].windows['screen'].windows, {})
        # a screen the page names that this file has no word for is kept by its name
        more = room.make({**PAGE, 'screens': {'what': 'words', 'this': {'monitor': MONITOR, 'panel': COOLER}, 'second': {}}}, FANS)['screens']
        self.assertEqual([(one['pc'], one['name'], one['shape']) for one in more], [('this', 'monitor', 'rect'), ('this', 'panel', 'round')])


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
        looking = dots.views(dots.points_of(self.table))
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

    def test_a_screen_is_the_line_round_its_picture(self):
        table = room.make(GLASSY, FANS)
        monitor, deck, cooler = table['screens']
        edge = dots.edge_of(monitor)
        self.assertEqual(edge[0], edge[-1], 'A closed line')
        self.assertEqual(len(edge), 2 * (STEPS + 1) + 1)
        for point in monitor['grid'][0] + monitor['grid'][1]:
            self.assertIn(point, edge, 'Along its curve, top and bottom')
        self.assertEqual(dots.edge_of(deck), [deck['grid'][0][0], deck['grid'][0][1], deck['grid'][1][1], deck['grid'][1][0], deck['grid'][0][0]])
        ring = dots.edge_of(cooler)
        self.assertEqual(len(ring), dots.ROUND + 1)
        for point in ring:                                          # the disc inside its square, not the square
            self.assertAlmostEqual(math.dist(point, (-1000.0, 395.0, 1675.0)), 25.0, places=6)
        # the pictures are fitted to the screens too, and each line is drawn in both views
        points = dots.points_of(table)
        self.assertEqual(len(points), 4 + 2 + 3 + 3 + len(edge) + 5 + len(ring))
        looking, side = dots.views(points), dots.SIZE[1]
        img = dots.picture(table, [None] * len(table['lights']), names=True)
        bare = dots.picture({**table, 'screens': []}, [None] * len(table['lights']), looking=looking)
        for k, name in enumerate(('corner', 'above')):
            for point in (monitor['grid'][0][0], monitor['grid'][1][-1], cooler['grid'][0][0]):
                x, y, _ = looking[name](point)
                self.assertTrue(0.0 < x < 1.0 and 0.0 < y < 1.0, 'Every screen is inside its view')
            x, y, _ = looking[name](monitor['grid'][0][STEPS // 2])
            self.assertEqual(img.getpixel((round(k * side + x * side), round(y * side))), dots.GLASS, name)
            self.assertNotEqual(bare.getpixel((round(k * side + x * side), round(y * side))), dots.GLASS, name)
        self.assertEqual(dots.points_of(self.table), [spot for light in self.table['lights'] for spot in dots.spots_of(light)],
                         'A table with no screens is fitted to its lights alone')
        # another PC's screen is named with its PC, this PC's by its name alone; and a film is fitted to the screens too
        from PIL import Image, ImageDraw
        seen = []
        with mock.patch.object(ImageDraw.ImageDraw, 'text', lambda self, at, words, **how: seen.append(words)):
            dots.picture(table, [None] * len(table['lights']), names=True)
        self.assertEqual([words for words in seen if 'above' not in words and 'corner' not in words][:3], ['monitor', 'deck', 'second: cooler'])
        fitted = []
        with mock.patch.object(dots, 'views', side_effect=lambda points: fitted.append(len(points)) or looking):
            folder = Path(tempfile.mkdtemp())
            self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
            dots.moving(table, [0.0], folder / 'dots.webp', lambda s: [None] * len(table['lights']))
        self.assertEqual(fitted, [len(points)])

    def test_what_a_screen_shows_stands_on_it_as_smaller_dots(self):
        from PIL import Image
        table = room.make(GLASSY, FANS)
        monitor, cooler = room.screens(table)['monitor'], room.screens(table, 'second')['cooler']
        self.assertEqual(dots.grid_of(monitor), (dots.ACROSS, 32))              # 600 x 300 mm: in the picture's own shape
        self.assertEqual(dots.grid_of(cooler), (dots.ACROSS, dots.ACROSS))
        tall = room.Screen({'name': 'deck', 'pc': 'this', 'grid': [[[0.0, 0.0, 0.0], [0.0, 0.0, 50.0]], [[100.0, 0.0, 0.0], [100.0, 0.0, 50.0]]]})
        self.assertEqual(dots.grid_of(tall), (32, dots.ACROSS))
        # a picture red on its left half and blue on its right: each dot its part's colour, at the middle of that part
        img = Image.new('RGB', (40, 20), (255, 0, 0))
        img.paste((0, 0, 255), (20, 0, 40, 20))
        got = dots.sampled(monitor, img, 4, 2)
        self.assertEqual([colour for _, colour in got], [(255, 0, 0), (255, 0, 0), (0, 0, 255), (0, 0, 255)] * 2)
        for (place, _), (u, v) in zip(got, [((i + 0.5) / 4, (j + 0.5) / 2) for j in range(2) for i in range(4)]):
            self.assertEqual(place, monitor.at(u, v))
        mixed = dots.sampled(monitor, img, 1, 1)
        self.assertEqual(mixed, [(monitor.at(0.5, 0.5), (128, 0, 128))], 'A dot is the mean of its part')
        # a round screen keeps the dots inside its disc
        ring = dots.sampled(cooler, Image.new('RGB', (8, 8), (9, 9, 9)), 8, 8)
        self.assertEqual(len(ring), 52)
        self.assertTrue(all(math.dist(place, (-1000.0, 395.0, 1675.0)) <= 25.0 for place, _ in ring))
        # drawn: a dot where it is, smaller than a light's, and a film takes them moment by moment
        looking, side, green = dots.views(dots.points_of(table)), dots.SIZE[1], (0, 255, 0)
        img = dots.picture(table, [None] * len(table['lights']), looking=looking, glass=[(monitor.at(0.5, 0.5), green)])
        lit = sum(1 for pixel in img.getdata() if pixel == green)
        one_light = [None] * len(table['lights'])
        one_light[0] = green
        as_light = sum(1 for pixel in dots.picture({**table, 'screens': []}, one_light, looking=looking).getdata() if pixel == green)
        self.assertTrue(0 < lit < as_light, (lit, as_light))
        for k, name in enumerate(('corner', 'above')):
            x, y, _ = looking[name](monitor.at(0.5, 0.5))
            self.assertEqual(img.getpixel((round(k * side + x * side), round(y * side))), green, name)
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        asked = []
        dots.moving(table, [0.0, 0.5], folder / 'dots.webp', lambda s: [None] * len(table['lights']),
                    glass_at=lambda s: asked.append(s) or [(monitor.at(0.5, 0.5), green)])
        self.assertEqual(asked, [0.0, 0.5])

    def test_the_bare_table_reads_by_device(self):
        colours, tint = dots.tints(self.table)
        self.assertEqual(len(colours), len(self.table['lights']))
        self.assertEqual(set(tint), {'this: fans', 'this: keyboard', 'this: mousepad', 'second: fans'})
        self.assertEqual(len({tuple(round(c) for c in colour) for colour in tint.values()}), 4, 'Each its own colour')


if __name__ == '__main__':
    unittest.main()

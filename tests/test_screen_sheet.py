"""A slave's cooler screen on the 3D page: which frame it shows is picked here as the slave
picks it (rig.screen_frame, follow.Following.shown), and the pictures go to the page small,
a sheet a theme (screen_sheet.py, fan_map.py's two events). Made-up pictures in a made-up
folder; no device, no network."""
import base64
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock

from PIL import Image

from ledlab import coolerscreen, follow, rig, screen_sheet
from ledlab.fan_map import Server, standing_of


def jpeg(colour):
    out = io.BytesIO()
    Image.new('RGB', (coolerscreen.SIZE, coolerscreen.SIZE), colour).save(out, 'JPEG', quality=90)
    return out.getvalue()


def greys(count):
    """`count` frames, each one flat grey of its own."""
    return [(shade, shade, shade) for shade in (round(20 + 215 * n / max(1, count - 1)) for n in range(count))]


def folder_of(root, theme, colours, rate=10, still=None):
    """A theme's folder as the designers leave it: the frames, loop.json, and maybe a still."""
    where = Path(root) / theme
    where.mkdir()
    for number, colour in enumerate(colours):
        (where / f'{number:03d}.jpg').write_bytes(jpeg(colour))
    (where / 'loop.json').write_text(json.dumps({'frames_a_second': rate}))
    if still is not None:
        (Path(root) / f'{theme}.jpg').write_bytes(jpeg(still))


def cell_colour(sheet, number):
    """The colour in the middle of a sheet's cell."""
    picture = Image.open(io.BytesIO(base64.b64decode(sheet['picture'].split(',', 1)[1])))
    cell = sheet['cell']
    return picture.getpixel((number % sheet['columns'] * cell + cell // 2, number // sheet['columns'] * cell + cell // 2))


class PickedFrameTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(rig._SCREENS, clear=True))

    def test_a_theme_without_a_picker_is_the_plain_loop(self):
        with mock.patch.object(rig.importlib, 'import_module', side_effect=ImportError('no such file')) as load:
            self.assertEqual([rig.screen_frame('ember', t, None, 120, 12) for t in (0.0, 0.09, 1.0, 10.0, 27_451_590.5)],
                             [0, 1, 12, 0, int(27_451_590.5 * 12) % 120])
            self.assertEqual(load.call_count, 1)                    # looked for once, not on every frame
            self.assertEqual(load.call_args[0][0], 'ledlab.rig_ember_screen')

    def test_a_themes_own_pick_is_taken_and_a_faulty_one_is_the_plain_loop(self):
        asked = []

        def pick(t, chosen, count, rate):
            asked.append((t, chosen, count, rate))
            return 7
        with mock.patch.dict(rig._SCREENS, {'ember': pick}):
            self.assertEqual(rig.screen_frame('ember', 100.25, 90.0, 120, 12), 7)
            self.assertEqual(asked, [(100.25, 90.0, 120, 12)])
        plain = int(100.25 * 12) % 120
        for wrong in (120, -1, 7.0, '7', None, True):
            with mock.patch.dict(rig._SCREENS, {'ember': lambda t, chosen, count, rate, wrong=wrong: wrong}):
                self.assertEqual(rig.screen_frame('ember', 100.25, 90.0, 120, 12), plain, repr(wrong))

        def fails(t, chosen, count, rate):
            raise ZeroDivisionError
        with mock.patch.dict(rig._SCREENS, {'ember': fails}):
            self.assertEqual(rig.screen_frame('ember', 100.25, 90.0, 120, 12), plain)

    def test_no_file_is_ever_loaded_by_a_name_that_is_not_a_theme(self):
        with mock.patch.object(rig.importlib, 'import_module') as load:
            for name in ('aurora', '../keeper', 'os', '', None):
                self.assertIsNone(rig.screen_picker(name))
                self.assertEqual(rig.screen_frame(name, 2.0, None, 10, 5), 0)
            load.assert_not_called()

    def test_a_file_that_does_not_load_or_has_no_such_function_is_the_plain_loop(self):
        for trouble in (SyntaxError('bad'), AttributeError('no screen_frame'), RuntimeError('anything')):
            with mock.patch.dict(rig._SCREENS, clear=True), mock.patch.object(rig.importlib, 'import_module', side_effect=trouble):
                self.assertIsNone(rig.screen_picker('beads'))
        with mock.patch.dict(rig._SCREENS, clear=True), mock.patch.object(rig.importlib, 'import_module', return_value=mock.Mock(screen_frame='not a function')):
            self.assertIsNone(rig.screen_picker('beads'))

    def test_what_shows_is_the_theme_before_until_the_change_is_half_turned_with_when_it_was_chosen(self):
        slave = follow.Following()
        self.assertEqual(slave.shown(5.0), (None, None))
        before = {'theme': 'beads', 'theme_at': 40.0, 'brightness': 0.5, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        slave.take(before, 900.0)
        self.assertEqual(slave.shown(950.0), ('beads', 40.0))
        slave.take(dict(before, theme='ember', theme_at=1000.0), 1000.0)
        cut = 1000.0 + follow.ROLL + follow.FADE / 2
        self.assertEqual(slave.shown(cut - 0.01), ('beads', 40.0))
        self.assertEqual(slave.shown(cut), ('ember', 1000.0))
        self.assertEqual([slave.showing(cut - 0.01), slave.showing(cut)], ['beads', 'ember'])
        # The theme that shows chosen again: no cut, and its choosing time moves at the moment one would
        # be, not when the beat arrives, so a picture that begins with its theme begins once and cleanly.
        slave.take(dict(before, theme='ember', theme_at=1100.0), 1100.2)
        again = 1100.0 + follow.ROLL + follow.FADE / 2
        self.assertEqual([slave.shown(1100.3), slave.shown(again - 0.01), slave.shown(again)],
                         [('ember', 1000.0), ('ember', 1000.0), ('ember', 1100.0)])
        # Another theme taken back before it began to show: it never shows, and the same holds.
        slave.take(dict(before, theme='firefly', theme_at=1200.0), 1200.1)
        slave.take(dict(before, theme='ember', theme_at=1200.3), 1200.4)
        back = 1200.3 + follow.ROLL + follow.FADE / 2
        self.assertEqual([slave.shown(1200.5), slave.shown(back - 0.01), slave.shown(back)],
                         [('ember', 1100.0), ('ember', 1100.0), ('ember', 1200.3)])


class SheetTests(unittest.TestCase):
    def setUp(self):
        self.root = self.enterContext(tempfile.TemporaryDirectory())

    def test_a_loops_frames_lie_on_one_sheet_in_rows_first_frame_top_left(self):
        colours = greys(10)
        folder_of(self.root, 'ember', colours, rate=12)
        sheet = screen_sheet.sheet('ember', self.root)
        self.assertEqual({key: sheet[key] for key in ('theme', 'rate', 'count', 'every', 'cell', 'columns', 'rows')},
                         {'theme': 'ember', 'rate': 12, 'count': 10, 'every': 1, 'cell': screen_sheet.CELL, 'columns': 4, 'rows': 3})
        self.assertRegex(sheet['key'], '^[0-9a-f]{8}$')
        self.assertTrue(sheet['picture'].startswith('data:image/jpeg;base64,'))
        picture = Image.open(io.BytesIO(base64.b64decode(sheet['picture'].split(',', 1)[1])))
        self.assertEqual((picture.format, picture.size), ('JPEG', (4 * screen_sheet.CELL, 3 * screen_sheet.CELL)))
        for number, colour in enumerate(colours):
            got = cell_colour(sheet, number)
            self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(got, colour)), (number, got, colour))

    def test_a_long_loop_keeps_every_frame_and_makes_them_smaller(self):
        """A theme that picks its own frames jumps between clips, so no frame may be left
        out: frame n is cell n, whatever the count. A sheet that would be too large has
        smaller pictures instead."""
        colours = greys(10)
        folder_of(self.root, 'beads', colours)
        sheet = screen_sheet.sheet('beads', self.root, side=200)        # four columns in 200 dots: 50 a frame
        self.assertEqual((sheet['count'], sheet['every'], sheet['cell'], sheet['columns'], sheet['rows']), (10, 1, 50, 4, 3))
        picture = Image.open(io.BytesIO(base64.b64decode(sheet['picture'].split(',', 1)[1])))
        self.assertEqual(picture.size, (200, 150))
        for frame, colour in enumerate(colours):
            self.assertTrue(all(abs(a - b) <= 4 for a, b in zip(cell_colour(sheet, frame), colour)), frame)
        whole = screen_sheet.sheet('beads', self.root)
        self.assertEqual((whole['every'], whole['cell']), (1, screen_sheet.CELL))
        self.assertNotEqual(whole['key'], sheet['key'])
        # The longest loop a theme may have still fits a sheet of SIDE dots, every frame on it.
        columns = -(-coolerscreen.LOOP_MOST ** 0.5 // 1)
        self.assertEqual((columns, screen_sheet.SIDE // columns), (25, 61))

    def test_a_theme_with_a_still_only_is_one_picture_and_a_theme_with_nothing_is_none(self):
        (Path(self.root) / 'firefly.jpg').write_bytes(jpeg((10, 20, 200)))
        sheet = screen_sheet.sheet('firefly', self.root)
        self.assertEqual((sheet['count'], sheet['rate'], sheet['every'], sheet['columns'], sheet['rows']), (1, 1, 1, 1, 1))
        self.assertTrue(all(abs(a - b) <= 6 for a, b in zip(cell_colour(sheet, 0), (10, 20, 200))))
        self.assertIsNone(screen_sheet.sheet('aurora', self.root))
        self.assertIsNone(screen_sheet.sheet('../firefly', self.root))
        self.assertEqual(screen_sheet.themes(self.root), ['firefly'])
        self.assertEqual(screen_sheet.themes(Path(self.root) / 'nowhere'), [])

    def test_a_folder_that_is_not_whole_falls_back_to_the_still_as_the_real_screen_does(self):
        folder_of(self.root, 'ember', greys(5), still=(200, 30, 10))
        (Path(self.root) / 'ember' / '002.jpg').unlink()
        sheet = screen_sheet.sheet('ember', self.root)
        self.assertEqual(sheet['count'], 1)
        self.assertEqual([one['theme'] for one in screen_sheet.sheets(self.root)['themes']], ['ember'])

    def test_the_key_names_these_very_pictures(self):
        folder_of(self.root, 'ember', greys(6))
        first = screen_sheet.sheet('ember', self.root)
        self.assertEqual(first['key'], screen_sheet.sheet('ember', self.root)['key'])
        before = screen_sheet.stamp(self.root)
        (Path(self.root) / 'ember' / '004.jpg').write_bytes(jpeg((255, 0, 0)))
        self.assertNotEqual(screen_sheet.sheet('ember', self.root)['key'], first['key'])
        (Path(self.root) / 'ember' / '006.jpg').write_bytes(jpeg((0, 0, 255)))
        self.assertNotEqual(screen_sheet.stamp(self.root), before)          # one more frame: the folder itself changed

    def test_the_sheets_are_made_off_the_asking_thread_once_and_again_when_the_pictures_change(self):
        folder_of(self.root, 'ember', greys(4))
        made, ready = [], threading.Event()
        held = screen_sheet.Sheets(self.root, made=lambda value: (made.append(value), ready.set()))
        self.assertEqual(held.read(), screen_sheet.NO_PICTURES)            # at once, before any are made
        self.assertIsNone(held.facts('ember'))
        self.assertTrue(ready.wait(10))
        value = held.read()
        self.assertIs(value, made[0])
        self.assertIs(held.read(), value)                                   # the same ones for as long as the pictures stand
        self.assertEqual(held.facts('ember'), (value['themes'][0]['key'], 10, 4))
        self.assertIsNone(held.facts('beads'))
        ready.clear()
        folder_of(self.root, 'beads', greys(3), rate=20)
        held.read()
        self.assertTrue(ready.wait(10))
        self.assertEqual(len(made), 2)
        self.assertEqual(held.facts('beads')[1:], (20, 3))


class ViewerTests(unittest.TestCase):
    """fan_map.py: which frame a slave's screen shows, for the moment of this PC's frame."""

    def setUp(self):
        self.root = self.enterContext(tempfile.TemporaryDirectory())
        folder_of(self.root, 'ember', greys(12), rate=4)
        (Path(self.root) / 'firefly.jpg').write_bytes(jpeg((10, 20, 200)))
        self.viewer = Server(('127.0.0.1', 0), 'http://127.0.0.1:9', lighting_hz=50)
        self.addCleanup(self.viewer.server_close)
        ready = threading.Event()
        self.viewer.sheets = screen_sheet.Sheets(self.root, made=lambda value: ready.set())
        self.viewer.sheets.read()
        self.assertTrue(ready.wait(10))
        self.enterContext(mock.patch.dict(rig._SCREENS, {'ember': None, 'beads': None, 'firefly': None}))
        self.before = {'theme': 'beads', 'theme_at': 0.0, 'brightness': 0.5, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}

    def stand(self, settings, before=None, since=1000.0):
        self.viewer.standing = standing_of(json.loads(json.dumps(
            {'ahead': 950.0, 'settings': settings, 'before': before, 'came_from': 0.5, 'since': since})))

    def test_no_slave_with_a_screen_no_beat_or_no_picture_and_nothing_is_said(self):
        ember = dict(self.before, theme='ember', theme_at=1000.0, brightness=0.8)
        self.stand(ember)
        self.assertEqual(self.viewer.machine_screen(60_000.0), {'machines': []})           # no slave has a screen
        self.assertEqual(self.viewer.stream_screen_pictures(), screen_sheet.NO_PICTURES)   # so no pictures are sent to anyone
        self.viewer.machine_screens = ('1',)
        self.assertEqual([one['theme'] for one in self.viewer.stream_screen_pictures()['themes']], ['ember', 'firefly'])
        self.viewer.standing = None
        self.assertEqual(self.viewer.machine_screen(60_000.0), {'machines': []})           # this PC leads nobody
        self.stand(dict(self.before, theme_at=1000.0))
        self.assertEqual(self.viewer.machine_screen(60_000.0), {'machines': []})           # beads has no picture: that screen shows its own

    def test_the_frame_is_the_one_the_slave_itself_shows_at_that_moment(self):
        ember = dict(self.before, theme='ember', theme_at=1000.0, brightness=0.8)
        self.stand(ember, self.before)
        self.viewer.machine_screens = ('1',)
        key = self.viewer.sheets.facts('ember')[0]
        slave = follow.Following()                          # the slave itself, handed the same two beats
        slave.take(self.before, 900.0)
        slave.take(ember, 1000.0)
        cut = 1000.0 + follow.ROLL + follow.FADE / 2
        self.assertEqual(self.viewer.machine_screen((cut - 0.05 - 950.0) * 1000), {'machines': []})     # still beads, which has no picture
        for show in (cut + 0.01, 1003.3, 1010.0, 2000.75):
            theme, chosen = slave.shown(show)               # keeper.py, screen_feed: these two lines
            frame = rig.screen_frame(theme, show, chosen, 12, 4)
            self.assertEqual(self.viewer.machine_screen((show - 950.0) * 1000),
                             {'machines': [{'machine': '1', 'theme': 'ember', 'key': key, 'frame': frame, 'level': 0.8}]})
            self.assertEqual(frame, int(show * 4) % 12)

    def test_a_themes_own_pick_is_what_the_page_is_told_and_it_is_handed_when_the_theme_was_chosen(self):
        ember = dict(self.before, theme='ember', theme_at=1000.0, brightness=1.0)
        self.stand(ember)
        self.viewer.machine_screens = ('1', '2')
        asked = []
        with mock.patch.dict(rig._SCREENS, {'ember': lambda t, chosen, count, rate: asked.append((t, chosen, count, rate)) or 11}):
            got = self.viewer.machine_screen(60_000.0)
        self.assertEqual([(one['machine'], one['frame']) for one in got['machines']], [('1', 11), ('2', 11)])
        self.assertEqual(asked, [(1010.0, 1000.0, 12, 4)])

    def test_a_still_only_theme_is_its_one_picture_and_the_level_is_the_whole_percent_that_screen_is_told(self):
        self.stand(dict(self.before, theme='firefly', theme_at=1000.0, brightness=0.337))
        self.viewer.machine_screens = ('1',)
        (one,) = self.viewer.machine_screen(60_000.0)['machines']
        self.assertEqual((one['theme'], one['frame'], one['level']), ('firefly', 0, 0.34))

    def test_a_slave_has_a_screen_when_its_map_has_a_screen_cap_and_it_follows_the_beat(self):
        device = {'name': '34CD-14', 'kind': 'cap', 'lights': 24, 'place': None, 'facing': None, 'turn': None, 'layer': None, 'air': None, 'size': None}
        fan = dict(device, name='AB12-1', kind='qx', lights=34)

        def listed(live, devices, test=''):
            return {'machines': [{'machine': '1', 'live': live, 'drawn': None, 'map': {'case': '7000d', 'test': test, 'test_device': '', 'devices': devices}},
                                 {'machine': '2', 'live': True, 'drawn': None, 'map': None}]}
        for live, devices, test, screens in ((True, [fan, device], '', ('1',)), (True, [fan, device], 'split', ('1',)),
                                             (False, [fan, device], '', ()), (True, [fan], '', ())):
            with mock.patch.object(self.viewer, 'read_machines', return_value=listed(live, devices, test)):
                self.viewer.stream_machines()
            self.assertEqual(self.viewer.machine_screens, screens, (live, test))
        with mock.patch.object(self.viewer, 'read_machines', side_effect=OSError('down')):
            self.viewer.stream_machines()
        self.assertEqual(self.viewer.machine_screens, ())


if __name__ == '__main__':
    unittest.main()

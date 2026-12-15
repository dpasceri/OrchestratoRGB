"""Which frame a cooler's screen shows is picked by one function on every machine
(rig.screen_frame): a theme's own pick, or the plain loop when that pick is faulty. A theme's
name arrives over the line, so no file is ever loaded by a name that is not a theme. The
made-up pictures in a made-up folder below are for tests that draw sheets of them; no device,
no network."""
import base64
import io
import json
from pathlib import Path
import unittest
from unittest import mock

from PIL import Image

from orchestratorgb.devices import coolerscreen
from orchestratorgb.themes import rig


def jpeg(colour):
    out = io.BytesIO()
    Image.new('RGB', (coolerscreen.SIZE, coolerscreen.SIZE), colour).save(out, 'JPEG', quality=90)
    return out.getvalue()


def greys(count):
    """`count` frames, each one flat grey of its own."""
    return [(shade, shade, shade) for shade in (round(20 + 215 * n / max(1, count - 1)) for n in range(count))]


def folder_of(root, theme, colours, rate=10, still=None):
    """A theme's folder as the designers leave it: the frames, loop.json, and maybe a still."""
    where = Path(root) / theme / 'cooler_pictures'
    where.mkdir(parents=True)
    for number, colour in enumerate(colours):
        (where / f'{number:03d}.jpg').write_bytes(jpeg(colour))
    (where / 'loop.json').write_text(json.dumps({'frames_a_second': rate}))
    if still is not None:
        (Path(root) / theme / 'cooler_still.jpg').write_bytes(jpeg(still))


def cell_colour(sheet, number):
    """The colour in the middle of a sheet's cell."""
    picture = Image.open(io.BytesIO(base64.b64decode(sheet['picture'].split(',', 1)[1])))
    cell = sheet['cell']
    return picture.getpixel((number % sheet['columns'] * cell + cell // 2, number // sheet['columns'] * cell + cell // 2))


class PickedFrameTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(rig._SCREENS, clear=True))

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



class InPlayTests(unittest.TestCase):
    """Only the sheets of the themes in play go to the 3D page (screen_sheet.in_play,
    Sheets.read): every theme's together are megabytes for every page that opens."""

    def test_the_theme_that_stands_and_every_one_it_still_fades_from(self):
        from orchestratorgb.link import follow
        from orchestratorgb.page import screen_sheet
        settings = {'theme': 'ember', 'theme_at': 0.0, 'brightness': 1.0, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}
        held = follow.Following()
        self.assertEqual(screen_sheet.in_play(held.held()), frozenset())              # no beat yet
        held.take(settings, 0.0)
        self.assertEqual(screen_sheet.in_play(held.held()), {'ember'})
        held.take(dict(settings, theme='beads', theme_at=10.0), 10.0)
        held.take(dict(settings, theme='firefly', theme_at=10.5), 10.5)
        self.assertEqual(screen_sheet.in_play(held.held()), {'ember', 'beads', 'firefly'})   # each fade still shows
        self.assertEqual(screen_sheet.in_play(held.held(), 11.0), {'ember', 'beads', 'firefly'})
        fade = follow.ROLL + follow.FADE
        self.assertEqual(screen_sheet.in_play(held.held(), 10.0 + fade + 0.01), {'beads', 'firefly'})   # ember's fade is over
        self.assertEqual(screen_sheet.in_play(held.held(), 10.5 + fade + 0.01), {'firefly'})           # and beads'
        held.take(dict(settings, theme='ember', theme_at=70.0), 70.0)
        self.assertEqual(screen_sheet.in_play(held.held(), 69.0), {'ember', 'firefly'})                # a change not yet begun: both

    def test_read_gives_only_the_sheets_asked_for_and_all_without_a_list(self):
        from orchestratorgb.page import screen_sheet
        sheets = screen_sheet.Sheets(Path('/nonexistent'))
        sheets.value = {'themes': [{'theme': 'beads'}, {'theme': 'ember'}, {'theme': 'firefly'}]}
        with mock.patch.object(screen_sheet, 'stamp', return_value=sheets.stamp):     # nothing to make again
            self.assertIs(sheets.read(), sheets.value)
            self.assertEqual(sheets.read({'ember', 'firefly'}), {'themes': [{'theme': 'ember'}, {'theme': 'firefly'}]})
            self.assertEqual(sheets.read(frozenset()), {'themes': []})

if __name__ == '__main__':
    unittest.main()

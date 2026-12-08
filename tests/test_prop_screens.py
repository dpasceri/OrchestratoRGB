"""What the deck's screen shows, and the cooler screen's pictures as the 3D page gets them,
tried on many made-up inputs (tests/props.py).

The deck takes its screen as one picture of 720 by 384 (deck.py: LCD_W, LCD_H), sent as a
JPEG made from RGB (Deck.lcd_image). Each theme's backdrop and the gauges drawn over it are
held to that, for any time, any jump in it and any reading the dials can give, and nothing
raises; a backdrop hands out a picture the caller may draw on (backdrops/__init__.py). The
cooler's sheet (screen_sheet.py) keeps every frame of any loop, frame n in cell n.
Nothing here opens the deck or reads the cooler's real pictures: a sheet is made from
frames written to a folder of the test's own. The backdrops are made once for their class,
as the app makes each once for its life (backdrops.Bank), so every try goes on from where
the one before left them; PROPS_SEED replays the whole run.
"""
import base64
import io
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageChops, ImageDraw

from ledlab import backdrops, coolerscreen, gauges, screen_sheet
from ledlab.deck import LCD_H, LCD_W
from tests.props import booleans, floats, forall, ints, just, lists, one_of, sampled, steps, text, times, tuples

SCREEN = (LCD_W, LCD_H)
SCENES = ('ember', 'beads', 'firefly', 'theme')


class BackdropProps(unittest.TestCase):
    """backdrops: each theme's "render(t) returns the 720x384 RGB screen at full brightness for
    engine time t", "A Backdrop takes any jump in t", and "render() must hand back an image the
    caller may draw on". Two backdrops are made alike for each theme; one's pictures are drawn
    over as the deck draws its gauges, the other's are not, and both are asked the same times:
    they must keep giving the same pictures. Making the six takes about two seconds, so twelve
    tries of up to six frames."""

    @classmethod
    def setUpClass(cls):
        # The firefly backdrop's dither comes from Pillow's effect_noise, which draws from the
        # C library's own dice: two made one after the other differ by that whisper of noise.
        # While the twins are made it is held flat, so they are the same twins.
        flat = lambda size, sigma: Image.new('L', size, 128)
        with patch.object(Image, 'effect_noise', flat):
            cls.twins = {name: (backdrops.create(name), backdrops.create(name)) for name in backdrops.NAMES}
        cls.clock = dict.fromkeys(backdrops.NAMES, 0.0)

    @forall(sampled(backdrops.NAMES), lists(one_of(steps(), floats(0.0, 7200.0)), min_size=1, max_size=6), runs=12)
    def test_every_frame_is_the_screen_and_drawing_on_it_changes_nothing_after(self, name, gaps):
        drawn, untouched = self.twins[name]
        self.assertIsNotNone(drawn, name)
        for gap in gaps:
            self.clock[name] += gap
            t = self.clock[name]
            mine, theirs = drawn.render(t), untouched.render(t)
            self.assertEqual((mine.size, mine.mode), (SCREEN, 'RGB'), (name, t))
            self.assertEqual(mine.tobytes(), theirs.tobytes(), (name, t))
            ImageDraw.Draw(mine).rectangle((40, 30, 680, 360), fill=(255, 0, 255))     # the gauges, say


def readings():
    """A frame of the screen as controls.draw_overlay hands it to the gauges: (s since the
    last, the scene, the brightness and the fans' percent, the status line, the left dial's
    place while Time Warp is on or None, the fans' dial (way, s since it was stepped, the
    slave's speed) or None, the air temperature the fans read or None)."""
    fans = one_of(just(None), tuples(sampled(('pc1', 'pc2', 'sync')), one_of(just(None), floats(0.0, 5.0)),
                                     one_of(just(None), ints(0, 5000))))
    return lists(tuples(one_of(floats(0.0, 0.2), steps()), sampled(SCENES), ints(0, 100), ints(0, 100),
                        one_of(just(''), just('fan curve rejected'), text(max_size=30)), one_of(just(None), ints(-3, 3)),
                        fans, one_of(just(None), floats(-40.0, 120.0))), min_size=1, max_size=8)


class DashboardProps(unittest.TestCase):
    """gauges.Dashboard.draw draws both gauges on the screen it is handed and returns it, for
    any scene, brightness and fans' percent from 0 to 100, status line, place of the left dial
    while Time Warp is on (-3 to 3), way of the fans' dial and reading of the fans' sensors,
    on any clock: each gauge's square is no longer the screen's flat colour. The gauges' sparks
    roll the global random stream (Gauge._particles), so each try seeds it from a number of its
    own and puts it back after: the same try draws the same screens. The static layers are made
    first (Dashboard.warm, about 0.6 s, as the app does on a helper thread); then a frame is
    about 12 ms, so eight tries of up to eight."""

    @classmethod
    def setUpClass(cls):
        gauges.Dashboard.warm()

    def assert_drawn(self, got, screen, flat):
        self.assertIs(got, screen)
        self.assertEqual((got.size, got.mode), (SCREEN, 'RGB'))
        for x, y in gauges.CENTERS:
            square = (x - gauges.C, y - gauges.C, x + gauges.C, y + gauges.C)
            plain = Image.new('RGB', (2 * gauges.C, 2 * gauges.C), flat)
            self.assertIsNotNone(ImageChops.difference(got.crop(square), plain).getbbox(), ('nothing drawn at', x, y))

    @forall(readings(), times(), ints(0, 2**32 - 1), runs=8)
    def test_the_gauges_draw_on_the_screen_they_are_handed(self, frames, now, sparks):
        telemetry = Mock()
        clock = [now]
        saved = random.getstate()
        random.seed(sparks)
        try:
            with patch.object(gauges.time, 'monotonic', lambda: clock[0]):
                dash = gauges.Dashboard(telemetry, warm=False)
                for gap, scene, brightness, fan, status, turn, fans, air in frames:
                    clock[0] += gap
                    telemetry.link_mean.return_value = air
                    flat = (brightness, fan, 90)
                    screen = Image.new('RGB', SCREEN, flat)
                    self.assert_drawn(dash.draw(screen, scene, brightness, fan, status, turn, fans), screen, flat)
        finally:
            random.setstate(saved)

    def test_every_way_of_the_fans_dial_draws_with_and_without_a_speed(self):
        """While the slave's fans are on the fans' dial the right gauge names its way, and
        under PC 2 the speed worked out for that PC's fans, or nothing when there is none
        (Dashboard.draw): each way, stepped or not, with a speed and without, once a run
        (the tries above seldom draw each of them)."""
        telemetry = Mock()
        telemetry.link_mean.return_value = None
        saved = random.getstate()
        random.seed(1)
        try:
            with patch.object(gauges.time, 'monotonic', lambda: 1000.0):
                dash = gauges.Dashboard(telemetry, warm=False)
                for way in gauges.WAYS:
                    for stepped in (None, 0.2):
                        for rpm in (None, 860):
                            screen = Image.new('RGB', SCREEN, (20, 20, 40))
                            got = dash.draw(screen, 'beads', 50, 60, '', None, (way, stepped, rpm))
                            self.assert_drawn(got, screen, (20, 20, 40))
        finally:
            random.setstate(saved)


def tint(n):
    """Frame n's own flat colour: each next frame's differs from it in every channel."""
    return (n * 53 % 256, n * 97 % 256, n * 29 % 256)


class SheetProps(unittest.TestCase):
    """screen_sheet.sheet: "every frame of the theme, shrunk and laid in rows, first frame top
    left, so frame n is cell n", "none is left out", a frame CELL dots across or less when the
    sheet would be more than SIDE a side; `count` and `rate` the real loop's. For any loop the
    screen takes (1 to coolerscreen.LOOP_MOST frames, 1 to 30 a second) made of flat frames, in
    a folder of the try's own, gone when the try ends (a loop is up to 601 files; a long hunt of
    many tries kept together would fill the temporary folder). Four tries: a loop of 600 frames
    takes about a quarter of a second to write and lay out."""

    def loop(self, folder, count, rate):
        """A theme of its own in `folder`: count flat frames, played rate to the second."""
        theme = 'loop'
        where = Path(folder) / theme
        where.mkdir()
        (where / 'loop.json').write_text(json.dumps({'frames_a_second': rate}), encoding='utf-8')
        for n in range(count):
            out = io.BytesIO()
            Image.new('RGB', (12, 12), tint(n)).save(out, 'JPEG', quality=95)
            (where / f'{n:03d}.jpg').write_bytes(out.getvalue())
        return theme

    @forall(ints(1, coolerscreen.LOOP_MOST), ints(*coolerscreen.LOOP_RATES), runs=4)
    def test_every_frame_of_any_loop_is_on_the_sheet_in_its_own_cell(self, count, rate):
        with tempfile.TemporaryDirectory() as folder:
            made = screen_sheet.sheet(self.loop(folder, count, rate), folder)
        self.assertIsNotNone(made)
        columns, rows, cell = made['columns'], made['rows'], made['cell']
        self.assertEqual((made['count'], made['rate'], made['every']), (count, rate, 1))
        self.assertTrue((rows - 1) * columns < count <= rows * columns, made)     # room for all, no empty row
        self.assertEqual(cell, max(1, min(screen_sheet.CELL, screen_sheet.SIDE // columns)))
        head, body = made['picture'].split(',', 1)
        self.assertEqual(head, 'data:image/jpeg;base64')
        with Image.open(io.BytesIO(base64.b64decode(body))) as sheet:
            sheet.load()
            self.assertEqual((sheet.size, sheet.mode), ((columns * cell, rows * cell), 'RGB'))
            self.assertLessEqual(max(sheet.size), screen_sheet.SIDE)
            for n in range(count):
                x, y = n % columns * cell + cell // 2, n // columns * cell + cell // 2
                got = sheet.getpixel((x, y))
                self.assertTrue(all(abs(a - b) <= 12 for a, b in zip(got, tint(n))), (n, got, tint(n)))


if __name__ == '__main__':
    unittest.main()

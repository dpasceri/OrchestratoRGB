"""What a theme's wallpaper for the deck's glass (orchestratorgb/themes/<theme>/deck_wallpaper.py)
is held to: what that file's top says. It only draws (tests/art_fence.py); each picture is
the size asked; the same moment gives the same pixels; Back is plain to see at every
moment (a file that draws by the lights' clock too, `panel(t, show)`, is held to all of
it at the show times a page opened at SHOW_FROM has, thirty million seconds in); a picture is drawn in time for 30 a second, minutes and hours in; what is made
once is made in time and kept within bounds; nothing is kept of the frames; and it costs
a deck no more than the deck's line takes. And the tool that shows the page off the
hardware (tools/wallview.py) does its one job for the theme.

Whoever redraws a theme's wallpaper changes that one file, and its test is what says the
rest of the app can go on trusting it. A theme's test is this, under the theme's name
(tests/test_deck_wallpaper_ember.py):

    class EmberWallpaperTests(wallpaper_art.Held, unittest.TestCase):
        THEME = 'ember'

A PC's own picture of a theme (wallpaper.OWN in its own folder) is held to the same, by a
test of the PC's own that names the folder too (OWN): the file is then loaded from there
as the app loads it (wallpaper.own_art), and a picture that is not there fails the test.
"""
import ast
import contextlib
import gc
import importlib
import io
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageStat

from orchestratorgb.devices.deck import deck as deckmod, panel, wallpaper
from tests.art_fence import faults

ROOT = Path(__file__).resolve().parents[1]
GLASS = (3, 'devices.deck')         # where a theme's file stands to the glass's boxes (art_fence.faults)
# moments of the page, in seconds since it opened: its first seconds, minutes in, and hours in
MOMENTS = (0.5, 1.0, 2.0, 3.7, 9.1, 30.0, 61.3, 127.9, 600.4, 3601.7, 20000.2)
PAGE = deckmod.OUT_LEN - 16         # the bytes of JPEG in one page of a region write (deck.Deck.lcd_jpeg)
MOST_MADE_S = 5.0                   # what is made once, on the first call: this much work at most
MOST_DRAW_S = 0.016                 # and a picture after it
MOST_KEPT = 96 * 1024 * 1024        # bytes of pictures a file may keep
BACK_STANDS_OUT = 70                # Back's sign against the rest of its key, of 255
# the show time as the page opens, for a file that draws by it (wallpaper.drawn): a year into the show's clock,
# where a show time really is, and off any whole second
SHOW_FROM = 31_536_000.37


def pictures(value, depth=0):
    """Every picture in value: itself, or inside its lists, tuples, sets and dicts."""
    if isinstance(value, Image.Image):
        yield value
    elif depth < 4 and isinstance(value, (list, tuple, set, frozenset, dict)):
        for inner in (value.values() if isinstance(value, dict) else value):
            yield from pictures(inner, depth + 1)


def held(module):
    """What a file holds: (how many things are in its lists, dicts and sets, and those inside
    them; the bytes of the pictures it keeps)."""
    count, seen, size = 0, set(), 0
    for value in vars(module).values():
        if isinstance(value, (list, dict, set)):
            count += len(value)
            for inner in (value.values() if isinstance(value, dict) else value):
                if isinstance(inner, (list, dict, set, tuple)):
                    count += len(inner)
        for img in pictures(value):
            if id(img) not in seen:
                seen.add(id(img))
                size += img.size[0] * img.size[1] * len(img.getbands())
    return count, size


def alive():
    """Every picture alive in this program, wherever it is kept: (how many, their bytes)."""
    gc.collect()
    found = [thing for thing in gc.get_objects() if isinstance(thing, Image.Image)]
    return len(found), sum(img.size[0] * img.size[1] * len(img.getbands()) for img in found)


class Held:
    """The checks of one theme's file; a TestCase beside it names the theme."""
    THEME = None
    OWN = None          # for a PC's own picture: the folder it is in (wallpaper.OWN in the PC's own folder)
    ROOM = False        # True for a theme written on the room: its file may read the room's table and take
                        # names of the theme's own field.py (art_fence.faults, room)

    @classmethod
    def setUpClass(cls):
        began = time.thread_time()
        if cls.OWN is None:
            cls.art = importlib.import_module(f'orchestratorgb.themes.{cls.THEME}.deck_wallpaper')
        else:
            cls.art = wallpaper.own_art(cls.OWN, cls.THEME)
            if cls.art is None:
                raise AssertionError(f'this PC has no picture of its own for {cls.THEME} in {cls.OWN}')
        wallpaper.drawn(cls.art, 0.0, SHOW_FROM)        # what is made once is made, here
        cls.made_s = time.thread_time() - began
        cls.source = Path(cls.art.__file__).read_text()

    def picture(self, t):
        """The file's picture t seconds into its page, at the show time that page would have
        then (a page opened at SHOW_FROM): the one door every check here draws through."""
        return wallpaper.drawn(self.art, t, SHOW_FROM + t)

    def test_the_file_only_draws(self):
        self.assertEqual(faults(self.source, GLASS, self.ROOM), [])

    def test_it_has_the_two_functions_the_page_calls(self):
        for name, ways in (('panel', (['t'], ['t', 'show'])), ('back_sign', ([],))):       # (panel: by the lights' clock too, or not)
            function = next(node for node in ast.parse(self.source).body
                            if isinstance(node, ast.FunctionDef) and node.name == name)
            self.assertIn([arg.arg for arg in function.args.args], ways)
            self.assertEqual((function.args.vararg, function.args.kwarg, function.args.kwonlyargs, function.args.defaults), (None, None, [], []))
        self.assertEqual(wallpaper.takes_show(self.art), 'def panel(t, show)' in self.source)

    def test_every_picture_is_the_size_asked(self):
        for t in (0.0,) + MOMENTS:
            img = self.picture(t)
            self.assertEqual((img.size, img.mode), ((panel.W, panel.H), 'RGB'), t)
        sign = self.art.back_sign()
        self.assertEqual((sign.size, sign.mode), ((160, 160), 'L'))
        lit = ImageStat.Stat(sign.point(lambda v: 255 if v > 127 else 0)).mean[0] / 255
        self.assertTrue(0.04 < lit < 0.5, lit)                  # a sign: neither a speck nor the whole key

    def test_it_is_a_picture_and_no_dark_glass(self):
        box = panel.key_box(wallpaper.BACK)
        for t in MOMENTS[2:]:
            img = self.picture(t)
            img.paste((0, 0, 0), box)                           # Back's own light aside
            self.assertGreater(ImageStat.Stat(img.convert('L')).extrema[0][1], 60, t)

    def test_the_same_moment_gives_the_same_pixels_whatever_was_drawn_between(self):
        first = self.picture(MOMENTS[4]).tobytes()
        self.picture(MOMENTS[7])
        self.picture(0.0)
        self.assertEqual(self.picture(MOMENTS[4]).tobytes(), first)
        self.assertEqual(self.art.back_sign().tobytes(), self.art.back_sign().tobytes())

    def test_a_picture_handed_over_is_never_drawn_on_again(self):
        mine = self.picture(MOMENTS[3])
        kept = mine.tobytes()
        mine.paste((1, 2, 3), (0, 0, panel.W, panel.H))                 # the caller draws on its own
        again = self.picture(MOMENTS[3])
        self.assertEqual(again.tobytes(), kept)
        self.picture(MOMENTS[5])
        self.assertEqual(again.tobytes(), kept)                         # and a later call leaves this one alone
        sign = self.art.back_sign()
        kept = sign.tobytes()
        sign.paste(7, (0, 0, 160, 160))
        self.assertEqual(self.art.back_sign().tobytes(), kept)

    def test_back_is_plain_to_see_at_every_moment(self):
        """From half a second after the page opens: at its first seconds one by one, through two
        minutes at moments that share no beat with a second, and hours in."""
        sign = self.art.back_sign()
        on = sign.point(lambda v: 255 if v > 200 else 0)
        off = sign.point(lambda v: 255 if v < 30 else 0)
        box = panel.key_box(wallpaper.BACK)
        for t in MOMENTS + tuple(0.5 + n * 1.618 for n in range(75)):
            key = self.picture(t).crop(box).convert('L')
            sign_light = ImageStat.Stat(key, on).mean[0]
            round_light = ImageStat.Stat(key, off).mean[0]
            self.assertGreater(abs(sign_light - round_light), BACK_STANDS_OUT,
                               f'at {t:.1f} s: the sign at {sign_light:.0f}, round it {round_light:.0f}')

    def test_what_is_made_once_is_made_in_time(self):
        """By this thread's own processor time: the file loaded and its first picture drawn."""
        self.assertLess(self.made_s, MOST_MADE_S, f'{self.made_s:.2f} s of work before the first picture')

    def test_a_picture_is_drawn_in_time_for_thirty_a_second(self):
        """By this thread's own processor time, the least of twelve: what else the machine does does
        not count. As the page opens, minutes in and hours in: a picture is no slower for the time."""
        for start in (2.0, 300.0, 7200.0):
            took = []
            for n in range(12):
                began = time.thread_time()
                self.picture(start + n / wallpaper.HZ)
                took.append(time.thread_time() - began)
            self.assertLess(min(took), MOST_DRAW_S, f'at {start:.0f} s: {min(took) * 1000:.1f} ms of work at best')

    def test_nothing_is_kept_of_the_frames_drawn_and_what_is_kept_is_in_bounds(self):
        """A file that kept a picture a frame or a moment would grow for as long as the screen saver
        shows. Hundreds of frames, one after another and at moments far apart, and what is kept is
        counted before and after: what the file holds in its lists, dicts and sets, and every
        picture alive in the program, wherever a file might keep one."""
        for t in MOMENTS:
            self.picture(t)
        self.art.back_sign()
        before, pictures = held(self.art), alive()
        self.assertLessEqual(max(before[1], pictures[1]), MOST_KEPT,
                             f'{max(before[1], pictures[1]) / 1048576:.0f} MB of pictures kept')
        for n in range(300):
            self.picture(4.0 + n / wallpaper.HZ)
            self.picture(11.0 + n * 37.3)
        self.assertEqual(held(self.art), before)
        after = alive()
        self.assertLessEqual(after, pictures, f'{after[0] - pictures[0]} more pictures alive after 600 frames')

    def test_it_costs_a_deck_no_more_than_its_line_takes(self):
        """What a deck would be sent of it, in the whole 1 KB pages its parts go in, over two seconds
        at 30 pictures a second: a few seconds in, a minute in and half an hour in."""
        frames = 2 * wallpaper.HZ
        for start in (5.0, 65.0, 1805.0):
            glass, pages = panel.Panel(), 0
            glass.shown = self.picture(start)
            for n in range(1, frames + 1):
                img = self.picture(start + n / wallpaper.HZ)
                pages += sum(math.ceil(len(deckmod.Deck.jpeg(img.crop(box))) / PAGE) for box in glass.parts(img))
                glass.shown = img
            kb_s = pages * deckmod.OUT_LEN / 1024 / (frames / wallpaper.HZ)
            self.assertLessEqual(kb_s, wallpaper.MOST_KB_S, f'from {start:.0f} s: {kb_s:.0f} KB a second')

    def test_the_page_takes_it_as_it_is(self):
        art = wallpaper.Art(own=self.OWN)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            img = art.panel(self.THEME, 1.0, SHOW_FROM + 1.0)
        self.assertEqual((said.getvalue(), art.failed), ('', set()))
        self.assertEqual(art.mine, set() if self.OWN is None else {self.THEME})
        self.assertEqual(img.tobytes(), self.picture(1.0).tobytes())

    def test_the_viewer_draws_it_and_says_what_it_costs(self):
        with tempfile.TemporaryDirectory() as out:
            own = [] if self.OWN is None else ['--own', str(self.OWN)]
            done = subprocess.run([sys.executable, str(ROOT / 'tools/wallview.py'), out, '--themes', self.THEME,
                                   '--seconds', '1.5', '--from', '2', '--film', *own],
                                  capture_output=True, text=True, timeout=180)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual("this PC's own picture" in done.stdout, self.OWN is not None)
            self.assertIn(f'{self.THEME}: the first picture takes', done.stdout)
            self.assertIn('KB a second', done.stdout)
            self.assertNotIn('FAILED', done.stdout)
            self.assertNotIn('TOO MUCH', done.stdout)
            names = sorted(path.name for path in Path(out).iterdir())
            for kind in ('page', 'keys'):
                self.assertEqual(len([name for name in names if name.startswith(f'{kind}-{self.THEME}-')]), 12)
            self.assertTrue({f'{kind}-{self.THEME}.png' for kind in ('sheet', 'dim', 'parts', 'film')} <= set(names))
            self.assertEqual(Image.open(Path(out, f'page-{self.THEME}-05.png')).size, (panel.W, panel.H))

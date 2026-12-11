"""The firefly theme's pictures for the cooler's round screen (orchestratorgb/themes/firefly/cooler_pictures/):
every picture is one the screen takes. The other names here are helpers a PC's own tests import."""
import importlib.util
import io
import math
from pathlib import Path
import sys
import unittest

from PIL import Image, ImageChops, ImageFilter, JpegImagePlugin

from orchestratorgb.devices import coolerscreen
from orchestratorgb.themes import rig
from orchestratorgb.themes.firefly import cooler_screen as table
from orchestratorgb.link import follow

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / 'orchestratorgb' / 'themes' / 'firefly' / 'cooler_pictures'
STILL = ROOT / 'orchestratorgb' / 'themes' / 'firefly' / 'cooler_still.jpg'
TOOL = ROOT / 'tools' / 'cooler_screen_firefly.py'
SHADERS = ROOT / 'tools' / 'cooler_screen_firefly'
SCENE = ROOT / 'orchestratorgb' / 'themes' / 'firefly' / 'screensaver'    # the wallpaper (its moon is the scene's own)
T0 = 27_000_000.0                   # a show time in November 2026 (seconds since 2026-01-01)
RATE = table.RATE


def tool():
    """tools/cooler_screen_firefly.py as a module (it is a script, not a package's), loaded once."""
    if 'cooler_screen_firefly' not in sys.modules:
        spec = importlib.util.spec_from_file_location('cooler_screen_firefly', TOOL)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module             # (inspect finds a class's source through it)
        spec.loader.exec_module(module)
    return sys.modules['cooler_screen_firefly']


def alike(test, drawn, kept, what=None):
    """A picture drawn now is the kept one to the eye: both decoded, they are no further apart than one
    graphics driver's rounding is from another's. Mesa 26.0 and 26.2 put a few pixels at a shadow's edge
    on opposite sides: on the pictures these tests draw, the furthest apart is the still moon, a mean of
    0.07 of 255 and 137 pixels of 230,400 more than 8 apart. A changed shader moves every edge, and is
    over both bounds many times."""
    new, old = (Image.open(io.BytesIO(data)).convert('RGB') for data in (drawn, kept))
    test.assertEqual(new.size, old.size, what)
    apart = ImageChops.difference(new, old).convert('L')
    levels = apart.histogram()
    pixels = new.size[0] * new.size[1]
    test.assertLess(sum(level * count for level, count in enumerate(levels)) / pixels, 0.5, what)
    test.assertLess(sum(levels[9:]), pixels // 200, what)


_PICTURES = {}


def picture(number):
    """Picture `number` of the folder, decoded, and blurred as an eye a metre off sees it."""
    if number not in _PICTURES:
        image = Image.open(FOLDER / f'{number:03d}.jpg').convert('RGB')
        _PICTURES[number] = image.filter(ImageFilter.GaussianBlur(2.5))
    return _PICTURES[number]


def jump(a, b):
    """How much picture a changes into picture b: (the largest change of a dot 0..255, the mean change)."""
    diff = ImageChops.difference(picture(a), picture(b)).convert('L')
    hist = diff.histogram()
    return max(i for i, n in enumerate(hist) if n), sum(i * n for i, n in enumerate(hist)) / sum(hist)


def owner(number):
    for clip in table.CLIPS:
        if clip.first <= number < clip.first + clip.count:
            return clip, number - clip.first
    raise AssertionError(f'picture {number} is in no clip')


def night(hours, start=T0, chosen=None):
    """The picture of every tick for `hours` of show time from `start`: [(tick, picture)]."""
    n0 = int(start * RATE)
    return [(n, table.screen_frame((n + 0.5) / RATE, chosen, table.COUNT, RATE)) for n in range(n0, n0 + int(hours * 3600 * RATE))]


_NIGHT = {}


def six_hours():
    if 'six' not in _NIGHT:
        _NIGHT['six'] = night(6)
    return _NIGHT['six']


def settings(theme, at):
    return {'theme': theme, 'theme_at': at, 'brightness': 1.0, 'warp': False, 'warp_colour': (0, 0, 0), 'warp_turn': 0}


def keeper(beats, t0, t1):
    """What keeper.screen_feed shows on every tick from t0 to t1: [(t, theme, picture or None for another
    theme's)], the beats [(show time it arrives, settings)] handed to a real follow.Following."""
    fol, out, b = follow.Following(), [], 0
    for n in range(int(t0 * RATE), int(t1 * RATE)):
        t = (n + 0.5) / RATE
        while b < len(beats) and beats[b][0] <= t:
            fol.take(beats[b][1], beats[b][0])
            b += 1
        theme, chosen = fol.shown(t)
        out.append((t, theme, rig.screen_frame(theme, t, chosen, table.COUNT, RATE) if theme == 'firefly' else None))
    return out


def cut_tick(chosen):
    """The middle of the tick the cut falls in, for a theme chosen at show time `chosen`."""
    return (math.floor((chosen + table.CUT) * RATE) + 0.5) / RATE


def clear_opening_at(start):
    """A show time from `start` on at which a theme chosen would get its whole opening."""
    chosen = start
    for _ in range(1000):
        if table.screen_frame(cut_tick(chosen), chosen, table.COUNT, RATE) == table.BY_NAME['dawn'].first:
            return chosen
        chosen += 7.37
    raise AssertionError(f'no opening from {start} on')


class Pictures(unittest.TestCase):
    """The folder is what the player takes and the screen shows."""

    def test_every_picture_is_one_the_screen_takes(self):
        for path in sorted(FOLDER.glob('*.jpg')):
            data = path.read_bytes()
            with self.subTest(path.name):
                self.assertLessEqual(len(data), 40_000)
                coolerscreen.packets(data)
                image = Image.open(io.BytesIO(data))
                self.assertEqual((image.format, image.mode, image.size), ('JPEG', 'RGB', (480, 480)))
                self.assertFalse(image.info.get('progressive') or image.info.get('progression'))
                self.assertIn(b'\xff\xc0', data)                    # baseline (SOF0) ...
                self.assertNotIn(b'\xff\xc2', data)                 # ... not progressive
                self.assertEqual(JpegImagePlugin.get_sampling(image), 2)      # 4:2:0


if __name__ == '__main__':
    sys.exit(unittest.main())

"""Ember on the cooler's round screen (orchestratorgb/themes/ember/cooler_screen.py, its pictures in
orchestratorgb/themes/ember/cooler_pictures): every picture is one the screen takes. The other names here are
helpers a PC's own tests import."""
import io
import math
from pathlib import Path
import struct
import unittest

from PIL import Image, ImageChops

from orchestratorgb.devices import coolerscreen
from orchestratorgb.themes import rig
from orchestratorgb.link import follow
from orchestratorgb.themes.ember import cooler_screen as screen

FOLDER = Path(screen.__file__).parents[1]                  # the themes' folder: each theme's pictures in its own
LOOP_DIR = FOLDER / 'ember' / 'cooler_pictures'
TOOL = Path(screen.__file__).resolve().parents[3] / 'tools' / 'cooler_screen_ember.py'
SHOW = 27_600_090.0             # a show time on 2026-11-15 (seconds since 2026-01-01)
L, C, H, R = screen.LOOP, screen.CLIP, screen.HUB, screen.RATE
KNOT, BURST = L + screen.RELEASE, L + screen.RELEASE + 1        # the knot at the instant, and the burst's first picture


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


def frame_at(t, chosen=None):
    """The picture through the player itself, as the keeper and the 3D page ask for it."""
    return rig.screen_frame('ember', t, chosen, screen.COUNT, screen.RATE)


def played(start, seconds, chosen=None, offset=0.013):
    """The frames the screen shows, a tick at a time, from show time `start`."""
    return [frame_at(start + k / R + offset, chosen) for k in range(int(seconds * R))]


def join_kind(a, b):
    """What kind of step the screen takes from picture a to picture b, or None when the
    pictures were not made to follow one another."""
    if a < L and b < L:
        d = (b - a) % L
        return f'loop +{d}' if d <= 2 else None
    if a < L <= b:
        return 'into the roar' if b == L and (H - a) % L in (0, 1) else None
    if a >= L and b >= L:
        return 'roar' if b == a + 1 else None
    return 'out of the roar' if a == L + C - 1 and (b - H) % L in (0, 1) else None


def burst_tick(arrives):
    """The first tick at or after show time `arrives`."""
    return math.ceil(arrives * R) / R


class Keeper:
    """The keeper's screen loop, as orchestratorgb/engine/keeper.py screen_feed runs it: a beat brings each
    change of theme `latency` s after it was chosen (follow.Following.take), the theme that
    shows and when it was chosen come from Following.shown, the frame from rig.screen_frame,
    looked at every 0.5 / RATE s. shows() gives, a tick at a time, what stands on the screen:
    ember's frame number, or the name of the theme shown instead."""

    def __init__(self, changes, first=('firefly', SHOW - 5000.0), latency=0.2):
        self.changes = sorted(changes)
        self.first, self.latency = first, latency

    def shows(self, start, seconds):
        settings = {'theme': self.first[0], 'theme_at': self.first[1], 'brightness': 1.0, 'warp': False,
                    'warp_colour': (0, 0, 0), 'warp_turn': 0}
        following = follow.Following()
        following.take(dict(settings), start - 10.0)
        pending = [(at + self.latency, at, theme) for at, theme in self.changes]
        out, standing, t, tick = [], None, start, math.ceil(start * R) / R
        while t < start + seconds:
            while pending and pending[0][0] <= t:
                _, at, theme = pending.pop(0)
                settings = dict(settings, theme=theme, theme_at=at)
                following.take(dict(settings), t)
            theme, chosen = following.shown(t)
            standing = frame_at(t, chosen) if theme == 'ember' else theme
            while tick <= t:
                out.append((tick, standing))
                tick += 1.0 / R
            t += 0.5 / R
        return out


class Pictures(unittest.TestCase):
    """The pictures themselves: the kind of JPEG the screen takes."""

    @classmethod
    def setUpClass(cls):
        cls.files = sorted(p for p in LOOP_DIR.iterdir() if p.suffix == '.jpg')
        cls.sizes = [p.stat().st_size for p in cls.files]

    def assert_takes(self, jpeg):
        coolerscreen.packets(jpeg)                      # refused if not whole, or too large
        self.assertEqual(jpeg[:2], b'\xff\xd8')
        markers, at = [], 2
        while at < len(jpeg) - 1:                       # the markers up to the picture's data
            if jpeg[at] != 0xFF:
                break
            kind = jpeg[at + 1]
            markers.append(kind)
            if kind == 0xDA:
                break
            at += 2 + struct.unpack('>H', jpeg[at + 2:at + 4])[0]
        self.assertIn(0xC0, markers, 'baseline (SOF0)')
        self.assertNotIn(0xC2, markers, 'not progressive')
        with Image.open(io.BytesIO(jpeg)) as picture:
            self.assertEqual((picture.format, picture.mode, picture.size), ('JPEG', 'RGB', (480, 480)))
            self.assertNotIn('progressive', picture.info)
            self.assertEqual([layer[1:3] for layer in picture.layer], [(2, 2), (1, 1), (1, 1)], '4:2:0')

    def test_every_picture_is_one_the_screen_takes(self):
        for path in self.files:
            with self.subTest(path.name):
                self.assert_takes(path.read_bytes())
        self.assert_takes((FOLDER / 'ember' / 'cooler_still.jpg').read_bytes())


if __name__ == '__main__':
    unittest.main()

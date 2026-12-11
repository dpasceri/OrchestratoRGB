"""The cooler's screen in beads (orchestratorgb/themes/beads/cooler_screen.py, the pictures in
orchestratorgb/themes/beads/cooler_pictures/): the pictures are a whole row the screen takes, every one a
480 x 480 baseline JPEG, RGB, 4:2:0, that coolerscreen.packets() takes. The other names here
are helpers a PC's own tests import."""
import math
from pathlib import Path
import unittest

from PIL import Image, ImageChops, ImageDraw, ImageStat

from orchestratorgb.devices import coolerscreen
from orchestratorgb.themes import rig
from orchestratorgb.themes.beads import look as rb, cooler_screen as rs

FOLDER = Path(rs.__file__).with_name('cooler_pictures')
TOOL = Path(rs.__file__).resolve().parents[3] / 'tools' / 'cooler_screen_beads.py'
STILL = FOLDER.with_name('cooler_still.jpg')
T0 = 9.0e6                                  # a show time in 2026
HOURS = 3
TEAL_RGB, PINK_RGB = rb.TEAL, rb.PINK

_cache = {}


def picture(n):
    if n not in _cache:
        _cache[n] = Image.open(FOLDER / f'{n:03d}.jpg').convert('RGB')
    return _cache[n]


def frame_at(t, chosen=None):
    return rs.screen_frame(t, chosen, rs.COUNT, rs.RATE)


def mean_rgb(img, box):
    return tuple(ImageStat.Stat(img.crop(box)).mean)


def far(a, b):
    return math.dist(a, b)


_masks = {}


def mask(size):
    if size not in _masks:
        m = Image.new('L', (size * 4, size * 4), 0)
        ImageDraw.Draw(m).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
        _masks[size] = m.resize((size, size), Image.LANCZOS)
    return _masks[size]


def step(a, b, size=60, over=40):
    """(mean change, share of the round changing by more than `over`) from picture a to b, at 60 dots."""
    mk = mask(size).load()
    d = ImageChops.difference(a.resize((size, size), Image.BOX), b.resize((size, size), Image.BOX)).load()
    vals = [max(d[x, y]) for y in range(size) for x in range(size) if mk[x, y] > 128]
    return sum(vals) / len(vals), sum(1 for v in vals if v > over) / len(vals)


_light = {}


def light(n):
    """How bright picture n stands over the round, as the eye sees it from a chair: its mean
    luma at 60 dots (0..255)."""
    if n not in _light:
        _light[n] = ImageStat.Stat(picture(n).resize((60, 60), Image.BOX).convert('L'), mask(60)).mean[0]
    return _light[n]


def film_alone(k, t):
    """The film as it stands at show time t in slot k's screen slot, without the drop."""
    i = int(t * rs.RATE) - (k * rs.SLOT_TICKS - rs.LEAD)
    return picture(rs.film((k % 2) * rs.SLOT_TICKS, i))


def examples():
    """Slots of every kind, near T0: a teal drop's, a pink drop's, a resting one; heavy drops of
    both colours; a heavy slot the main path's rests would have taken."""
    k0 = int(T0 // rb.SLOT)
    normal, rest = {}, None
    for k in range(k0, k0 + 600):
        if rs.heavy_block(k) is None and rs.heavy_block(k - 1) is None:
            if rb.rests(k, rs.MAIN_SALT):
                rest = rest if rest is not None else k
            else:
                normal.setdefault(k % 2, k)
    heavy, heavy_rest = {}, None
    for w in range(k0 // rb.HEAVY_EVERY, k0 // rb.HEAVY_EVERY + 400):
        h = rb.heavy_slot(w)
        if rb.rests(h, rs.MAIN_SALT):
            heavy_rest = heavy_rest if heavy_rest is not None else h
        else:
            heavy.setdefault(h % 2, h)
    return normal, rest, heavy, heavy_rest


_played = None


def played():
    """Three hours as the screen plays them, a tick at a time: [the picture at each tick]."""
    global _played
    if _played is None:
        n0 = int(T0 * rs.RATE)
        _played = [frame_at((n + 0.5) / rs.RATE) for n in range(n0, n0 + HOURS * 3600 * rs.RATE)]
    return _played


class PicturesTests(unittest.TestCase):
    def test_the_row_is_whole_and_the_screen_takes_every_picture(self):
        names = sorted(p.name for p in FOLDER.glob('*.jpg'))
        self.assertEqual(names, [f'{n:03d}.jpg' for n in range(rs.COUNT)])
        self.assertLessEqual(rs.COUNT, coolerscreen.LOOP_MOST)
        for name in names:
            jpeg = (FOLDER / name).read_bytes()
            self.assertLessEqual(len(coolerscreen.packets(jpeg)), coolerscreen.PIECES, name)
            with Image.open(FOLDER / name) as img:
                self.assertEqual((img.format, img.mode, img.size), ('JPEG', 'RGB', (480, 480)), name)
                self.assertFalse(img.info.get('progressive') or img.info.get('progression'), name)
                self.assertEqual(img.layer[0][1:3], (2, 2), name)          # 4:2:0: the first plane twice the others
                self.assertEqual([layer[1:3] for layer in img.layer[1:]], [(1, 1), (1, 1)], name)


if __name__ == '__main__':
    unittest.main()

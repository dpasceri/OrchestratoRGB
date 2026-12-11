"""What the deck's screen shows, tried on many made-up inputs (tests/props.py).

The deck takes its screen as one picture of 720 by 384 (deck.py: LCD_W, LCD_H), sent as a
JPEG made from RGB (Deck.lcd_image). Each theme's backdrop is held to that, for any time and
any jump in it, and hands out a picture the caller may draw on (backdrops.py).
Nothing here opens the deck. The backdrops are made once for their class, as the app makes
each once for its life (backdrops.Bank), so every try goes on from where the one before left
them; PROPS_SEED replays the whole run. The other names here are helpers a PC's own tests
import."""
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

from orchestratorgb.devices.deck import backdrops
from orchestratorgb.devices.deck.deck import LCD_H, LCD_W
from tests.props import floats, forall, ints, just, lists, one_of, sampled, steps, text, tuples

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


def tint(n):
    """Frame n's own flat colour: each next frame's differs from it in every channel."""
    return (n * 53 % 256, n * 97 % 256, n * 29 % 256)


if __name__ == '__main__':
    unittest.main()

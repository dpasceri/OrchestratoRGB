"""What the deck's keys show, tried on many made-up inputs (tests/props.py).

The deck takes a key's picture as a JPEG of 160 by 160 (deck.py: KEY_PX, Deck.key_jpeg), made
from an RGB picture (Deck.jpeg): every Time Warp key's picture (warp_keys) is held to that size
and mode for any value its maker takes, holds no state and is the caller's own. Nothing here
opens the deck, a cache folder or the state folder. The other names here are helpers a PC's own
tests import."""
import io
import unittest
import zlib

from PIL import Image, ImageDraw

from orchestratorgb.devices.deck import deck_icons, key_icons, warp_keys, warp_page
from orchestratorgb.devices.deck.deck import KEY_PX, KEYS
from tests.props import booleans, colours, floats, forall, ints, just, lists, one_of, sampled, text, times, tuples

KEY = (KEY_PX, KEY_PX)
SCENES = ('ember', 'beads', 'firefly', 'theme', 'lavalamp', 'a-theme-from-next-year', '')


def opened(jpeg):
    """A JPEG as the deck would show it: (size, mode)."""
    with Image.open(io.BytesIO(jpeg)) as img:
        img.load()
        return img.size, img.mode


def scribbled(img):
    """Draw over a picture, as a caller that owns it may (the deck scales and squeezes them)."""
    ImageDraw.Draw(img).rectangle((0, 0, img.width // 2, img.height // 2), fill=(255, 0, 255))


# -- the loops on the keys (key_icons) ------------------------------------------------------

ICONS = key_icons.THEMES + key_icons.NAMES + key_icons.SCREENS + (key_icons.MONITOR,)


def _loop_property(name):
    @forall(floats(0.0, 1.0), runs=2)
    def test(self, part):
        source = key_icons.load(name)
        self.assertIsNotNone(source, name)
        loop, render = source
        t = (part * loop) % loop                    # anywhere in [0, LOOP_S)
        first = render(t)
        self.assertEqual((first.size, first.mode), (KEY, 'RGB'), (name, t))
        self.assertEqual(render(t).tobytes(), first.tobytes(), (name, t))
    test.__name__ = f'test_the_{name}_loop_is_a_key_picture_of_its_time_alone'
    return test


# -- the players: theme keys, shortcuts, toggles (deck_icons) --------------------------------

def bank():
    """An IconBank made by hand, as tests/test_themes.py makes one: a few frames for every
    loop, ready; it draws nothing and keeps nothing on disk."""
    made = deck_icons.IconBank(start=False)
    for n, name in enumerate(ICONS):
        made.frames[name] = [zlib.compress(Image.new('RGB', KEY, (40 * n % 256, 9 * i, 200)).tobytes())
                             for i in range(1 + n % 5)]
    made.ready.set()
    return made


def passes():
    """The deck's passes: (s since the last, the lights' scene, the engine's time, the keys'
    brightness, keys pressed this pass, the screen saver on)."""
    return lists(tuples(floats(0.0, 1.0), sampled(SCENES), times(), floats(0.0, 1.0),
                        lists(ints(0, KEYS - 1), max_size=2), booleans()), min_size=1, max_size=12)


# -- the Time Warp keys (warp_keys) ----------------------------------------------------------

def warp_calls():
    """One call of warp_keys' five: (its name, its arguments)."""
    light = one_of(just(None), colours(), sampled(SCENES), text(max_size=8))
    frozen = floats(-2.0, 3.0, nan=True, inf=True)
    return one_of(tuples(just('door'), tuples(light, frozen)),
                  tuples(just('swatch'), tuples(colours(), booleans())),
                  tuples(just('off'), tuples(booleans())),
                  tuples(just('back'), just(())),
                  tuples(just('theme'), tuples(one_of(sampled(SCENES), text(max_size=8)), booleans())))


class WarpKeyProps(unittest.TestCase):
    """warp_keys: "Every function returns a 160x160 RGB picture at full brightness and holds
    no state: the same arguments give the same picture, and each call hands out a picture of
    the caller's own, so the caller may keep it or draw on it"; door()'s frozen is "any
    number". Forty tries: after the blades are made once (about 0.3 s) a picture takes a
    millisecond or two."""

    @forall(warp_calls(), runs=40)
    def test_every_key_is_a_new_key_picture_of_its_arguments_alone(self, call):
        name, args = call
        draw = getattr(warp_keys, name)
        first = draw(*args)
        self.assertEqual((first.size, first.mode), (KEY, 'RGB'), call)
        kept = first.tobytes()
        scribbled(first)
        self.assertEqual(draw(*args).tobytes(), kept, call)


# -- the Time Warp page's state (warp_page.Warp) ---------------------------------------------

def warp_events():
    """What the deck's input thread does to the page's state: presses of any key, turns of
    the left dial by any clicks, its press, the page opened; each some time after the last."""
    return lists(one_of(tuples(just('press'), ints(0, KEYS - 1), floats(0.0, 2.0)),
                        tuples(just('turn'), ints(-60, 60), floats(0.0, 0.5)),
                        tuples(just('stood'), just(0), floats(0.0, 0.5)),
                        tuples(just('opened'), just(0), floats(0.0, 0.5))), min_size=1, max_size=25)


def run_warp(events, now):
    """Each Warp the events make, with the time it was made at: [(now, Warp)]."""
    warp, out = warp_page.Warp(), []
    for what, value, gap in events:
        now += gap
        if what == 'press':
            warp = warp.press(value, now)
        elif what == 'turn':
            warp = warp.turned(value)
        elif what == 'stood':
            warp = warp.stood()
        else:
            warp = warp.opened()
        out.append((now, warp))
    return out


# -- the 3D page's stills of the deck (deck_view) --------------------------------------------

class Player:
    """A player as deck_view sees one: its still() of an identity, a picture of any size."""

    def __init__(self, sizes):
        self.sizes = sizes

    def still(self, identity):
        w, h = self.sizes[identity[1] % len(self.sizes)]
        return Image.new('RGB', (w, h), (identity[1] % 256, 80, 160))


def notes():
    """engine.Deck.send's passes as deck_view.note takes them: (s since the last pass, the
    twelve identities, the keys' brightness, the page, the dials)."""
    identity = one_of(just(None), tuples(just('icon'), ints(0, 6)))
    # the left dial as engine.Deck says it: the brightness in percent, or the blades' place
    left = one_of(tuples(just('brightness'), ints(0, 100)), tuples(just('blades'), ints(-warp_page.MOST, warp_page.MOST)))
    dials = one_of(just(None), tuples(left, tuples(just('fans'), ints(0, 100))))
    return lists(tuples(floats(0.0, 0.8), lists(identity, min_size=KEYS, max_size=KEYS), floats(0.0, 1.0),
                        sampled(('main', 'time-warp', 'number-pad')), dials), min_size=1, max_size=12)


# -- the deck pictures' nearest stretch (stretch.py) -------------------------------------------

# the key-sized shapes the app stretches (tests/test_stretch.py has the screen-wide ones, whose
# plain stepping takes a third of a second each)
STRETCHED = (((1, 64), (160, 160)), ((64, 64), (160, 160)), ((7, 5), (21, 35)))


def stretch_sizes():
    side = ints(1, 64)
    return one_of(tuples(tuples(side, side), tuples(side, side)), sampled(STRETCHED))


if __name__ == '__main__':
    unittest.main()

"""THEME's wallpaper for the deck's glass: one picture across the deck's screen and its
twelve keys, for as long as the monitor's wallpaper shows.

THE STARTER: a plain dusk with a few drops that fall. Draw over all of it.

What it shows: THE GLASS HAS A PLACE IN THE ROOM AND THE LIGHTS' CLOCK, so a picture here
can take part in what the lights do. The room table has the deck's glass as a surface
(`room.screens()['deck']`: `at(u, v)` is where a point of this picture is, and `windows`
each part that is seen), and `panel` is handed the show time. The starter's drops take
their light from the wave its lights ride (field.py), where the glass is and at the show's
own time, to show that wiring. Whether a theme's glass joins its lights, and when, is the
theme's own: the picture is whole without them.

This file draws. It decides nothing: when the page opens, what a key does and how the
picture is sent to the deck are wallpaper.py's and panel.py's (orchestratorgb/devices/deck).
Two functions are called from there (tools/theme.py check holds each to what is written here):

    panel(t, show) -> the whole glass, 720 x 1280, RGB
    back_sign()    -> where Back's sign is on its key, 160 x 160, L: white where the sign is

t       seconds since the page opened. The page stays for as long as the wallpaper shows:
        minutes, often hours.
show    the show time: the clock the lights go by (`frame.show` in look.py), tens of millions
        of seconds. What is to be in step with the lights is drawn from it; what belongs to
        the page alone (Back coming in), from t. A file that needs no show time may leave it
        out: `panel(t)` is called with t alone.

The glass (panel.py): the screen is the top 384 rows, all of it seen. Under it each key
is a window, 160 px square, onto the picture: glass.key_box(key) is its box, twelve of
them, three across and four down. What is drawn between the windows is covered by the
keys' frame and shows only as a glow at a key's edge.

What holds for every picture here:

- Back is always there and always plain to see. It is key 9 (wallpaper.BACK), bottom
  left, and its sign is drawn where back_sign() says: from half a second after the page
  opens the check measures the sign against the rest of its key, at many moments.
- The same t and show give the same picture, to the pixel: no clock is read and no dice
  are rolled here. Motion comes from the two alone.
- Only what changes between two frames is sent to the deck, in parts cut on a 48 px
  grid, each at least 1 KB. The deck's line takes about 1,000 KB a second, and a picture
  may use all of it: the check adds up what a deck would be sent and fails over 1,000 KB a
  second. What changes more than the line takes reaches the deck as fewer pictures a
  second; `python3 tools/wallview.py` says both numbers.
- panel() is drawn 30 times a second beside the lights' own loop: the check fails where
  the quickest of twelve takes 16 ms. What is made once (on the first call) may take
  longer: the check fails at 5 s of work.
- A picture handed over is the caller's: each call makes its own, and a picture kept
  here is never the one handed over.
- Nothing is kept between calls but pictures made once, on the first call: never a
  picture a frame or a moment. The check draws hundreds of frames and counts what this
  file holds, and what is kept may come to 96 MB of pictures at most.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ...devices.deck import panel as glass
from .. import room
from ..looks import PLACES
from .field import along, wave

BACK = 9                        # wallpaper.BACK: the key Back is on
DROPS = 8
LEVELS = 8
SIGN = (226, 208, 255)          # Back's sign
DIM = [v * 35 // 100 for v in range(256)] * 3   # and how far its key is dimmed behind it
_KEPT = {}


def _noise(n):
    """0..1, the same for the same n: no dice."""
    n = (n * 2654435761) & 0xFFFFFFFF
    n ^= n >> 15
    return ((n * 2246822519) & 0xFFFFFFFF) / 0xFFFFFFFF


def _dots():
    """A soft round light, 28 px across, at eight strengths: what every moving light is pasted through."""
    dots = _KEPT.get('dots')
    if dots is None:
        dot = ImageChops.invert(Image.radial_gradient('L')).resize((28, 28))
        dot = dot.point([v * v // 255 for v in range(256)])     # round, with a soft edge
        dots = _KEPT['dots'] = [dot.point([v * (level + 1) // LEVELS for v in range(256)]) for level in range(LEVELS)]
    return dots


def _sign():
    sign = _KEPT.get('sign')
    if sign is None:
        sign = _KEPT['sign'] = Image.new('L', (160, 160))
        draw = ImageDraw.Draw(sign)
        draw.polygon(((38, 80), (84, 40), (84, 120)), fill=255)
        draw.rectangle((84, 68, 122, 92), fill=255)
    return sign


def back_sign():
    """Where Back's sign is on its key: white on black, 160 x 160."""
    return _sign().copy()


def _back(img):
    """Back, over whatever is behind it: its key dimmed, and the sign in the theme's light."""
    left, top, right, bottom = glass.key_box(BACK)
    key = img.crop((left, top, right, bottom)).point(DIM)
    key.paste(SIGN, (0, 0), _sign())
    img.paste(key, (left, top))


def _base():
    """The still part: a violet dusk, lighter above. Made once."""
    img = _KEPT.get('base')
    if img is None:
        column = Image.new('RGB', (1, glass.H))
        for y in range(glass.H):
            share = (1.0 - y / (glass.H - 1)) ** 1.8
            column.putpixel((0, y), (round(8 + 62 * share), round(5 + 20 * share), round(18 + 112 * share)))
        img = column.resize((glass.W, glass.H))
        glow = Image.new('L', (glass.W, glass.H))
        ImageDraw.Draw(glow).ellipse((110, -260, 610, 240), fill=140)
        img = _KEPT['base'] = Image.composite(Image.new('RGB', img.size, (150, 96, 255)), img,
                                              glow.filter(ImageFilter.GaussianBlur(90)))
    return img


def _far():
    """How far along the room's wave the glass stands (field.along): at its middle where the
    room table has the deck's glass, else where the PC's build puts the keyboard. Made once."""
    far = _KEPT.get('far')
    if far is None:
        deck = room.screens().get('deck')
        far = _KEPT['far'] = along(deck.middle if deck is not None else PLACES.get('keys', (0.0, 0.0, 0.0)))
    return far


def panel(t, show):
    """The whole glass t seconds into the page, at show time `show`."""
    img = _base().copy()
    dots = _dots()
    swell = 0.35 + 0.65 * wave(show, _far())            # the room's wave, where the glass is
    for drop in range(DROPS):
        fall = (t / (7.0 + 5.0 * _noise(drop * 5 + 1)) + _noise(drop * 5 + 2)) % 1.0
        x = 70 + 580 * _noise(drop * 5 + 3)
        level = int(LEVELS * swell * max(0.0, math.sin(math.pi * fall)) ** 0.5 * 0.999)
        img.paste((168, 150, 255), (round(x) - 14, round(40 + 1180 * fall * fall) - 14), dots[level])
    _back(img)
    return img

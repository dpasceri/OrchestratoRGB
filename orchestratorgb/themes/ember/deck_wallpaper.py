"""Ember's wallpaper for the deck's glass, and nothing but pictures.

This file draws. It decides nothing: when the page opens, what a key does and how the
picture is sent to the deck are wallpaper.py's and panel.py's (orchestratorgb/devices/deck).
Two functions are called from there, and a test holds each to what is written here
(tests/test_deck_wallpaper_ember.py, by tests/wallpaper_art.py and tests/art_fence.py):

    panel(t)       -> the whole glass at t seconds, 720 x 1280, RGB
    back_sign()    -> where Back's sign is on its key, 160 x 160, L: white where the sign is

t       seconds since the page opened. The page stays for as long as the screen saver
        shows: minutes, often hours.

The glass (panel.py): the screen is the top 384 rows, all of it seen. Under it each key
is a window, 160 px square, onto the picture: glass.key_box(key) is its box, twelve of
them, three across and four down. What is drawn between the windows is covered by the
keys' frame and shows only as a glow at a key's edge.

What holds for every picture here:

- Back is always there and always plain to see. It is key 9 (wallpaper.BACK), bottom
  left, and its sign is drawn where back_sign() says: from half a second after the page
  opens the test measures the sign against the rest of its key, at many moments.
- The same t gives the same picture, to the pixel: no clock is read and no dice are
  rolled here. Motion comes from t alone.
- Only what changes between two frames is sent to the deck, for as long as the page
  shows, in parts cut on a 48 px grid, each at least 1 KB. A picture of which a little
  moves costs the deck little; one that changes everywhere each frame fills its line for
  hours. The test adds up what a deck would be sent and fails over 600 KB a second, about
  what its usual screen costs it; `python3 tools/wallview.py` says the number.
- panel() is drawn 30 times a second beside the lights' own loop: the test fails where
  the quickest of twelve takes 16 ms. What is made once (on the first call) may take
  longer: the test fails at 2.5 s of work.
- A picture handed over is the caller's: each call makes its own, and a picture kept
  here is never the one handed over.
- This file has `import math`, `from PIL import` Pillow's parts that draw (Image,
  ImageDraw, ImageFilter, ImageChops, ImageOps, ImageEnhance, ImageColor, ImageStat),
  and `from ...devices.deck import panel as glass` for the boxes, all at its top, and
  nothing else. A module is only ever used as `module.name`, and of each only the names
  that draw: tests/art_fence.py's MAY lists them, and a name a drawing needs that is not
  there is added there by whoever keeps the fence, never reached another way. No words
  are drawn. No file is opened, nothing is started, there is no class, try, with, while
  or global, and no attribute that begins with an underscore.
- Nothing is kept between calls but pictures made once, on the first call: never a
  picture a frame or a moment. The test draws hundreds of frames and counts what this
  file holds, and what is kept may come to 48 MB of pictures at most.

The look that stands here is a plain one, to be drawn over: the dark of a hearth, warm from below, and a few
sparks that rise.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ...devices.deck import panel as glass

BACK = 9                        # wallpaper.BACK: the key Back is on
SPARKS = 9
LEVELS = 8
SIGN = (255, 214, 160)          # Back's sign
DIM = [v * 35 // 100 for v in range(256)] * 3   # and how far its key is dimmed behind it
_KEPT = {}


def _noise(n):
    """0..1, the same for the same n: no dice."""
    n = (n * 2654435761) & 0xFFFFFFFF
    n ^= n >> 15
    return ((n * 2246822519) & 0xFFFFFFFF) / 0xFFFFFFFF


def _dots():
    """A soft round light, 24 px across, at eight strengths: what every moving light is pasted through."""
    dots = _KEPT.get('dots')
    if dots is None:
        dot = ImageChops.invert(Image.radial_gradient('L')).resize((24, 24))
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
    """The still part: dark above, an ember's glow from below. Made once."""
    img = _KEPT.get('base')
    if img is None:
        column = Image.new('RGB', (1, glass.H))
        for y in range(glass.H):
            share = (y / (glass.H - 1)) ** 2.2
            column.putpixel((0, y), (round(6 + 150 * share), round(3 + 38 * share), round(2 + 4 * share)))
        img = column.resize((glass.W, glass.H))
        glow = Image.new('L', (glass.W, glass.H))
        ImageDraw.Draw(glow).ellipse((60, 1040, 660, 1520), fill=150)
        img = _KEPT['base'] = Image.composite(Image.new('RGB', img.size, (255, 120, 20)), img,
                                              glow.filter(ImageFilter.GaussianBlur(90)))
    return img


def panel(t):
    """The whole glass at t seconds."""
    img = _base().copy()
    dots = _dots()
    for spark in range(SPARKS):
        rise = (t / (9.0 + 6.0 * _noise(spark * 7 + 1)) + _noise(spark * 7 + 2)) % 1.0
        x = 80 + 560 * _noise(spark * 7 + 3) + 18 * math.sin(t * 0.7 + spark)
        level = int(LEVELS * max(0.0, math.sin(math.pi * rise)) ** 0.6 * 0.999)
        img.paste((255, 190, 90), (round(x) - 12, round(1240 - 820 * rise) - 12), dots[level])
    _back(img)
    return img

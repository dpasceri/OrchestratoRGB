"""The dictation page's pictures, and nothing but pictures.

This file draws. It decides nothing: when the page opens, what a key does, where the
numbers come from and how they are sent to the deck are dictation.py's and panel.py's.
Three functions are called from there, and a test holds each to what is written here
(tests/test_dictation_art.py):

    panel(theme, levels, peaks, loud, state, t, age) -> the whole glass, 720 x 1280, RGB
    door(theme)                                      -> the key that starts a dictation, 160 x 160, RGB
    back_sign()                                      -> where Back's sign is on its key, 160 x 160, L

theme   'ember', 'beads' or 'firefly': the look the lights wear. For a theme this file
        has no look of (a theme of a PC's own), its two colours in the name's place:
        ((r, g, b), (r, g, b)), the bars' foot and their top, drawn as COLORS' are.
levels  24 numbers, 0..1: how loud each band of the voice is now, low pitch first. A
        band rises at once and falls over about a fifth of a second.
peaks   24 numbers, 0..1: each band's highest lately; it stays a moment, then falls.
loud    0..1: the whole voice.
state   'starting' until the service listens (levels are all 0 then), then 'listening'.
t       seconds since the page opened.
age     seconds since `state` began.

The glass (panel.py): the screen is the top 384 rows, all of it seen. Under it each key
is a window, 160 px square, onto the picture: panel.key_box(key) is its box, twelve of
them, three across and four down. What is drawn between the windows is covered by the
keys' frame and shows only as a glow at a key's edge.

What holds for every picture here:

- Back is always there and always plain to see. It is the key dictation.BACK, and its
  sign is drawn where back_sign() says, whatever the bars do behind it: the test lights
  every band to every height and measures the sign against what is round it.
- The same numbers give the same picture, to the pixel: no clock is read and no dice
  are rolled here. Motion comes from t, age and the numbers.
- Only what changes between two frames is sent to the deck, and the deck takes about a
  megabyte a second. A picture of which a little moves each frame runs at 30 a second;
  one that changes everywhere each frame (a moving background, grain, a flash of the
  whole glass) drops to about 13. `python3 tools/talkview.py` says how many a look gets.
- panel() is drawn 30 times a second beside the lights' own loop: tools/talkview.py
  says how long one takes, and the test fails where the quickest of twelve takes 20 ms.
- A picture handed over is the caller's: each call makes its own, and a picture kept
  here (the bars at full height, a key's sign) is never the one handed over.
- This file has `import math`, `from PIL import` Pillow's parts that draw (Image,
  ImageDraw, ImageFilter, ImageChops, ImageOps, ImageEnhance, ImageColor, ImageStat),
  and `from . import panel as glass` for the boxes, all at its top, and nothing else.
  A module is only ever used as `module.name`, and of each only the names that draw:
  tests/art_fence.py's MAY lists them, and a name a drawing needs that is not there
  is added there by whoever keeps the fence, never reached another way. No words are drawn. No
  file is opened, nothing is started, there is no class, try, with, while or global,
  and no name or attribute that begins with an underscore but this file's own.
- Nothing is kept between calls but pictures made once (the bars at full height, a
  key's sign, each once a theme): never what a call was handed, and never a picture
  a frame. The test draws hundreds of frames and counts what this file holds.

The look that stands here is a plain one, to be drawn over.
"""
import math

from PIL import Image, ImageDraw

from . import panel as glass

BARS = 12                       # two bands a bar
BACK = 9                        # dictation.BACK: the key Back is on
BAR_W, BAR_GAP = 32, 8          # four bars across a key's window
FOOT = glass.key_box(BACK)[3]   # the bars stand on the bottom edge of the bottom row
HEAD = 16                       # and reach to here at their highest
COLORS = {'ember': ((255, 64, 0), (255, 196, 60)),
          'beads': ((138, 34, 224), (90, 170, 255)),
          'firefly': ((70, 200, 10), (236, 255, 150))}
_FULL, _SIGN, _DOOR = {}, [], {}


def _colours(theme):
    """The bars' two colours, foot and top: the theme's here, or the two handed in its place."""
    return COLORS[theme] if theme in COLORS else theme


def _bar_x(bar):
    """The left edge of bar: four in each column of keys, inside the keys' windows."""
    column, place = divmod(bar, 4)
    return glass.key_box(column)[0] + 4 + place * (BAR_W + BAR_GAP)


def _full(theme):
    """Every bar at its highest, in the theme's colours from the foot to the head: the
    picture the bars are cut out of."""
    img = _FULL.get(theme)
    if img is None:
        low, high = _colours(theme)
        column = Image.new('RGB', (1, glass.H))
        for y in range(glass.H):
            share = max(0.0, min(1.0, (FOOT - y) / (FOOT - HEAD)))
            column.putpixel((0, y), tuple(round(a + (b - a) * share) for a, b in zip(low, high)))
        img = _FULL[theme] = column.resize((glass.W, glass.H))
    return img


def back_sign():
    """Where Back's sign is on its key: white on black, 160 x 160."""
    if not _SIGN:
        sign = Image.new('L', (160, 160))
        draw = ImageDraw.Draw(sign)
        draw.polygon(((34, 80), (84, 36), (84, 124)), fill=255)
        draw.rectangle((84, 66, 126, 94), fill=255)
        _SIGN.append(sign)
    return _SIGN[0].copy()


def panel(theme, levels, peaks, loud, state, t, age):
    """The whole glass for these numbers."""
    if state == 'starting':             # nothing is heard yet: the bars wait, breathing low
        levels = peaks = (0.02 + 0.012 * math.sin(t * 4.0),) * len(levels)
    reach = FOOT - HEAD
    mask = Image.new('L', (glass.W, glass.H))
    draw = ImageDraw.Draw(mask)
    marks = []
    for bar in range(BARS):
        x = _bar_x(bar)
        level = max(levels[2 * bar], levels[2 * bar + 1])
        peak = max(peaks[2 * bar], peaks[2 * bar + 1])
        draw.rectangle((x, FOOT - max(4, round(level * reach)), x + BAR_W - 1, FOOT - 1), fill=255)
        marks.append((x, FOOT - max(4, round(peak * reach)) - 8))
    img = Image.composite(_full(theme), Image.new('RGB', (glass.W, glass.H)), mask)
    draw = ImageDraw.Draw(img)
    for x, y in marks:
        draw.rectangle((x, y, x + BAR_W - 1, y + 3), fill=(255, 255, 255))
    # Back: the bars go on behind it, dimmed, and its sign stands over them
    left, top, right, bottom = glass.key_box(BACK)
    behind = img.crop((left, top, right, bottom)).point([v * 3 // 10 for v in range(256)] * 3)
    behind.paste((255, 255, 255), (0, 0), back_sign())
    img.paste(behind, (left, top))
    return img


def door(theme):
    """The key on the main page that starts a dictation: five bars in the theme's colours."""
    img = _DOOR.get(theme)
    if img is None:
        low, high = _colours(theme)
        img = Image.new('RGB', (160, 160), (8, 8, 10))
        draw = ImageDraw.Draw(img)
        for at, height in enumerate((36, 72, 104, 60, 44)):
            share = height / 104
            draw.rectangle((26 + at * 23, 132 - height, 42 + at * 23, 132),
                           fill=tuple(round(a + (b - a) * share) for a, b in zip(low, high)))
        _DOOR[theme] = img
    return img.copy()

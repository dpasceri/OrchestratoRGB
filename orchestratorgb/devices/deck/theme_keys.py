"""The plain pictures on the deck's theme page (theme_menu.py says which key is which).

A theme's key on the page is the theme's own picture, the one in its folder
(themes/<theme>/deck_key.py), played by theme_page.py. What is here is the rest:

    back()                      leave the page
    earlier()                   to the nine themes before these
    later()                     to the next nine
    empty()                     a place nothing stands in: a dark key
    plain(name, rgb, chosen)    a theme that brings no picture of its own, or whose picture
                                is not drawn yet: its name under a light of its key's colour

Back is an arrow that turns back on itself, over the word BACK. It is not the plain arrow
the other pages leave by: here that one stood between the two that turn the sheet and
read as a third of them. Those two are arrowheads with no shaft.

Every function returns a 160x160 RGB picture at full brightness and holds no state: the
same arguments give the same picture, and each call hands out a picture of the caller's
own, as warp_keys' do.
"""
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import warp_keys
from .gauges import font
from .warp_keys import C, NIGHT, PLAIN, RESTING, SIZE, _chosen, _glyph, _level, _stroke, _tint, _word

HEAD = 32.0                 # an arrowhead's reach each way from its point, in key pixels
LIGHT_Y, LIGHT_R = 60.0, 27.0       # a plain theme's light: its middle and its radius
NAME_Y = 139                # the baseline of the name under it (warp_keys.WORD_Y)
NAME_WIDE = 140.0           # the name is at most this wide: its letters shrink until it fits
NAME_SIZES = (23, 21, 19, 17, 15, 13, 11)

# Back's sign, in key pixels: the line it leaves by, with its arrowhead on the left; the turn
# at its right end (centre x, y, radius, from, to in degrees); the short line the turn comes from
TURN = (((48.0, 76.0), (100.0, 76.0)), ((48.0, 76.0), (67.0, 57.0)), ((48.0, 76.0), (67.0, 95.0)),
        ((100.0, 38.0), (80.0, 38.0)))
TURN_ARC = (100.0, 57.0, 19.0, -90, 90)
TURN_W = 11.0               # its line's weight: the power mark's on the Time Warp page


def back():
    """Leave the page: an arrow that turns back on itself, and the word under it."""
    return _back().copy()


@lru_cache(maxsize=1)
def _back():
    img = _glyph(_stroke(TURN, TURN_W, (TURN_ARC,)))
    _word(img, 'BACK', 25, 5.0)
    return _level(img, 0.85)


def _head(point, way):
    """An arrowhead whose point is at x = point, opening toward `way` (-1 the left, 1 the right)."""
    return _level(_glyph(_stroke((((point - way * HEAD, C - HEAD), (point, C)),
                                  ((point, C), (point - way * HEAD, C + HEAD))))), 0.85)


def earlier():
    """To the sheet before: an arrowhead pointing left."""
    return _earlier().copy()


def later():
    """To the next sheet: an arrowhead pointing right."""
    return _later().copy()


@lru_cache(maxsize=1)
def _earlier():
    return _head(C - HEAD / 2, -1)


@lru_cache(maxsize=1)
def _later():
    return _head(C + HEAD / 2, 1)


def empty():
    """A key nothing stands in."""
    return Image.new('RGB', (SIZE, SIZE), NIGHT)


def plain(name, rgb, chosen):
    """A theme with no picture of its own: a round light in its key's colour, and its name
    under it. chosen: it is the theme the lights are on, so it stands in the bright frame
    the Time Warp page's chosen key has."""
    return _plain(str(name), tuple(rgb), bool(chosen)).copy()


@lru_cache(maxsize=64)
def _plain(name, rgb, chosen):
    spot = Image.new('L', (SIZE, SIZE), 0)
    ImageDraw.Draw(spot).ellipse((C - LIGHT_R, LIGHT_Y - LIGHT_R, C + LIGHT_R, LIGHT_Y + LIGHT_R), fill=255)
    img = Image.new('RGB', (SIZE, SIZE), NIGHT)
    img = ImageChops.add(img, _tint(spot.filter(ImageFilter.GaussianBlur(11.0)), rgb, 0.6))
    img.paste(_tint(spot.filter(ImageFilter.GaussianBlur(1.2)), rgb), (0, 0), spot.filter(ImageFilter.GaussianBlur(1.2)))
    _name(img, name.upper())
    return _chosen(img, rgb) if chosen else _level(img, RESTING)


def _name(img, letters):
    """The name under the light: heavy, spaced and centred as the Time Warp page's words are,
    in the largest of NAME_SIZES at which it is no wider than NAME_WIDE."""
    draw = ImageDraw.Draw(img)
    for size in NAME_SIZES:
        face, gap = font(size, 100, 800), size * 0.15
        widths = [draw.textlength(ch, font=face) for ch in letters]
        wide = sum(widths) + gap * (len(letters) - 1)
        if wide <= NAME_WIDE:
            break
    x = (SIZE - wide) / 2
    for ch, w in zip(letters, widths):
        draw.text((x, NAME_Y), ch, font=face, fill=PLAIN, anchor='ls')
        x += w + gap


def warm():
    """Make the page's plain pictures now, off the deck's thread, so no key waits for one."""
    _earlier()
    _later()
    _back()

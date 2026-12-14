"""The number pad page's key pictures (numpad.py plays them): one family a
theme, each in its theme's folder (themes/<theme>/pad_keys.py), drawn by
picture(label); sign(label) is the
lit sign alone, which the tests measure against the sizes below.

The families match the theme: every other key of the deck is the theme's own.

A label is a key's sign: '0' to '9' and '.', the keys that type; 'back', the
key that leaves the page; 'door', the key on the main page that opens it. A
family draws all thirteen as steady 160 x 160 pictures at full brightness;
numpad.py scales them by the deck's brightness and squeezes them under a press.
A family that fails is told once and plain() stands in for it, so a broken
picture never leaves the owner a pad they cannot read.

A theme of a PC's own (themes/own.py) has a family too, so its pad never wears
another theme's colours: the one its folder brings (pad_keys.py there, held to
what a project theme's is), and where it brings none, or its own fails, the
family made here from its two colours (tinted). Any other scene with no family
gets DEFAULT's.
"""
from functools import lru_cache
import importlib
import threading
import traceback

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .gauges import FONT, FONT_FALLBACK
from ...themes import own

SIZE = 160
LABELS = tuple('0123456789') + ('.', 'back', 'door')
STYLES = ('ember', 'beads', 'firefly')
DEFAULT = 'beads'
OWN = {theme.name: theme for theme in own.live()}       # this PC's own themes: each has a family, its own or the one made here
BROUGHT = own.having('pad_keys.py')                     # ... and those of them whose folder brings its family

# How big every family's digits stand, so the pad and the key that opens it are
# the same size whatever the theme, each family keeping its own look. Key px, of
# the lit digit itself (its fire, candy or
# pen included), measured on a flat-topped digit such as 1: a round one may
# stand a few px taller, as type does. Each family turns these into its own
# drawing's numbers; tests/test_numpad.py measures them.
DIGIT_H = 96            # a digit of the page
DOOR_H = 60             # a digit of the 123 on the main page's key
DOOR_W = (104, 116)     # that 123 from the 1's left to the 3's right: each family's letters are its own
DOOR_Y = 78             # the 123's middle, px from the key's top

_kept = {}              # (style, label) -> its picture, made once
_failed = set()         # the families that failed, each told once
_warming = []


def style(scene):
    """The family the lights' scene gets."""
    return scene if scene in STYLES or scene in OWN else DEFAULT


def picture(scene, label):
    """label's picture in the scene's family: a new 160 x 160 RGB image."""
    if label not in LABELS:
        raise KeyError(label)
    key = (style(scene), label)
    img = _kept.get(key)
    if img is None:
        img = _kept[key] = _make(*key)
    return img.copy()


def _make(name, label):
    mine = OWN.get(name)
    try:
        if mine is not None and name not in BROUGHT:
            return tinted(label, *own.two(mine))
        img = importlib.import_module(f"{__name__.split('.')[0]}.themes.{name}.pad_keys").picture(label)
        if img.mode != 'RGB':
            img = img.convert('RGB')
        if img.size != (SIZE, SIZE):
            img = img.resize((SIZE, SIZE), Image.LANCZOS)
        return img
    except Exception:
        if name not in _failed:
            _failed.add(name)
            traceback.print_exc()
        try:                            # a theme of a PC's own whose family failed keeps its colours
            return plain(label) if mine is None or name not in BROUGHT else tinted(label, *own.two(mine))
        except Exception:
            return plain(label)


@lru_cache(maxsize=None)
def _font(size):
    try:
        font = ImageFont.truetype(FONT, size)
        try:
            font.set_variation_by_axes([82, 800])
        except Exception:
            pass
        return font
    except OSError:
        return ImageFont.truetype(FONT_FALLBACK, round(size * 0.85))


def plain(label):
    """The stand-in for a family that failed: a white sign on a dark key."""
    s = 4
    img = Image.new('RGB', (SIZE * s, SIZE * s), (10, 11, 14))
    draw = ImageDraw.Draw(img)
    white = (232, 236, 244)
    if label == 'back':
        for a, b in (((112, 80), (50, 80)), ((78, 51), (49, 80)), ((49, 80), (78, 109))):
            draw.line([(a[0] * s, a[1] * s), (b[0] * s, b[1] * s)], fill=white, width=12 * s)
    else:
        text = '123' if label == 'door' else label
        font = _font((60 if label == 'door' else 112) * s)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        draw.text(((SIZE * s - right - left) / 2, (SIZE * s - bottom - top) / 2), text, font=font, fill=white)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


# -- the family made from a theme's two colours -------------------------------------
TINT_S = 4                      # its signs are drawn this many times larger, for their edges
TINT_WIDE = 114                 # its 123 from the 1's left to the 3's right, key px (inside DOOR_W)
ARROW = (((114, 80), (48, 80)), ((77, 51), (48, 80)), ((48, 80), (77, 109)))    # Back's arrow, key px
ARROW_W = 18                    # its stroke, across
DOT_R, DOT_Y = 13, 115          # the full stop: a dot on the digits' line


def _sized(height):
    """The font with its flat digits `height` key px tall, at TINT_S times the key."""
    _, top, _, bottom = _font(1000).getbbox('1', anchor='ls')
    return _font(round(1000 * height * TINT_S / (bottom - top)))


@lru_cache(maxsize=None)
def _tinted_sign(label):
    s = TINT_S
    mask = Image.new('L', (SIZE * s, SIZE * s))
    draw = ImageDraw.Draw(mask)
    if label == 'back':
        for a, b in ARROW:
            draw.line([(a[0] * s, a[1] * s), (b[0] * s, b[1] * s)], fill=255, width=ARROW_W * s)
            for x, y in (a, b):
                draw.ellipse(((x - ARROW_W / 2) * s, (y - ARROW_W / 2) * s, (x + ARROW_W / 2) * s, (y + ARROW_W / 2) * s), fill=255)
    elif label == '.':
        draw.ellipse(((SIZE / 2 - DOT_R) * s, (DOT_Y - DOT_R) * s, (SIZE / 2 + DOT_R) * s, (DOT_Y + DOT_R) * s), fill=255)
    else:
        height, middle = (DOOR_H, DOOR_Y) if label == 'door' else (DIGIT_H, SIZE / 2)
        font, inks = _sized(height), []
        for ch in '123' if label == 'door' else label:  # each digit placed by its own ink
            probe = Image.new('L', (SIZE * s, SIZE * s))
            ImageDraw.Draw(probe).text((SIZE * s // 4, SIZE * s // 2), ch, font=font, fill=255, anchor='ls')
            left, _, right, _ = probe.getbbox()
            inks.append((ch, left - SIZE * s // 4, right - left))
        ink = sum(width for _, _, width in inks)
        gap = (TINT_WIDE * s - ink) / 2 if label == 'door' else 0
        x = SIZE * s / 2 - (ink + gap * (len(inks) - 1)) / 2
        for ch, left, width in inks:
            draw.text((x - left, (middle + height / 2) * s), ch, font=font, fill=255, anchor='ls')
            x += width + gap
    return mask.resize((SIZE, SIZE), Image.LANCZOS)


def tinted_sign(label):
    """The lit sign alone of the family made from two colours: white on black, to the
    sizes at the top, as each theme's own sign() is."""
    if label not in LABELS:
        raise KeyError(label)
    return _tinted_sign(label).copy()


def tinted(label, key, accent):
    """label's picture in the family made from a theme's two colours (own.two): the
    sign lit from the theme's second colour at its top down to its key's colour at its
    foot, the key's colour glowing round it on a dark key. Plain, steady, and drawn to
    the sizes every family's digits have."""
    sign = tinted_sign(label)
    _, top, _, bottom = sign.getbbox()
    lit = Image.new('RGB', (1, SIZE))
    for y in range(SIZE):
        share = max(0.0, min(1.0, (y - top) / max(1, bottom - 1 - top)))
        lit.putpixel((0, y), tuple(round(a + (k - a) * share) for a, k in zip(accent, key)))
    img = Image.new('RGB', (SIZE, SIZE), tuple(round(5 + 0.04 * c) for c in key))
    glow = sign.filter(ImageFilter.GaussianBlur(9)).point(lambda v: v * 2 // 5)
    img.paste(tuple(key), (0, 0), glow)
    img.paste(lit.resize((SIZE, SIZE)), (0, 0), sign)
    return img


def warm():
    """Make every family's pictures on a helper thread, once, so the page's
    first flip does not wait for them (engine.Deck starts it)."""
    if not _warming:
        _warming.append(threading.Thread(target=_warm, name='pad-keys', daemon=True))
        _warming[0].start()


def _warm():
    try:
        for name in STYLES + tuple(OWN):
            for label in LABELS:
                picture(name, label)
    except Exception:
        traceback.print_exc()

"""The number pad page's key pictures (numpad.py plays them): one family a
theme, each in its theme's folder (themes/<theme>/pad_keys.py), drawn by
picture(label); sign(label) is the
lit sign alone, which the tests measure against the sizes below.

The families match the theme: every other key of the deck is the theme's own.

A label is a key's sign: '0' to '9' and '.', the keys that type; 'back', the
key that leaves the page; 'door', the key on the main page that opens it. A
family draws all thirteen as steady 160 x 160 pictures at full brightness;
numpad.py scales them by the deck's brightness and squeezes them under a press.
A scene with no family of its own gets DEFAULT's, as the screen saver key does
(controls.screen_icon). A family that fails is told once and plain() stands in
for it, so a broken picture never leaves the owner a pad they cannot read.
"""
from functools import lru_cache
import importlib
import threading
import traceback

from PIL import Image, ImageDraw, ImageFont

from .gauges import FONT, FONT_FALLBACK

SIZE = 160
LABELS = tuple('0123456789') + ('.', 'back', 'door')
STYLES = ('ember', 'beads', 'firefly')
DEFAULT = 'beads'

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
    return scene if scene in STYLES else DEFAULT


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
    try:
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


def warm():
    """Make every family's pictures on a helper thread, once, so the page's
    first flip does not wait for them (engine.Deck starts it)."""
    if not _warming:
        _warming.append(threading.Thread(target=_warm, name='pad-keys', daemon=True))
        _warming[0].start()


def _warm():
    try:
        for name in STYLES:
            for label in LABELS:
                picture(name, label)
    except Exception:
        traceback.print_exc()

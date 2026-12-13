"""The deck's whole glass as one picture, of which only what changed is sent.

The screen and the keys are one 720x1280 panel (deck.py): the screen is its top 384
rows, and each key is a window onto a 160 px square of the rest. A page that draws on
all of it (the dictation page) makes a whole picture a frame, and this file sends the
deck the parts of it that differ from what the deck shows.

Why parts: the deck takes about a megabyte of JPEG a second, over all its pictures
together, and a whole panel is some 80 kilobytes, so whole panels come to about 13 a
second. A picture of which a little moves each frame goes at 30.

How: the two pictures are compared tile by tile (16 px squares), the changed tiles of
each 48 px column are gathered into parts, neighbouring columns' parts that reach about
as high and as low become one, and each part is one region write (deck.Deck.lcd_jpeg).
A part is cut on the 16 px grid a JPEG is made of, so its pixels are the ones it would
have in the whole picture, and two parts side by side show no seam. No part crosses the
line between the screen and the keys: a write stays in one of the two.

Where each key's window is: `key_box`. Worked out from the sizes (four rows of a key
and the strip under it, 224 px, fill the 896 rows under the screen exactly, and three
columns of them stand in the middle of the 720), so the windows may be a few pixels off
until they have been seen on a deck. The strips between the windows are covered by the
keys' frame and show only as a glow at a key's edge.

Pillow and the standard library; no device is opened here.
"""
from PIL import ImageChops

from .deck import COLS, KEY_PX, KEYS, LCD_H, LCD_W, PANEL_H, Deck

W, H = LCD_W, PANEL_H
SCREEN = (0, 0, LCD_W, LCD_H)           # the screen's box on the panel
CELL = 224                              # a key and the strip beside it: 160 + 64
KEY_X0 = (W - (COLS * CELL - (CELL - KEY_PX))) // 2    # 56: the three columns stand in the middle
KEY_Y0 = LCD_H + (CELL - KEY_PX) // 2                  # 416: half a strip under the screen

TILE = 16               # px: the pictures are compared in squares of this, a JPEG's own grid
STRIP = 3               # tiles: the changed tiles are gathered a column of this width at a time
BRIDGE = 2              # tiles: changed tiles of a column no further apart than this are one part
NEAR = 4                # tiles: parts of neighbouring columns whose tops and bottoms are this close are one
COLS_T, ROWS_T = W // TILE, H // TILE
ZONES = ((0, LCD_H // TILE), (LCD_H // TILE, ROWS_T))      # tile rows: the screen, and under it
_ANY = [0] + [255] * 255


def key_box(key):
    """The box of key's window on the panel: (left, top, right, bottom)."""
    if not 0 <= key < KEYS:
        raise ValueError(f'no key {key}')
    x, y = KEY_X0 + key % COLS * CELL, KEY_Y0 + key // COLS * CELL
    return x, y, x + KEY_PX, y + KEY_PX


def tiles(new, old):
    """One byte a tile, row by row: not zero where the two pictures differ."""
    r, g, b = ImageChops.difference(new, old).split()
    return ImageChops.lighter(ImageChops.lighter(r, g), b).point(_ANY).reduce(TILE).tobytes()


def boxes(changed):
    """The parts to send for `changed` (tiles()): boxes (left, top, right, bottom) in px that
    together cover every changed tile, each on the tile grid and each in one zone."""
    done, open_ = [], []
    for strip in range(0, COLS_T, STRIP):
        found = []
        for top, bottom in ZONES:
            start = last = None
            for row in range(top, bottom):
                at = row * COLS_T + strip
                if any(changed[at:at + STRIP]):
                    if start is None:
                        start = row
                    last = row
                elif start is not None and row - last > BRIDGE:
                    found.append([strip, strip + STRIP, start, last + 1, top])
                    start = None
            if start is not None:
                found.append([strip, strip + STRIP, start, last + 1, top])
        still_open = []
        for part in found:
            for other in open_:
                if (other[4] == part[4] and other[1] == strip and abs(other[2] - part[2]) <= NEAR
                        and abs(other[3] - part[3]) <= NEAR):
                    other[1], other[2], other[3] = part[1], min(other[2], part[2]), max(other[3], part[3])
                    open_.remove(other)
                    still_open.append(other)
                    break
            else:
                still_open.append(part)
        done.extend(open_)
        open_ = still_open
    done.extend(open_)
    return [(left * TILE, top * TILE, min(right, COLS_T) * TILE, bottom * TILE) for left, right, top, bottom, _ in done]


class Panel:
    """What the deck's glass shows, as the last whole picture sent, and the next one's
    changed parts sent. One a deck (engine.Deck), used by one thread."""

    def __init__(self):
        self.shown = None

    def forget(self):
        """The glass shows something else now: the next picture goes whole."""
        self.shown = None

    def parts(self, img):
        """The boxes of img to send: both zones whole after forget(), else what changed."""
        if img.size != (W, H) or img.mode != 'RGB':
            raise ValueError(f'the panel takes a {W}x{H} RGB picture, not {img.size[0]}x{img.size[1]} {img.mode}')
        shown = self.shown
        if shown is None:
            return [(0, top * TILE, W, bottom * TILE) for top, bottom in ZONES]
        return boxes(tiles(img, shown))

    def send(self, deck, img, jpeg=Deck.jpeg):
        """Send img's changed parts to `deck` (its lcd_jpeg); img is then what it shows, and
        must not be drawn on afterwards. The bytes of JPEG that went. A write that fails
        raises, and the next picture then goes whole."""
        parts = self.parts(img)
        self.shown, sent = None, 0
        for left, top, right, bottom in parts:
            data = jpeg(img.crop((left, top, right, bottom)))
            deck.lcd_jpeg(data, left, top, right - left, bottom - top)
            sent += len(data)
        self.shown = img
        return sent

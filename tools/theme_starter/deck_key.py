"""THEME's key on the deck: a small picture that plays while the lights are on the theme.

THE STARTER: a plain light of the theme's colour, breathing. Draw over all of it.

The agreement (orchestratorgb/devices/deck/key_icons/__init__.py):
- LOOP_S: the loop's length in seconds, a whole number of 1/18 s frames (the deck shows 18 a second).
- render(t): the picture at loop time t (0 <= t < LOOP_S): a 160 x 160 RGB picture (Pillow).
  The same t gives the same picture, every time, and the loop runs from its end back into
  its start without a seam.
- POSTER_S: the moment of the loop a sleeping key shows (the key sleeps, dimmed, while
  another theme is chosen), so pick the moment that says the theme best.
Every frame is drawn once when the app starts and kept, so a frame may take its time
(a tenth of a second is fine); the whole loop should be drawn in under a minute."""
import math

from PIL import Image, ImageDraw, ImageFilter

LOOP_S = 4.0
POSTER_S = 1.0
KEY = 160
MAIN = (0, 200, 255)


def render(t):
    breath = 0.5 + 0.5 * math.sin(2.0 * math.pi * t / LOOP_S)
    img = Image.new('RGB', (KEY, KEY), tuple(int(0.10 * c) for c in MAIN))
    glow = Image.new('RGB', (KEY, KEY))
    r = 38 + 10 * breath
    ImageDraw.Draw(glow).ellipse((80 - r, 80 - r, 80 + r, 80 + r), fill=tuple(int(c * (0.7 + 0.3 * breath)) for c in MAIN))
    glow = glow.filter(ImageFilter.GaussianBlur(9))
    return Image.composite(glow, img, glow.convert('L').point(lambda v: min(255, 2 * v)))

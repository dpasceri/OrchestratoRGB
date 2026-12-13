"""THEME on the deck's screen: the moving picture behind the gauges.

THE STARTER: a plain glow of the theme's colour drifting across the dark. Draw over all of it.

The agreement (orchestratorgb/devices/deck/backdrops.py): a class `Backdrop`, made once and
kept for as long as the app runs, whose render(t) gives the deck's whole screen, 720 x 384,
RGB, at full brightness, for engine time t in seconds. The deck dims it by the brightness
dial and draws its two gauges over it (one at each end, over the two knobs), so the picture
handed back is the caller's to draw on: each call makes its own. It is drawn about 18
times a second on the deck's own thread, beside the picture's packing and sending: a frame
in a few milliseconds, and whatever is made once is made in __init__. It is not drawn while
another theme is up, so render takes any jump in t, and the same t gives the same picture."""
import math

from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 384
MAIN = (0, 200, 255)


class Backdrop:
    def __init__(self):
        self.dark = Image.new('RGB', (W, H), tuple(int(0.07 * c) for c in MAIN))
        glow = Image.new('L', (W, H))
        ImageDraw.Draw(glow).ellipse((W // 2 - 150, H // 2 - 150, W // 2 + 150, H // 2 + 150), fill=200)
        self.glow = glow.filter(ImageFilter.GaussianBlur(60))
        self.light = Image.new('RGB', (W, H), MAIN)

    def render(self, t):
        img = self.dark.copy()
        dx = round(190 * math.sin(2.0 * math.pi * t / 23.0))
        dy = round(40 * math.sin(2.0 * math.pi * t / 17.0))
        img.paste(self.light, (dx, dy), self.glow)
        return img

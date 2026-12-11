#!/usr/bin/env python3
"""Make the pictures tools/windows/screen_try.py shows on the cooler's screen.

    python3 tools/make_screen_proof.py

They are drawn here and travel by git, like every program, to the PC whose screen shows
them: that PC installs nothing to show them. It also draws, into each theme's folder (orchestratorgb/themes/<theme>/cooler_still.jpg),
the picture the screen shows while a theme plays (orchestratorgb/devices/coolerscreen.py, theme_picture)
for a theme that has none there yet: the same ring without the name. A picture that
stands there is never written over: the three themes' are drawn by their own tools.
Three stills, one in each theme's own
colours with its name, and a short turn (a light going once round) to see how many
pictures a second the screen takes. 480 by 480, for a round screen: nothing that
matters is in the corners.
"""
import math
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from orchestratorgb.themes import looks      # noqa: E402

OUT = Path(__file__).with_name('windows') / 'screen-proof'
THEMES_OUT = Path(__file__).resolve().parents[1] / 'orchestratorgb' / 'themes'      # what the screen shows while a theme plays: <theme>/cooler_still.jpg
SIZE, TURN = 480, 24
THEMES = {'ember': looks.EMBER_PALETTE, 'beads': looks.palette, 'firefly': looks.FIREFLY_PALETTE}
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def ring(palette, lit=None):
    """A ring in a theme's colours; with `lit` (0 to 1), dim but for a bright stretch there."""
    picture = Image.new('RGB', (SIZE * 2, SIZE * 2))
    draw = ImageDraw.Draw(picture)
    steps = 360
    for step in range(steps):
        along = step / steps
        level = 1.0 if lit is None else 0.12 + 0.88 * max(0.0, 1 - min(abs(along - lit), 1 - abs(along - lit)) * 9) ** 2
        colour = tuple(int(part * level) for part in palette(0.15 + 0.8 * (0.5 - 0.5 * math.cos(2 * math.pi * along))))
        draw.arc((70, 70, SIZE * 2 - 70, SIZE * 2 - 70), -90 + 360 * along, -90 + 360 * (along + 1.5 / steps), fill=colour, width=64)
    glow = picture.filter(ImageFilter.GaussianBlur(26))
    return Image.blend(glow, picture, 0.6).resize((SIZE, SIZE), Image.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    THEMES_OUT.mkdir(parents=True, exist_ok=True)
    for name, palette in THEMES.items():
        still = THEMES_OUT / name / 'cooler_still.jpg'
        if not still.exists():                      # the ring alone: a theme's picture until a designer makes one, never over one
            still.parent.mkdir(parents=True, exist_ok=True)
            ring(palette).save(still, quality=90)
        picture = ring(palette)
        draw = ImageDraw.Draw(picture)
        font = ImageFont.truetype(FONT, 62)
        box = draw.textbbox((0, 0), name, font=font)
        draw.text(((SIZE - box[2] - box[0]) / 2, (SIZE - box[3] - box[1]) / 2), name, font=font, fill=tuple(int(part) for part in palette(0.85)))
        picture.save(OUT / f'still-{name}.jpg', quality=90)
    for number in range(TURN):
        ring(looks.FIREFLY_PALETTE, number / TURN).save(OUT / f'turn-{number:02d}.jpg', quality=88)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

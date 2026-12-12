"""The Claude key: Claude's little orange guy, on a little sunset stage.

His shape is the Claude Code welcome art, read as pixels (each terminal
quadrant is a pixel twice as tall as it is wide):

     ▐▛███▜▌        a block body with two eye notches,
    ▝▜█████▛▘       an arm sticking out on each side,
      ▘▘ ▝▝         four little legs.

Keep the edges on whole pixels, even the lit edges and the cast shadows. Over the loop he bobs, blinks, crouches and hops
with his arms up, waves, and blinks twice.
"""
import math
from functools import lru_cache

from PIL import Image, ImageDraw

LOOP_S = 6.0
KEY = 160
U = 8                              # one art column = 8 px; a row = 2U tall
ORANGE = (234, 126, 87)            # Claude's terracotta
EYE = (22, 20, 19)
SHADOW = (35, 15, 30)
LIGHT = (255, 185, 123)
SHADE = (183, 69, 55)
GROUND = 128                       # where his feet stand
OX = (KEY - 16 * U) // 2 - U       # x of art column 0 (arms span columns 1-17)

# art rectangles in (column, row-unit) coordinates, rows in units of U
BODY = (3, 0, 15, 8)
EYES = ((5, 2, 6, 4), (12, 2, 13, 4))
ARMS = ((1, 4, 3, 6), (15, 4, 17, 6))
LEGS = (4, 6, 11, 13)              # leg columns, each one column wide


def _ease(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def _window(t, start, end):
    """0..1 progress through [start, end), or None outside it."""
    return (t - start) / (end - start) if start <= t < end else None


def _pose(t):
    """Where everything is at loop time t: (lift, squash, leg length, arm
    raises (left, right), eye openness, shadow width, sparkle)."""
    lift = 2 * math.sin(2 * math.pi * 2 * t / LOOP_S)        # idle bob, 2 per loop
    squash, legs, arms, eyes, spark = 0.0, 2 * U, [0, 0], 1.0, None
    p = _window(t, 1.9, 2.15)                                # crouch
    if p is not None:
        squash, lift = 4 * math.sin(math.pi * p), 0
    p = _window(t, 2.15, 2.75)                               # hop, arms up
    if p is not None:
        lift = 30 * math.sin(math.pi * p)
        legs = 2 * U + 3 * math.sin(math.pi * p)             # legs dangle
        arms = [U, U]
        spark = p
    p = _window(t, 2.75, 2.95)                               # land
    if p is not None:
        squash, lift = 3 * math.sin(math.pi * p), 0
    p = _window(t, 3.5, 4.7)                                 # wave with his right arm
    if p is not None:
        arms[1] = U * abs(math.sin(math.pi * 3 * p)) * _ease(min(p, 1 - p) * 6)
    for blink in (1.1, 4.95, 5.25):                          # blinks: shut for ~3 frames
        p = _window(t, blink, blink + 0.16)
        if p is not None:
            eyes = min(eyes, abs(1 - 2 * p))
    shadow = 1 - 0.45 * min(1.0, lift / 30) if lift > 0 else 1.0
    return lift, squash, legs, arms, eyes, shadow, spark


def _rect(d, x0, y0, x1, y1, color):
    d.rectangle((round(x0), round(y0), round(x1) - 1, round(y1) - 1), fill=color)


def _soft(img, draw, color):
    """Something round, drawn at 4x through a mask so its edge is smooth."""
    k = 4
    m = Image.new("L", (KEY * k, KEY * k))
    draw(ImageDraw.Draw(m), k)
    img.paste(color, (0, 0), m.resize((KEY, KEY), Image.LANCZOS))


@lru_cache(maxsize=1)
def _sunset():
    sky = Image.new("RGB", (KEY, KEY))
    for y in range(KEY):
        for x in range(KEY):
            a = math.exp(-((x - 80) / 72)**2 - ((y - 104) / 58)**2)
            sky.putpixel((x, y), (int(24 + 157*a), int(17 + 50*a), int(38 + 18*a)))
    d = ImageDraw.Draw(sky)
    for x, h in enumerate((34, 23, 29, 15, 7, 17, 11, 24, 8, 19, 28, 37)):
        d.rectangle((x*14, 121-h, x*14+13, 121), fill=(54, 26, 49))
    d.line((0, 121, 159, 121), fill=(168, 74, 69))
    for x, y, w in ((11, 128, 14), (33, 137, 19), (79, 143, 25), (102, 135, 30), (138, 129, 12)):
        d.line((x, y, x+w, y), fill=(158, 70, 63), width=2)
    return sky


def _block(d, left, top, right, bottom, edge):
    _rect(d, left, top, right, bottom, ORANGE)
    _rect(d, left, top, right, top + edge, LIGHT)
    _rect(d, left, top + edge, left + edge, bottom, (255, 151, 97))
    _rect(d, left, bottom - edge, right, bottom, SHADE)
    _rect(d, right - edge, top + edge, right, bottom, (204, 88, 64))


def render(t):
    t %= LOOP_S
    lift, squash, legs, arms, eyes, shadow, spark = _pose(t)
    img = _sunset().copy()
    d = ImageDraw.Draw(img)
    for i, (sx, sy) in enumerate(((18, 39), (52, 24), (98, 32), (139, 54), (123, 18))):
        r = 1 + round(1.6 * (1 + math.sin(math.tau*t / LOOP_S + i*4)))
        d.rectangle((sx-r, sy-1, sx+r, sy+1), fill=LIGHT)
        d.rectangle((sx-1, sy-r, sx+1, sy+r), fill=LIGHT)

    def ground_shadow(d, k):
        w = 60 * shadow
        d.ellipse(((KEY / 2 - w) * k, (GROUND - 3) * k, (KEY / 2 + w) * k, (GROUND + 5) * k), fill=255)
    _soft(img, ground_shadow, SHADOW)

    feet = GROUND - lift
    top = feet - legs - 8 * U + squash                       # squash lowers the top
    bottom = feet - legs + squash * 0.3
    widen = squash * 0.5
    d = ImageDraw.Draw(img)

    def x(col):
        return OX + col * U

    def y(row):                                              # body rows, squashed
        return top + (bottom - top) * row / 8

    _block(d, x(BODY[0]) - widen, top, x(BODY[2]) + widen, bottom, 5)
    for leg in LEGS:
        _block(d, x(leg), bottom, x(leg + 1), feet + squash * 0.3, 2)
    for (c0, r0, c1, r1), raise_, side in zip(ARMS, arms, (-1, 1)):
        shift = widen * side
        _block(d, x(c0) + shift, y(r0) - raise_, x(c1) + shift, y(r1) - raise_, 3)
    for c0, r0, c1, r1 in EYES:
        mid, half = (y(r0) + y(r1)) / 2, (y(r1) - y(r0)) / 2 * eyes
        _rect(d, x(c0), mid - max(1.5, half), x(c1), mid + max(1.5, half), EYE)

        if half > 4:
            _rect(d, x(c0)+1, mid-half+1, x(c0)+4, mid-half+4, (255, 237, 194))

    if spark is not None and 0.15 < spark < 0.95:            # a sparkle at the top of the hop
        q = (spark - 0.15) / 0.8
        size = 9 * math.sin(math.pi * q)

        def star(d, k):
            cx, cy = (x(15) + 9) * k, (top + 3) * k          # beside his head, inside the key
            r, w = size * k, max(1.0, size * 0.22) * k
            d.polygon([(cx - r, cy), (cx, cy - w), (cx + r, cy), (cx, cy + w)], fill=255)
            d.polygon([(cx, cy - r), (cx - w, cy), (cx, cy + r), (cx + w, cy)], fill=255)
        _soft(img, star, (255, 214, 190))
    return img

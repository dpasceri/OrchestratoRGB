"""The number pad in beads: digits cast in the theme's candy glass.

Each sign is a plump piece of glossy candy, lit like the beads on the deck's
screen (themes/beads/backdrop.py): the light from the top-left, a window of it caught
crisp on the shoulder that faces it, the candy turning deeper toward its far
edge, the light that went in gathering inside along the bottom-right rim, and
the colour of the candy glowing out into the night around it.

The page is one pour of the theme's fade (linkmap.palette): the top row is
cast in the teal crown, the rows below run through cyan, royal blue and violet,
and the bottom row is the neon pink base, so each key holds the stretch of the
fade at its height on the page and the twelve read as one object. The fade's
bands sag a little toward the middle column, as poured syrup does, and the
lamp hangs over the page, so each key catches it a little differently. The '.'
is a single bead of the pink; 'back' is an arrow cast in the same candy; the
door on the main page is 123 in candy holding the whole fade.

Pictures are worked out once each: the sign is drawn at 4x (Pillow's shapes
have no soft edges); at 2x its candy shape and surface come from one blur of
it (how far each point is from the candy's edge, a round profile over that,
its slope), the light on that surface is worked out in floating point
(ImageMath), and the picture is shrunk to the key.
"""
import colorsys
from functools import lru_cache
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageMath

from ...devices.deck import pad_keys as pad
from ...devices.deck.gauges import FONT, FONT_FALLBACK
from ...map.linkmap import palette

KEY = 160
SS = 4                      # signs are drawn this many times larger
S = KEY * SS
LS = 2                      # the candy and its light are worked out at this many times the key
SL = KEY * LS
LABELS = tuple('0123456789') + ('.', 'back', 'door')

# where each key sits on the page: (row, column)
PLACE = {'7': (0, 0), '8': (0, 1), '9': (0, 2), '4': (1, 0), '5': (1, 1), '6': (1, 2),
         '1': (2, 0), '2': (2, 1), '3': (2, 2), 'back': (3, 0), '0': (3, 1), '.': (3, 2)}
PITCH = 224                 # a key and the black between two keys, px

# the candy: the blur its shape and surface come from (it rounds the font's
# corners), how much bolder than the font it is all round, the radius its edge
# rounds over (level beyond)
MELT = 3.0
BOLD = 2.0
ROUND_R = 9.0

# the signs, key px
CX, CY = 80.0, 80.0
DIGIT_H = 96                # a digit's height in the font, its 8's (its flat digits' candy is the families' size)
ARROW = (((117, 80), (45, 80)), ((76, 49), (45, 80)), ((45, 80), (76, 111)))
ARROW_W = 22.0              # the arrow's candy, across
BEAD_R, BEAD_Y = 21.0, 111.0
# 123 on the door: its flat digits' candy the families' size, their letters a
# little narrower than the page's (the font's width axis, 75 .. 100) so the
# three stand apart inside the key, DOOR_GAP of night between two of them
DOOR_H = pad.DOOR_H - 2 * BOLD      # its flat digits' height in the font
DOOR_WIDTH = 86
DOOR_GAP = 6.5

# the pour: the fade runs down the four rows' digits, a quarter of it to a row,
# from the top of a digit to its bottom (the black between the rows holds none),
# and sags this much of it toward the middle column
POUR_TOP = CY - DIGIT_H / 2
SAG = 0.035

# the light: from the top-left, as on the deck's screen and gauges
LIGHT = (-0.48, -0.62, 0.62)
LAMP_DRIFT = (0.07, 0.05)   # it hangs over the page: one key right / down sees it this much more from its left / top
WINDOW = (22.0, 16.5)       # the lamp's window seen in the candy: its edge, degrees off the shine
WINDOW_K = 0.9
SHEEN = (10.0, 0.18)        # a broad sheen round it: sharpness, strength
GLINT = (300.0, 0.6)        # and its hot middle
SHADOW_K = 0.5              # how far the side turned away goes to the candy's deeper colour
GLOW_K = 0.40               # the candy's own light, deepest in the middle of a stroke,
GLOW_DIM = (1.5, 160.0)     # up to this much more of it where the fade is a dim colour (luma under this),
HEART = (0.45, 1.7)         # and gathered low in the candy, as in the beads key's drop: at the sign's top, its bottom
NIGHT = ((7, 5, 25), (11, 4, 19))       # the key behind the candy: top, bottom (the beads key's night)
HALO_K = 0.20               # the candy's colour in the night round it
BLOOM = ((6.0, 0.55), (2.0, 0.30))      # its glow: blur (key px), strength


# -- small tools ---------------------------------------------------------------

def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def _lut(fn):
    return [max(0, min(255, int(fn(v)))) for v in range(256)]


def _rgb(mask):
    return Image.merge('RGB', (mask, mask, mask))


def _math(fn, **images):
    return ImageMath.lambda_eval(fn, **images)


def _to_l(img, k=255.0):
    return _math(lambda a: a['min'](a['max'](a['x'] * k, 0.0), 255.0), x=img).convert('L')


def _candy(c, sat, val):
    """A colour made paler or deeper the way the screen's candy is."""
    h, s, v = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
    r, g, b = colorsys.hsv_to_rgb(h, min(1.0, s * sat), min(1.0, v * val))
    return round(r * 255), round(g * 255), round(b * 255)


def _fade(t):
    return tuple(round(c) for c in palette(max(0.0, min(1.0, t))))


def _luma(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


@lru_cache(maxsize=8)
def _font(size, width=100):
    try:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_axes([width, 800])
    except (OSError, ValueError, AttributeError):    # font or variation support missing
        f = ImageFont.truetype(FONT_FALLBACK, round(size * 0.85))
    return f


def _sized(height, width=100, ch='8'):
    """The font, `width` wide, with its `ch` `height` key px tall, at 4x."""
    _, top, _, bottom = _font(1000, width).getbbox(ch, anchor='ls')
    return _font(round(1000 * height * SS / (bottom - top)), width)


# -- the signs as drawn (L, 4x): the candy grows BOLD round them ---------------

def _text(text):
    """A digit, centred on the key as the font spaces it."""
    f = _sized(DIGIT_H)
    left, _, right, _ = f.getbbox(text, anchor='ls')
    m = Image.new('L', (S, S))
    ImageDraw.Draw(m).text((CX * SS - (left + right) / 2, (CY + DIGIT_H / 2) * SS), text,
                           font=f, fill=255, anchor='ls')
    return m


def _door():
    """123, each digit placed by its own ink (the font's digits all have one
    width), the middle of its flat digits on the families' line."""
    f = _sized(DOOR_H, DOOR_WIDTH, '1')
    inks = []
    for ch in '123':
        probe = Image.new('L', (S, S))
        ImageDraw.Draw(probe).text((0, S // 2), ch, font=f, fill=255, anchor='ls')
        left, _, right, _ = probe.getbbox()
        inks.append((left, right - left))
    gap = (DOOR_GAP + 2 * BOLD) * SS
    x = CX * SS - (sum(w for _, w in inks) + 2 * gap) / 2
    m = Image.new('L', (S, S))
    draw = ImageDraw.Draw(m)
    for ch, (left, w) in zip('123', inks):
        draw.text((x - left, (pad.DOOR_Y + DOOR_H / 2) * SS), ch, font=f, fill=255, anchor='ls')
        x += w + gap
    return m


def _arrow():
    m = Image.new('L', (S, S))
    draw = ImageDraw.Draw(m)
    w = (ARROW_W - 2 * BOLD) * SS
    for (ax, ay), (bx, by) in ARROW:
        draw.line((ax * SS, ay * SS, bx * SS, by * SS), fill=255, width=round(w))
        for x, y in ((ax, ay), (bx, by)):
            draw.ellipse((x * SS - w / 2, y * SS - w / 2, x * SS + w / 2, y * SS + w / 2), fill=255)
    return m


def _bead():
    m = Image.new('L', (S, S))
    r = (BEAD_R - BOLD) * SS
    ImageDraw.Draw(m).ellipse((CX * SS - r, BEAD_Y * SS - r, CX * SS + r, BEAD_Y * SS + r), fill=255)
    return m


# -- the candy and the light on it ---------------------------------------------

def _candy_shape(sign):
    """(cover, nx, ny, nz, depth) at 2x for the sign drawn (L, 4x): the candy's
    shape (L), its surface's normal and how far into it each point is (F, 0 at
    the edge .. 1 where the round edge levels out).

    Both come from one blur of the sign. Across a straight edge a Gaussian blur
    is the normal curve, so a point's distance from the edge is the blur's
    sigma times the curve's inverse at its value (the logistic stands in for
    it, and ln q = (q^e - 1) / e for a small e, as ImageMath has powers but no
    log). The candy's edge lies BOLD out from the sign's; over it the surface
    rises in a round of radius ROUND_R and is level beyond. Where the blur
    rounds a corner the edge and the surface round it together."""
    v = sign.reduce(SS // LS).filter(ImageFilter.GaussianBlur(MELT * LS)).convert('F')
    e = 0.002
    k = MELT / (e * 1.702)
    d = _math(lambda a: (((a['v'] + 1.0) / (a['v'] * -1.0 + 256.0)) ** e - 1.0) * k + BOLD, v=v)
    cover = _to_l(_math(lambda a: a['d'] * LS + 0.5, d=d))
    r = ROUND_R
    h = _math(lambda a: (a['min'](a['max'](a['d'], 0.0), r) * (a['min'](a['max'](a['d'], 0.0), r) * -1.0 + 2 * r))
              ** 0.5 * LS, d=d)

    def moved(img, dx, dy):
        return img.transform(img.size, Image.AFFINE, (1, 0, dx, 0, 1, dy), Image.BILINEAR)
    gx = _math(lambda a: (a['r'] - a['l']) * 0.5, r=moved(h, 1, 0), l=moved(h, -1, 0))
    gy = _math(lambda a: (a['d'] - a['u']) * 0.5, d=moved(h, 0, 1), u=moved(h, 0, -1))
    nz = _math(lambda a: (a['x'] * a['x'] + a['y'] * a['y'] + 1.0) ** -0.5, x=gx, y=gy)
    nx = _math(lambda a: a['x'] * a['z'] * -1.0, x=gx, z=nz)
    ny = _math(lambda a: a['y'] * a['z'] * -1.0, y=gy, z=nz)
    depth = _math(lambda a: a['min'](a['max'](a['d'] / r, 0.0), 1.0), d=d)
    return cover, nx, ny, nz, depth


def _lamp(row=1.5, col=1.0):
    """The light as the key at (row, col) of the page sees it."""
    return _norm((LIGHT[0] - LAMP_DRIFT[0] * (col - 1.0), LIGHT[1] - LAMP_DRIFT[1] * (row - 1.5), LIGHT[2]))


def _light(sign, lamp):
    """(cover, shadow, light, shine, glow) at 2x (L) for the sign drawn, lit
    from `lamp`: the candy's shape, where it turns to its deeper colour, where
    light gathers inside it (paler), the lamp's reflection (white), and its own
    light. The shading is the screen's beads' (themes/beads/backdrop.py _shade)."""
    cover, nx, ny, nz, depth = _candy_shape(sign)
    lx, ly, lz = lamp
    hx, hy, hz = _norm((lx, ly, lz + 1.0))
    lam = _math(lambda a: a['max'](a['x'] * lx + a['y'] * ly + a['z'] * lz, 0.0), x=nx, y=ny, z=nz)
    nh = _math(lambda a: a['max'](a['x'] * hx + a['y'] * hy + a['z'] * hz, 0.0), x=nx, y=ny, z=nz)
    lo, hi = math.cos(math.radians(WINDOW[0])), math.cos(math.radians(WINDOW[1]))
    win = _math(lambda a: a['min'](a['max']((a['n'] - lo) / (hi - lo), 0.0), 1.0), n=nh)
    shine = _math(lambda a: a['w'] * a['w'] * (a['w'] * -2.0 + 3.0) * WINDOW_K
                  + a['n'] ** SHEEN[0] * SHEEN[1] + a['n'] ** GLINT[0] * GLINT[1], w=win, n=nh)
    # light refracts through the candy and gathers inside the far (bottom-right) rim
    away = _math(lambda a: a['max'](a['x'] * 0.5 + a['y'] * 0.87, 0.0), x=nx, y=ny)
    edge = _math(lambda a: a['z'] * -1.0 + 1.0, z=nz)
    caustic = _math(lambda a: a['w'] ** 3.0 * (a['e'] ** 6.0 * -1.0 + 1.0) * 1.5, w=away, e=edge)
    shadow = _math(lambda a: (a['l'] * -1.10 + a['e'] * a['e'] * 0.60 - a['c'] + 0.92) * SHADOW_K,
                   l=lam, e=edge, c=caustic)
    light = _math(lambda a: a['c'] * 0.9 + a['l'] ** 4.0 * 0.35, c=caustic, l=lam)
    # its own light: deepest in the middle of a stroke, gathered low in the candy
    _, top, _, bottom = cover.getbbox() or (0, 0, SL, SL)
    low = Image.new('F', (1, SL))
    low.putdata([HEART[0] + (HEART[1] - HEART[0]) * min(1.0, max(0.0, (y + 0.5 - top) / (bottom - top)))
                 for y in range(SL)])
    glow = _math(lambda a: a['d'] ** 1.5 * a['h'] * GLOW_K, d=depth, h=low.resize((SL, SL), Image.BILINEAR))
    return cover, _to_l(shadow), _to_l(light), _to_l(shine), _to_l(glow)


# -- colour ----------------------------------------------------------------------

FADE_STEPS = 1024           # the fade is looked up in this many steps


@lru_cache(maxsize=FADE_STEPS + 1)
def _colours(q):
    """The candy at step q of the fade: (its colour, its deeper colour for the
    side turned away (the fade a little further on, as the screen's shadows
    run deeper in hue), its paler colour where light gathers, its own light)."""
    t = q / FADE_STEPS
    body = _fade(t)
    return body, _candy(palette(min(1.0, t + 0.12)), 1.0, 0.27), _candy(body, 0.68, 1.25), _inner(body)


def _fields(place, n=40):
    """The candy's four colours over the key (RGB, 2x), each point coloured by
    where place(x, y) puts it in the fade."""
    imgs = [Image.new('RGB', (n, n)) for _ in range(4)]
    pxs = [img.load() for img in imgs]
    for j in range(n):
        y = (j + 0.5) * KEY / n
        for i in range(n):
            q = round(max(0.0, min(1.0, place((i + 0.5) * KEY / n, y))) * FADE_STEPS)
            for px, colour in zip(pxs, _colours(q)):
                px[i, j] = colour
    return [img.resize((SL, SL), Image.BILINEAR) for img in imgs]


def _pour(row, col):
    """place(x, y): where a point of the key at (row, col) is in the page's pour, 0 .. 1."""
    def place(x, y):
        u = (col * PITCH + x - (PITCH + KEY / 2)) / (PITCH + KEY / 2)      # -1 .. 1 across the page
        return (row + (y - POUR_TOP) / DIGIT_H) / 4.0 - SAG * (1.0 - u * u)
    return place


def _door_pour(drawn):
    """place(x, y) for the door, which holds the whole fade: teal at the
    top-left of its 123 (drawn: the sign, L 4x) to pink at its bottom-right."""
    x0, y0, x1, y1 = (v / SS for v in drawn.getbbox())
    x0, y0, x1, y1 = x0 - BOLD, y0 - BOLD, x1 + BOLD, y1 + BOLD     # the candy's own edge
    span = (x1 - x0) * 0.75 + (y1 - y0) * 0.9

    def place(x, y):
        return ((x - x0) * 0.75 + (y - y0) * 0.9) / span
    return place


def _inner(c):
    """The candy's own light for a colour of the fade: its paler self, and more
    of it for the dim colours (royal blue, violet), so they glow as bright."""
    lite = _candy(c, 0.68, 1.25)
    k = 1.0 + GLOW_DIM[0] * max(0.0, 1.0 - _luma(c) / GLOW_DIM[1])
    return tuple(min(255, round(v * k)) for v in lite)


@lru_cache(maxsize=1)
def _night():
    """The key behind the candy, at 2x: the beads key's indigo night, darker at the rim."""
    col = Image.new('RGB', (1, KEY))
    (r0, g0, b0), (r1, g1, b1) = NIGHT
    col.putdata([(round(r0 + (r1 - r0) * y / KEY), round(g0 + (g1 - g0) * y / KEY),
                  round(b0 + (b1 - b0) * y / KEY)) for y in range(KEY)])
    night = col.resize((KEY, KEY), Image.BILINEAR)
    rim = Image.new('L', (KEY, KEY))
    ImageDraw.Draw(rim).rounded_rectangle((8, 8, KEY - 8, KEY - 8), radius=34, fill=255)
    rim = rim.filter(ImageFilter.GaussianBlur(10)).point(_lut(lambda v: 90 + 165 * v / 255))
    return ImageChops.multiply(night, _rgb(rim)).resize((SL, SL), Image.BILINEAR)


def _cast(sign, place, lamp):
    """The sign drawn (L, 4x) cast in candy of the fade, place(x, y) -> 0 .. 1,
    lit from `lamp`, on its key: 160 x 160 RGB."""
    cover, shadow, light, shine, glow = _light(sign, lamp)
    body, dark, lite, inner = _fields(place)
    candy = body.copy()
    candy.paste(dark, (0, 0), shadow)
    candy.paste(lite, (0, 0), light)
    candy = ImageChops.add(candy, ImageChops.multiply(inner, _rgb(glow)))
    candy.paste((255, 255, 255), (0, 0), shine)

    # the night, the candy's colour in it, its glow
    x0, y0, x1, y1 = (v / LS for v in cover.getbbox() or (0, 0, SL, SL))
    mid = _fade(place((x0 + x1) / 2, (y0 + y1) / 2))
    halo = Image.new('L', (KEY, KEY))
    ImageDraw.Draw(halo).ellipse((x0 - 14, y0 - 10, x1 + 14, y1 + 14), fill=255)
    halo = halo.filter(ImageFilter.GaussianBlur(20)).resize((SL, SL), Image.BILINEAR)
    img = ImageChops.add(_night(), ImageChops.multiply(
        Image.new('RGB', (SL, SL), tuple(round(c * HALO_K) for c in mid)), _rgb(halo)))
    src = Image.new('RGB', (SL, SL))
    src.paste(body, (0, 0), cover)
    small = src.reduce(2 * LS)
    for r, k in BLOOM:
        bloom = small.filter(ImageFilter.GaussianBlur(r / 2)).point(_lut(lambda v, k=k: v * k) * 3)
        img = ImageChops.add(img, bloom.resize((SL, SL), Image.BILINEAR))
    img.paste(candy, (0, 0), cover)
    return img.resize((KEY, KEY), Image.LANCZOS)


# -- the keys --------------------------------------------------------------------

def _sign(label):
    """The label's sign as drawn (L, 4x)."""
    if label == 'door':
        return _door()
    return _arrow() if label == 'back' else _bead() if label == '.' else _text(label)


@lru_cache(maxsize=len(LABELS))
def _make(label):
    drawn = _sign(label)
    if label == 'door':
        return _cast(drawn, _door_pour(drawn), _lamp())
    row, col = PLACE[label]
    return _cast(drawn, _pour(row, col), _lamp(row, col))


def picture(label):
    """The key's picture: a new 160 x 160 RGB image at full brightness."""
    if label not in LABELS:
        raise KeyError(label)
    return _make(label).copy()


def sign(label):
    """The sign's candy, alone (L, key size): what the tests measure against
    the families' size (pad_keys.DIGIT_H)."""
    if label not in LABELS:
        raise KeyError(label)
    return _candy_shape(_sign(label))[0].resize((KEY, KEY), Image.LANCZOS)

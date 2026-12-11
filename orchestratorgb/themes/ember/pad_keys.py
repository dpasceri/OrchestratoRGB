"""Ember's number pad keys: live coals, each with its number burning in it.

Every key is one chunk of coal sitting in the fire, as every key of the
keyboard is a lump of coal in ember's look. It is seen a little from above:
its broad top face toward you, polished black with a dull satin light on its
upper edges; its lower side showing beneath, the fire it sits in glowing up
it from the foot, a fine crack or two running gold; a hot rim where the fire
behind shows round its foot. The top face has split open in the shape of the
number and the fire inside shows through: gold down the middle of each
stroke, orange toward the walls, deep red at the very edge, a glossy line of
light inside the edges that face up and to the left, and the char round the
cut soaked red by its heat. So the number is the brightest thing on the key,
and the page is a hand of coals, each chunk broken its own way.

    picture(label)  a 160x160 RGB picture at full brightness, the caller's own

label: '0'..'9' and '.', the keys that type them; 'back', leave the page (an
arrow of the same fire, but no coal round it and banked lower, so it is never
taken for a number); 'door', the key on the deck's main page that opens the
page (a wide chunk with "123" burning in it). Anything else: KeyError.

Shapes are drawn at S times the key's size and shrunk, because Pillow's shapes
have no soft edges of their own; what is soft anyway (heat, glow, the fire's
light) is worked out at the key's own size. Each chunk's shape and the few
irregularities in it come from a Random seeded with the label, so a key is
the same picture every time. A picture is made on first use and kept.
"""
from functools import lru_cache
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from ...devices.deck import pad_keys as pad

SIZE = 160
S = 4                       # shapes are drawn this many times larger, then shrunk
N = SIZE * S
C = SIZE / 2

FONT = "/usr/share/fonts/truetype/ubuntu/UbuntuSans[wdth,wght].ttf"
FONT_FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

LABELS = ('0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '.', 'back', 'door')

# heat -> colour: the theme's palette continued to its tinted white-hot (themes/ember/deck_key.py)
HEAT = ((0, (0, 0, 0)), (28, (26, 0, 0)), (64, (84, 2, 0)), (104, (170, 8, 0)),
        (146, (255, 45, 0)), (188, (255, 115, 4)), (226, (255, 180, 36)), (255, (255, 226, 150)))

WEIGHT = 0.6                # px added round the font's heaviest digits
DIGIT_H = pad.DIGIT_H - 2 * WEIGHT      # a flat digit's height in the font, key px (all the families' size)
DIGIT_Y = 75                # the digits' middle: the coal's top face's
LIFT = 7.0                  # px the top face sits above the chunk's middle: how much lower side shows
DOT_Y = DIGIT_Y + 22        # where the point's middle is
DEPTH = 2.6                 # px: the blur that measures how deep into a stroke a point lies
FIRE = (122, 240)           # the number's heat at its edge and down its middle
BANKED = (110, 222)         # the back arrow's
COAL = (80, DIGIT_Y + LIFT, 62, 65)     # a number's chunk: centre x, y and its two half sizes
# the door's 123: the families' size, its letters narrower than the page's
# (Ubuntu Sans' width axis, 75 .. 100) so the three fit one chunk the key can
# hold, whose sides INSIDE keeps from the key's edge
DOOR_WEIGHT = 0.7
DOOR_H = pad.DOOR_H - 2 * DOOR_WEIGHT
DOOR_WIDTH = 82
DOOR_GAP = 5.5              # the char between two of its digits, px
DOOR_COAL = (80, pad.DOOR_Y + LIFT, 70, 50)
INSIDE = (14, 146)          # no corner of a chunk goes nearer the key's edge than this


# -- small tools ---------------------------------------------------------------------

def _ramp(stops):
    out = ([], [], [])
    for v in range(256):
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= v <= b:
                f = (v - a) / (b - a)
                for ch in range(3):
                    out[ch].append(round(ca[ch] + (cb[ch] - ca[ch]) * f))
                break
    return out


@lru_cache(maxsize=1)
def _tables():
    return _ramp(HEAT)


def _glow(heat):
    """A heat picture (L) in its colours (RGB)."""
    return Image.merge("RGB", tuple(heat.point(t) for t in _tables()))


def _scale(img, k, top=255):
    return img.point(lambda v: min(top, int(v * k)))


def _tint(mask, rgb, k=1.0):
    """An L picture as light of one colour."""
    return Image.merge("RGB", [mask.point(lambda v, c=c: min(255, int(v * c * k / 255))) for c in rgb])


def _rgb(mask):
    return Image.merge("RGB", (mask,) * 3)


def _blur(img, r):
    return img.filter(ImageFilter.GaussianBlur(r))


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def _probit(v):
    """The inverse of the normal distribution's CDF, for 0 < v < 1."""
    lo, hi = -6.0, 6.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < v:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def _big(points):
    return [(x * S, y * S) for x, y in points]


def _down(top, bottom, y0, y1):
    """An L picture from `top` at row y0 to `bottom` at row y1, flat outside."""
    col = Image.new("L", (1, SIZE))
    for y in range(SIZE):
        col.putpixel((0, y), int(top + (bottom - top) * _smooth((y - y0) / (y1 - y0))))
    return col.resize((SIZE, SIZE), Image.BILINEAR)


@lru_cache(maxsize=1)
def _vignette():
    """The key darkening toward its edges, so no light reaches its square border."""
    m = Image.new("L", (SIZE, SIZE))
    ImageDraw.Draw(m).ellipse((-14, -14, SIZE + 14, SIZE + 14), fill=255)
    return _rgb(_blur(m, 18))


# -- the cut's shape ---------------------------------------------------------------------

@lru_cache(maxsize=4)
def _font(px, width=100):
    """The face whose flat digits (1, 4) stand px pixels tall: Ubuntu Sans at
    its heaviest, `width` wide (75 .. 100)."""
    def face(size):
        try:
            f = ImageFont.truetype(FONT, size)
            f.set_variation_by_axes([width, 800])
        except (OSError, ValueError, AttributeError):    # font or variation support missing
            f = ImageFont.truetype(FONT_FALLBACK, size)
        return f
    top = -face(400).getbbox("1", anchor="ls")[1]
    return face(max(8, round(400 * px / top)))


def _text(text, height, middle, weight, gap=0.0, width=100):
    """The text as a mask (L, drawn large): flat digits `height` key px tall
    with their middle on `middle`, `weight` px heavier than the font all
    round, each digit `gap` key px from the last by their ink (the font gives
    every digit one width, which leaves a 1 standing apart), centred by ink."""
    f = _font(round(height * S), width)
    m = Image.new("L", (N, N))
    d = ImageDraw.Draw(m)
    base = round((middle + height / 2) * S)
    x = N * 0.05
    w = round(weight * S)
    for ch in text:
        probe = Image.new("L", (N, N))      # its ink: Pillow's text box is its advance, not its ink
        ImageDraw.Draw(probe).text((N // 4, base), ch, font=f, fill=255, anchor="ls", stroke_width=w, stroke_fill=255)
        left, _, right, _ = probe.getbbox()
        d.text((x - left + N // 4, base), ch, font=f, fill=255, anchor="ls", stroke_width=w, stroke_fill=255)
        x += right - left + gap * S
    box = m.getbbox()
    return ImageChops.offset(m, round(C * S - (box[0] + box[2]) / 2), 0)


def _cut(label):
    """The shape the fire shows through, as a mask drawn large."""
    m = Image.new("L", (N, N))
    d = ImageDraw.Draw(m)
    if label in LABELS[:10]:
        return _text(label, DIGIT_H, DIGIT_Y, WEIGHT)
    if label == ".":
        r = 20
        d.ellipse(((C - r) * S, (DOT_Y - r) * S, (C + r) * S, (DOT_Y + r) * S), fill=255)
        return m
    if label == "back":
        wide = round(18 * S)
        lines = (((120, C), (42, C)), ((75, C - 33), (41, C)), ((41, C), (75, C + 33)))
        for (ax, ay), (bx, by) in lines:
            d.line((ax * S, ay * S, bx * S, by * S), fill=255, width=wide)
            for x, y in ((ax, ay), (bx, by)):
                d.ellipse((x * S - wide / 2, y * S - wide / 2, x * S + wide / 2, y * S + wide / 2), fill=255)
        return m
    if label == "door":
        return _text("123", DOOR_H, pad.DOOR_Y, DOOR_WEIGHT, DOOR_GAP, DOOR_WIDTH)
    raise KeyError(label)


# -- the fire in the cut -------------------------------------------------------------------

@lru_cache(maxsize=4)
def _depth_table(edge, core, reach):
    """blurred mask (0..255) -> heat: `edge` at the stroke's edge, `core` from
    `reach` px in, by the distance the blur gives (a straight edge's blur is
    the normal CDF of the distance over the blur's width)."""
    out = []
    for v in range(256):
        if v <= 128:
            out.append(edge)
            continue
        d = DEPTH * _probit(min(0.9995, v / 255))
        out.append(int(edge + (core - edge) * _smooth(d / reach) ** 0.8))
    return out


def _fire(m, rng, heat_range, reach=5.0, scale=24):
    """The fire showing through the cut (RGB): its heat by how deep into the
    strokes a point lies, a few cooler patches near the walls."""
    blur = _blur(m, DEPTH)
    heat = blur.point(_depth_table(*heat_range, reach))
    g = Image.new("L", (9, 9))
    g.putdata([rng.randrange(256) for _ in range(81)])
    blotch = g.resize((SIZE, SIZE), Image.BICUBIC).point(lambda v: max(0, min(255, (v - 150) * 3)))
    walls = blur.point(lambda v: 255 if v < 140 else max(0, 255 - (v - 140) * 3))
    return _glow(ImageChops.subtract(heat, _scale(ImageChops.multiply(blotch, walls), scale / 255)))


def _gloss(cut):
    """Light on the fire's surface (RGB to add): a crisp line just inside the
    edges that face up-left, a soft sheen beside it, a warm rim on the far
    edges. Worked out at twice the key's size, from offsets of the cut."""
    m2 = cut.reduce(S // 2)

    def shifted(d):
        return ImageChops.offset(m2, round(d * 2), round(d * 2))

    def small(img):
        return img.reduce(2)
    spec = small(ImageChops.multiply(ImageChops.subtract(shifted(1.3), shifted(2.8)), m2))
    sheen = small(ImageChops.multiply(ImageChops.subtract(shifted(0.8), shifted(7.0)), m2))
    rim = small(ImageChops.multiply(ImageChops.subtract(m2, shifted(-1.6)), m2))
    out = ImageChops.add(_tint(_blur(spec, 0.45), (255, 246, 222), 0.80),
                         _tint(_blur(sheen, 2.4), (255, 214, 150), 0.16))
    return ImageChops.add(out, _tint(_blur(rim, 0.6), (255, 70, 0), 0.35))


# -- the coal ---------------------------------------------------------------------------

def _outline(rng, cx, cy, rx, ry, p=3.3):
    """A chunk's outline and its top face, as polygons in key px, and the top
    face's middle. The corners lie on a superellipse (squarer than an oval, so
    a number fits its face) and wander; the face is the outline drawn in and
    lifted, so the chunk's lower side shows beneath it."""
    k = rng.choice((9, 10, 10, 11, 12))
    turn = rng.uniform(0, 2 * math.pi)
    outer = []
    for i in range(k):
        a = turn + 2 * math.pi * (i + rng.uniform(-0.28, 0.28)) / k
        c, s = math.cos(a), math.sin(a)
        r = 1.0 / (abs(c / rx) ** p + abs(s / ry) ** p) ** (1.0 / p)
        f = rng.uniform(0.94, 1.04)
        lo, hi = INSIDE
        outer.append((a, max(lo, min(hi, cx + r * f * c)), max(lo, min(hi, cy + r * f * s))))
    outer = [(x, y) for _, x, y in sorted(outer)]
    fx, fy = cx + rng.uniform(-1.5, 1.5), cy - LIFT
    face = []
    for x, y in outer:
        sx, sy = rng.uniform(0.86, 0.89), rng.uniform(0.88, 0.91)
        face.append((fx + (x - cx) * sx + rng.uniform(-1.0, 1.0), fy + (y - cy) * sy + rng.uniform(-1.0, 1.0)))
    return outer, face, (fx, fy)


def _chunk(rng, cx, cy, rx, ry, keep):
    """A chunk of coal round (cx, cy), seen a little from above, as L layers at
    key size: shape; top (its top face); sides (its lower faces, by how they
    face the fire below); satin (its faces turned up to the room's dull light);
    ridge_up and ridge_down (the top face's edge, catching that light or the
    fire's); cracks (heat); foot and crown (its outline's lower and upper rims);
    and centre, the top face's middle (key px). keep: what the top face must
    hold (L): outlines are drawn until one does (the last one if none does)."""
    for attempt in range(16):
        grow = 1.0 + 0.012 * max(0, attempt - 8)          # late tries: a little bigger
        outer, face, centre = _outline(rng, cx, cy, rx * grow, ry * grow)
        test = Image.new("L", (SIZE, SIZE))
        ImageDraw.Draw(test).polygon(face, fill=255)
        if ImageChops.subtract(keep, test).histogram()[96:] == [0] * 160:
            break
    k = len(outer)
    shape, top, sides, satin, ridge_up, ridge_down, cracks = (Image.new("L", (N, N)) for _ in range(7))
    ImageDraw.Draw(shape).polygon(_big(outer), fill=255)
    ImageDraw.Draw(top).polygon(_big(face), fill=255)
    dsd, dsa = ImageDraw.Draw(sides), ImageDraw.Draw(satin)
    du, dd = ImageDraw.Draw(ridge_up), ImageDraw.Draw(ridge_down)
    lower = []
    for i in range(k):
        a, b = outer[i], outer[(i + 1) % k]
        c, d = face[(i + 1) % k], face[i]
        mx, my = (a[0] + b[0]) / 2 - cx, (a[1] + b[1]) / 2 - cy
        n = math.hypot(mx, my) or 1.0
        nx, ny = mx / n, my / n
        down = max(0.0, ny)                                # faces the fire
        up = max(0.0, -0.45 * nx - 0.89 * ny)              # faces the room's dull light
        dsd.polygon(_big((a, b, c, d)), fill=int(70 + 185 * down ** 0.9 * rng.uniform(0.7, 1.0)))
        dsa.polygon(_big((a, b, c, d)), fill=int(255 * up ** 1.3 * rng.uniform(0.7, 1.0)))
        if up > 0:
            du.line(_big((d, c)), fill=int(255 * min(1.0, 0.2 + up)), width=round(1.0 * S))
        if ny > 0.25:
            dd.line(_big((d, c)), fill=int(255 * min(1.0, ny)), width=round(1.1 * S))
        if ny > 0.45:
            lower.append((a, b, c, d))
    # a crack or two up the lower side, gold at the foot where the fire is, cooling upward
    dc = ImageDraw.Draw(cracks)
    rng.shuffle(lower)
    for a, b, c, d in lower[:rng.choice((1, 2, 2))]:
        u = rng.uniform(0.3, 0.7)
        x0, y0 = a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        x1, y1 = d[0] + (c[0] - d[0]) * u, d[1] + (c[1] - d[1]) * u
        pts = [(x0, y0)] + [(x0 + (x1 - x0) * q * 0.85 + rng.uniform(-1.6, 1.6), y0 + (y1 - y0) * q * 0.85)
                            for q in (0.2, 0.4, 0.6, 0.8)]
        for j, ((ax, ay), (bx, by)) in enumerate(zip(pts, pts[1:])):
            f = j / (len(pts) - 1)
            w = (1.7 - 1.1 * f) * S / 2
            v = int(255 * (1.0 - 0.7 * f))
            for i in range(6):
                q = i / 5
                x, y = (ax + (bx - ax) * q) * S, (ay + (by - ay) * q) * S
                dc.ellipse((x - w, y - w, x + w, y + w), fill=v)

    def small(img, r=0.0):
        img = img.reduce(S)
        return _blur(img, r) if r else img
    # the outline's rims, from offsets of the large shape (at key size they would step)
    foot = ImageChops.subtract(shape, ImageChops.offset(shape, 0, round(-1.6 * S)))
    crown = ImageChops.subtract(shape, ImageChops.offset(shape, round(0.9 * S), round(1.3 * S)))
    shape = small(shape, 0.8).point(lambda v: max(0, min(255, (v - 128) * 4 + 128)))   # corners a touch round
    return {'shape': shape, 'top': ImageChops.multiply(small(top), shape), 'sides': small(sides, 0.5),
            'satin': small(satin, 0.5), 'ridge_up': small(ridge_up, 0.35), 'ridge_down': small(ridge_down, 0.4),
            'cracks': small(cracks, 0.35), 'foot': small(foot, 0.4), 'crown': small(crown, 0.4), 'centre': centre}


def _coal_layer(rng, coal, m, near, wide, room=2.5):
    """The chunk the number burns in, over the fire round its foot (RGB). room:
    how much bare face the number keeps round it (a blur's width: 2.5 is ~4 px)."""
    cx, cy, rx, ry = coal
    keep = _blur(m, room).point(lambda v: 255 if v > 10 else 0)
    ch = _chunk(rng, cx + rng.uniform(-1.5, 1.5), cy + rng.uniform(-1, 1), rx, ry, keep)
    shape, top = ch['shape'], ch['top']
    fx, fy = ch['centre']
    # the fire it sits in shows round its foot
    halo = ImageChops.multiply(_blur(shape, 6), _down(20, 255, cy, cy + ry))
    img = _glow(_scale(halo, 0.70))
    # its lower side: dark char, the fire's light rising up it from the foot and fading
    heat = ImageChops.multiply(ch['sides'], _down(0, 255, cy + ry * 0.30, cy + ry * 1.02))
    char = ImageChops.add(Image.new("RGB", (SIZE, SIZE), (10, 5, 4)), _glow(_scale(heat, 0.64, 166)))
    char = ImageChops.add(char, _tint(ch['satin'], (64, 44, 34), 0.6))
    # the top face: polished black, a broad soft sheen toward its upper left
    glint = Image.new("L", (SIZE, SIZE))
    ImageDraw.Draw(glint).ellipse((fx - rx * 0.95, fy - ry * 0.95, fx + rx * 0.25, fy - ry * 0.05), fill=255)
    face = ImageChops.add(Image.new("RGB", (SIZE, SIZE), (8, 4, 3)), _tint(_blur(glint, 12), (64, 47, 40)))
    char.paste(face, (0, 0), top)
    char = ImageChops.add(char, _tint(ch['ridge_up'], (150, 112, 90), 0.7))
    char = ImageChops.add(char, _tint(ch['ridge_down'], (255, 100, 14), 0.45))
    char = ImageChops.add(char, _tint(ch['crown'], (140, 108, 92), 0.5))
    char = ImageChops.add(char, _tint(ch['foot'], (255, 120, 20), 0.95))
    char = ImageChops.add(char, _glow(_scale(_blur(ch['cracks'], 1.5), 0.5)))
    char = ImageChops.add(char, _glow(_scale(ch['cracks'], 0.92)))
    # the cut's heat soaking into the top face
    soak = ImageChops.multiply(ImageChops.add(_scale(near, 1.5), _scale(wide, 0.8)), top)
    char = ImageChops.add(char, _glow(_scale(soak, 0.60, 146)))
    img.paste(char, (0, 0), shape)
    return img


# -- the key -------------------------------------------------------------------------------

@lru_cache(maxsize=16)
def _picture(label):
    rng = random.Random("ember pad " + label)
    cut = _cut(label)
    m = cut.resize((SIZE, SIZE), Image.LANCZOS)
    colour = _fire(m, rng, BANKED if label == "back" else FIRE)
    near, wide = _blur(m, 3.0), _blur(m, 11)
    img = Image.new("RGB", (SIZE, SIZE), (3, 1, 1))
    if label == "back":
        # no coal: the arrow alone, in its own soft heat
        bed = Image.new("L", (SIZE, SIZE))
        ImageDraw.Draw(bed).ellipse((34, 50, 126, 110), fill=255)
        img = ImageChops.add(img, _glow(_scale(_blur(bed, 18), 0.36)))
        img = ImageChops.add(img, _glow(_scale(wide, 0.75, 136)))
    elif label == "door":
        img = ImageChops.add(img, _coal_layer(rng, DOOR_COAL, m, near, wide, room=2.0))
    else:
        img = ImageChops.add(img, _coal_layer(rng, COAL, m, near, wide))
    # a soft scorch right at the cut's edge, then the fire in it, glossy
    lip = ImageChops.subtract(_blur(m, 0.8).point(lambda v: min(255, v * 3)), m)
    img = ImageChops.multiply(img, _rgb(ImageChops.invert(_scale(_blur(lip, 0.5), 0.6))))
    img.paste(colour, (0, 0), m)
    img = ImageChops.add(img, _gloss(cut))
    return ImageChops.multiply(img, _vignette())


def picture(label):
    """The key's picture (160x160 RGB, full brightness), a copy of the caller's own."""
    if label not in LABELS:
        raise KeyError(label)
    return _picture(label).copy()


def sign(label):
    """The cut the fire shows through, alone (L, key size): what the tests
    measure against the families' size (pad_keys.DIGIT_H)."""
    if label not in LABELS:
        raise KeyError(label)
    return _cut(label).resize((SIZE, SIZE), Image.LANCZOS)

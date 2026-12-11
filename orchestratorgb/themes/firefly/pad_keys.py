"""Firefly's number pad keys: each sign written in firefly light over the night meadow.

The page is one summer night seen through its twelve keys as through windows:
a deep navy sky warming to teal at the horizon, stars, and the milky way
running diagonally across the whole page (its dust thickest on 9, 5 and 6, 1
and 2, and back), a dark treeline with mist at its foot, and the meadow's grass
along the bottom. Every row of keys is one stretch of that treeline, so the
trees and the mist run on from key to key.

On each key a firefly has written the sign in one stroke of its light, as a
long exposure shows it: a solid round-ended trail with a hot yellow core,
yellow-green light round it and a soft glow that lights the mist, the grass
tops and the ground below. The light is freshest where the firefly finished, at
the end of its stroke, where its lantern still glows, and greener and dimmer
where it began. The point is the lantern itself, resting on the line. Back is
drawn in moonlight, not firefly light, so it can never be taken for a digit.
The door, on the main page, writes 123 in the same light under the moon. No
star shows through a sign, and no far firefly sits on the point's key.

    picture(label) -> a 160 x 160 RGB picture, label in LABELS

Pictures are steady and the same on every run (fixed seeds), made once and
kept; each call hands out a copy. Strokes are drawn at S times the key's size
and shrunk, because Pillow's shapes have no soft edges of their own; each piece
of a stroke is its own line with a round joint (Pillow's curved joints hatch
tight curves). The light never goes white: the deck dims every channel alike,
and dimmed white reads grey.
"""
from functools import lru_cache
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from ...devices.deck import pad_keys as pad

SIZE = 160
S = 4                       # shapes are drawn this many times larger
GAP = 64                    # the black between two keys on the deck
PITCH = SIZE + GAP
PAGE_W = 3 * SIZE + 2 * GAP
LABELS = tuple('0123456789') + ('.', 'back', 'door')

# where each key sits: (row, column) on the page; the door has a stretch of its own
PLACE = {'7': (0, 0), '8': (0, 1), '9': (0, 2),
         '4': (1, 0), '5': (1, 1), '6': (1, 2),
         '1': (2, 0), '2': (2, 1), '3': (2, 2),
         'back': (3, 0), '0': (3, 1), '.': (3, 2),
         'door': (4, 1)}

# -- the night (orchestratorgb/themes/firefly/backdrop.py and kept.NIGHT, kept darker: a key is small)
SKY = ((0.00, (3, 6, 30)), (0.45, (3, 13, 48)), (0.78, (1, 30, 60)), (1.00, (0, 52, 66)))
HORIZON = 126               # where the meadow meets the trees, key pixels from the top
TREES = (1, 10, 16)
TREE_RIM = (40, 74, 104)
FLOOR = ((0.0, (2, 22, 22)), (0.5, (2, 26, 24)), (1.0, (1, 18, 17)))
GRASS = ((0.0, (12, 62, 30)), (0.3, (4, 30, 18)), (0.65, (2, 14, 11)), (1.0, (1, 7, 7)))   # from the tallest tip down
GRASS_TOP = 118             # the tallest blades reach this high
GRASS_RIM = (24, 70, 58)    # the sky's light along the blades' upper edges
MIST = (60, 120, 118)
STARS = ((205, 220, 255), (170, 190, 255), (120, 145, 255), (255, 240, 215))
MOON = (236, 241, 255)
EARTHSHINE = (70, 84, 128)
# the milky way, one band across the whole page: its spine (from, to, page pixels), how wide,
# its glow at the deepest, and how many faint stars a key tries to scatter along it
BAND = (PAGE_W + 60, -80, -120, 4 * PITCH + 60)
BAND_WIDE = 62.0
BAND_GLOW = (14, 22, 42)
BAND_DUST = 260

# -- the light: toward kept.HOT at the core, never white (white turns grey when the deck dims)
FIREFLY = {
    'ramp': ((0, (0, 0, 0)), (64, (30, 128, 0)), (128, (104, 236, 8)), (190, (146, 255, 14)),
             (222, (192, 255, 28)), (255, (228, 255, 60))),
    'old': ((0, (0, 0, 0)), (64, (14, 84, 4)), (128, (52, 176, 12)), (190, (86, 216, 14)),
            (222, (122, 240, 22)), (255, (158, 252, 44))),
    'glow': ((150, 248, 22), (64, 190, 6), (26, 96, 0)),
    'wash': (110, 210, 20),
}
MOONLIGHT = {
    'ramp': ((0, (0, 0, 0)), (64, (26, 40, 110)), (128, (104, 130, 236)), (190, (160, 182, 255)),
             (232, (196, 212, 255)), (255, (214, 226, 255))),     # up to warp_keys.PLAIN, its back arrow's
    'glow': ((130, 160, 255), (56, 80, 200), (22, 32, 100)),
    'wash': (90, 120, 220),
}

# -- the signs, in key pixels: a sign's centre line fits a box W x H, drawn with a pen PEN wide.
# A written digit is one height, round or flat: H + PEN stands as tall as the other
# families' round digits, a little over their flat ones (pad.DIGIT_H).
W, H, PEN = 44.0, 82.0, 16.0
TOP = 30.0                  # the centre line's top: the trail spans TOP - PEN/2 .. TOP + H + PEN/2
DOT = 14.5                  # the point's radius
FADE = 0.62                 # how bright the trail's start is beside its fresh end (its glow)
# the door's 123, the same way to the families' size there (pad.DOOR_H), its
# middle on their line, each digit's light DOOR_GAP from the last
DOOR_PEN = 11.5
DOOR_BOX = (26.0, 50.0)
DOOR_GAP = 6.5


def _mix(a, b, p):
    return tuple(round(x + (y - x) * p) for x, y in zip(a, b))


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


# -- paths ---------------------------------------------------------------------

def _arc(cx, cy, rx, ry, a0, a1, step=3.0):
    """Points along an ellipse from a0 to a1 degrees (0 right, 90 down)."""
    n = max(2, int(math.ceil(abs(a1 - a0) / step)))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def _squircle(cx, cy, a, b, e, a0, a1, step=2.0):
    """Points along a superellipse (exponent e) from a0 to a1 degrees."""
    n = max(2, int(math.ceil(abs(a1 - a0) / step)))
    pts = []
    for i in range(n + 1):
        t = math.radians(a0 + (a1 - a0) * i / n)
        c, s = math.cos(t), math.sin(t)
        pts.append((cx + a * math.copysign(abs(c) ** (2 / e), c), cy + b * math.copysign(abs(s) ** (2 / e), s)))
    return pts


def _line(p, q, step=2.0):
    n = max(1, int(math.ceil(math.hypot(q[0] - p[0], q[1] - p[1]) / step)))
    return [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n + 1)]


def _bezier(p0, p1, p2, p3, n=28):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
                    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]))
    return pts


def _chain(*parts):
    """Parts end to end as one stroke."""
    pts = []
    for part in parts:
        if pts and math.hypot(part[0][0] - pts[-1][0], part[0][1] - pts[-1][1]) < 0.01:
            part = part[1:]
        pts.extend(part)
    return pts


def _digit(ch, w=W, h=H):
    """The strokes of a digit, in the order the firefly wrote them, each a list
    of points, in a box w x h with its top-left at (0, 0)."""
    if ch == '0':
        return [_squircle(w / 2, h / 2, w / 2, h / 2, 2.5, -90, -450)]
    if ch == '1':
        x = w * 0.64
        return [_chain(_line((x - w * 0.50, h * 0.20), (x, 0)), _line((x, 0), (x, h)))]
    if ch == '2':
        r = h * 0.285
        top = _arc(w / 2, r, w / 2, r, 192, 383)
        x0, y0 = top[-1]
        a = math.radians(383)
        tx, ty = -math.sin(a) * w / 2, math.cos(a) * r
        n = math.hypot(tx, ty)
        tail = _bezier((x0, y0), (x0 + tx / n * 16, y0 + ty / n * 16), (w * 0.22, h * 0.80), (0, h))
        return [_chain(top, tail, _line((0, h), (w + 1, h)))]
    if ch == '3':
        upper = _arc(w * 0.47, h * 0.235, w * 0.45, h * 0.235, 198, 470)
        jx, jy = upper[-1]
        lower = _arc(w * 0.5, h * 0.70, w * 0.5, h * 0.30, 252, 520)
        return [_chain(upper, _line((jx, jy), lower[0]), lower)]
    if ch == '4':
        x, y = w * 0.70, h * 0.68
        return [_chain(_line((x, 0), (0, y)), _line((0, y), (w + 3, y))), _line((x, 0), (x, h))]
    if ch == '5':
        cx, cy, rx, ry = w * 0.47, h * 0.665, w * 0.53, h * 0.335
        bowl = _arc(cx, cy, rx, ry, 212, 520)
        return [_chain(_line((w * 1.0, 0), (w * 0.12, 0)), _line((w * 0.12, 0), bowl[0]), bowl)]
    if ch in '69':
        cy, ry = h * 0.665, h * 0.335
        rx_big, ry_big = w * 1.22, cy * 1.065
        tail = _arc(rx_big, cy, rx_big, ry_big, 249, 180)
        tail = [(x - tail[-1][0], y) for x, y in tail]
        bowl = _arc(w / 2, cy, w / 2, ry, 180, -180)
        pts = _chain(tail, bowl)
        if ch == '9':
            pts = [(w - x, h - y) for x, y in reversed(pts)]
        return [pts]
    if ch == '7':
        return [_chain(_line((0, 0), (w, 0)), _bezier((w, 0), (w * 0.80, h * 0.28), (w * 0.42, h * 0.60), (w * 0.34, h)))]
    if ch == '8':
        upper = _arc(w / 2, h * 0.235, w * 0.43, h * 0.235, 90, 450)
        lower = _arc(w / 2, h * 0.735, w * 0.5, h * 0.265, 270, -90)
        return [upper, lower]
    raise KeyError(ch)


def _placed(strokes, dx, dy):
    return [[(x + dx, y + dy) for x, y in pts] for pts in strokes]


def _centred(strokes, cx, top):
    """Strokes moved so their box is centred on cx with its top at top."""
    xs = [x for pts in strokes for x, _ in pts]
    ys = [y for pts in strokes for _, y in pts]
    return _placed(strokes, cx - (min(xs) + max(xs)) / 2, top - min(ys))


def _even(pts, step=1.2):
    """The points of a stroke again, about step key pixels apart."""
    out = [pts[0]]
    carry = 0.0
    for p, q in zip(pts, pts[1:]):
        d = math.hypot(q[0] - p[0], q[1] - p[1])
        if d <= 0.0:
            continue
        t = step - carry
        while t <= d:
            out.append((p[0] + (q[0] - p[0]) * t / d, p[1] + (q[1] - p[1]) * t / d))
            t += step
        carry = d - (t - step)
    if math.hypot(out[-1][0] - pts[-1][0], out[-1][1] - pts[-1][1]) > 0.05:
        out.append(pts[-1])
    return out


# -- light ---------------------------------------------------------------------

def _ramp(stops):
    """3 point() tables mapping 0..255 along the stops."""
    tables = ([], [], [])
    for v in range(256):
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if v <= b:
                c = _mix(ca, cb, (v - a) / (b - a))
                break
        for t, x in zip(tables, c):
            t.append(x)
    return tables


def _paint(mask, tables):
    return Image.merge('RGB', [mask.point(t) for t in tables])


def _tint(mask, rgb, k=1.0):
    return Image.merge('RGB', [mask.point(lambda v, c=c: min(255, int(v * c * k / 255))) for c in rgb])


def _scaled(mask, k):
    return mask.point(lambda v: min(255, int(v * k)))


def _pen(strokes, width, dots=()):
    """The strokes drawn with a round pen of that width (key pixels), plus
    discs (x, y, r): an L picture at key size. Each piece is its own line with
    a round joint: Pillow's curved joints leave hatching on tight curves."""
    n = SIZE * S
    img = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(img)
    wide = width * S
    r = wide / 2
    for pts in strokes:
        big = [(x * S, y * S) for x, y in _even(pts)]
        draw.ellipse((big[0][0] - r, big[0][1] - r, big[0][0] + r, big[0][1] + r), fill=255)
        for p, q in zip(big, big[1:]):
            draw.line((p, q), fill=255, width=max(1, round(wide)))
            draw.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), fill=255)
    for x, y, rr in dots:
        draw.ellipse(((x - rr) * S, (y - rr) * S, (x + rr) * S, (y + rr) * S), fill=255)
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def _age(strokes, width):
    """How fresh the light is along the strokes: 0 where the firefly began, 255
    where it finished (key size, soft)."""
    pts = [p for stroke in strokes for p in _even(stroke, 1.0)]
    k = 2
    img = Image.new('L', (SIZE * k, SIZE * k), 0)
    draw = ImageDraw.Draw(img)
    r = width * k / 2
    last = len(pts) - 1
    for i, (x, y) in enumerate(pts):
        v = round(255 * i / max(1, last))
        draw.ellipse((x * k - r, y * k - r, x * k + r, y * k + r), fill=v)
    return img.resize((SIZE, SIZE), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.5))


def _trail(strokes, light, pen=PEN, dots=()):
    """(the trail's own light, how much light each place gives off): the
    strokes and dots as light, fading toward where the firefly began."""
    full = _pen(strokes, pen, dots)
    mid = _pen(strokes, pen * 0.58, [(x, y, r * 0.58) for x, y, r in dots]).filter(ImageFilter.GaussianBlur(0.9))
    core = _pen(strokes, pen * 0.26, [(x, y, r * 0.26) for x, y, r in dots]).filter(ImageFilter.GaussianBlur(1.0))
    depth = ImageChops.add(ImageChops.add(_scaled(full, 0.5), _scaled(mid, 0.3)), _scaled(core, 0.2))
    img = _paint(depth, _ramp(light['ramp']))
    if 'old' in light and strokes:
        age = _age(strokes, pen * 1.6)
        img = Image.composite(img, _paint(depth, _ramp(light['old'])), age)
        full = ImageChops.multiply(full, age.point(lambda v: int(255 * (FADE + (1 - FADE) * v / 255))))
    return img, full


def _glow(full, light, k=1.0):
    near, mid, far = light['glow']
    img = _tint(full.filter(ImageFilter.GaussianBlur(3.0)), near, 0.55 * k)
    img = ImageChops.add(img, _tint(full.filter(ImageFilter.GaussianBlur(9.0)), mid, 0.75 * k))
    return ImageChops.add(img, _tint(full.filter(ImageFilter.GaussianBlur(22.0)), far, 0.9 * k))


# -- the meadow ----------------------------------------------------------------

def _column(stops, top, bottom):
    img = Image.new('RGB', (1, SIZE))
    for y in range(SIZE):
        u = max(0.0, min(1.0, (y - top) / (bottom - top)))
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if u <= b:
                img.putpixel((0, y), _mix(ca, cb, (u - a) / (b - a)))
                break
    return img.resize((SIZE, SIZE), Image.BILINEAR)


@lru_cache(maxsize=1)
def _sky():
    return _column(SKY, 0, HORIZON)


@lru_cache(maxsize=1)
def _floor():
    return _column(FLOOR, HORIZON, SIZE)


@lru_cache(maxsize=1)
def _grass_height():
    """How much of the light from above a blade takes at each height: its upper part the most."""
    img = Image.new('L', (1, SIZE), 0)
    for y in range(SIZE):
        img.putpixel((0, y), round(255 * (1.0 - _smooth((y - GRASS_TOP) / (SIZE - GRASS_TOP))) ** 1.5))
    return img.resize((SIZE, SIZE), Image.BILINEAR)


@lru_cache(maxsize=1)
def _grass_colour():
    return ImageChops.multiply(_column(GRASS, GRASS_TOP, SIZE), _vignette())


@lru_cache(maxsize=8)
def _row_land(row):
    """One row's stretch of treeline and meadow, in page x: (crowns, spruces, blades, mist waves)."""
    rng = random.Random(4100 + 37 * row)
    crowns = []
    x = -30.0
    while x < PAGE_W + 30:
        w = rng.uniform(9, 17)
        crowns.append((x, HORIZON - rng.uniform(6, 15), w, rng.randrange(1 << 30)))
        x += w * rng.uniform(0.45, 0.8)
    spruces = []
    x = rng.uniform(-10, 40)
    while x < PAGE_W + 20:
        spruces.append((x, rng.uniform(17, 27), rng.uniform(0.85, 1.12)))
        x += rng.uniform(70, 150)
    blades = []
    x = -12.0
    while x < PAGE_W + 12:
        blades.append((x, rng.uniform(0.45, 1.0), rng.uniform(1.6, 2.9), rng.gauss(0, 0.15), rng.gauss(0, 0.22),
                       rng.random()))
        x += rng.uniform(1.3, 3.0)
    waves = [(rng.uniform(0.004, 0.03), rng.uniform(0, 2 * math.pi), rng.uniform(0.4, 1.0)) for _ in range(5)]
    return crowns, spruces, blades, waves


def _land(row, col):
    """(trees and floor, the trees' moonlit rim, grass, the grass's upper edges) for one key, as masks."""
    crowns, spruces, blades, _ = _row_land(row)
    x0 = col * PITCH
    n = SIZE * S
    land = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(land)
    for cx, top, w, seed in crowns:
        if cx + w < x0 - 4 or cx - w > x0 + SIZE + 4:
            continue
        rng = random.Random(seed)
        h = HORIZON + 3 - top
        cy = top + h / 2
        for _ in range(int(w * h / 10) + 6):
            a = rng.uniform(0, 2 * math.pi)
            rr = rng.random() ** 0.5
            r = rng.uniform(1.6, 3.0)
            px, py = cx - x0 + math.cos(a) * rr * (w / 2 - r), cy + math.sin(a) * rr * (h / 2 - r)
            draw.ellipse(((px - r) * S, (py - r) * S, (px + r) * S, (py + r) * S), fill=255)
    for sx, h, k in spruces:
        x = sx - x0
        if x < -20 or x > SIZE + 20:
            continue
        top = HORIZON - h
        left, right = [], []
        tiers = 6
        for i in range(tiers + 1):
            f = i / tiers
            y = top + h * f
            w = (0.6 + h * 0.24 * f ** 1.1) * k
            left += [(x - w * 0.6, y - 1.4), (x - w, y + 1.1)]
            right += [(x + w * 0.6, y - 1.4), (x + w, y + 1.1)]
        pts = [(x, top - 2)] + right + left[::-1]
        draw.polygon([(px * S, py * S) for px, py in pts], fill=255)
    draw.rectangle((0, (HORIZON - 1) * S, n, n), fill=255)
    rim = ImageChops.subtract(land, ImageChops.offset(land, -S, S)).filter(ImageFilter.GaussianBlur(S * 0.6))
    grass = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(grass)
    for bx, h, w, lean, curl, kind in blades:
        x = bx - x0
        if x < -10 or x > SIZE + 10:
            continue
        side = 1.0 - min(x, SIZE - x) / (SIZE / 2)          # 0 in the middle of the key, 1 at its sides
        h *= (SIZE - GRASS_TOP) * (0.72 + 0.28 * side * side)
        left, right = [], []
        tip = (x, SIZE)
        for j in range(7):
            s = j / 6
            bend = lean * s + curl * s * s
            px = x + h * math.sin(bend) * s
            py = SIZE + 2 - h * s * math.cos(bend * 0.6)
            half = w * (1 - s) ** 0.9 * 0.5 + 0.12
            left.append(((px - half) * S, py * S))
            right.append(((px + half) * S, py * S))
            tip = (px, py)
        draw.polygon(left + right[::-1], fill=255)
        if kind < 0.08 and h > 26:                           # now and then a seed head
            tx, ty = tip
            draw.ellipse(((tx - 1.3) * S, (ty - 4.2) * S, (tx + 1.3) * S, (ty + 0.6) * S), fill=255)
    tips = ImageChops.subtract(grass, ImageChops.offset(grass, 0, round(1.5 * S))).filter(ImageFilter.GaussianBlur(S * 0.5))

    def small(m):
        return m.resize((SIZE, SIZE), Image.LANCZOS)
    return small(land), small(rim), small(grass), small(tips)


def _mist(row, col):
    _, _, _, waves = _row_land(row)
    x0 = col * PITCH
    img = Image.new('L', (SIZE, SIZE), 0)
    px = img.load()
    total = sum(a for _, _, a in waves)
    for x in range(SIZE):
        v = sum(a * math.sin(f * (x0 + x) + p) for f, p, a in waves) / total
        dens = _smooth(0.5 + 0.9 * v)
        for y in range(HORIZON - 16, HORIZON + 12):
            prof = math.exp(-((y - (HORIZON - 2)) / 6.5) ** 2)
            px[x, y] = int(255 * prof * (0.35 + 0.65 * dens))
    return img.filter(ImageFilter.GaussianBlur(2.0))


@lru_cache(maxsize=1)
def _milky_noise():
    rng = random.Random(77)
    w, h = PAGE_W // 16 + 4, (5 * PITCH) // 16 + 4
    img = Image.new('L', (w, h))
    img.putdata([rng.randrange(256) for _ in range(w * h)])
    return img.filter(ImageFilter.GaussianBlur(1.2))


def _band(gx, gy):
    """How deep in the milky way a point of the page is (page pixels): 0..1."""
    ax, ay, bx, by = BAND
    ux, uy = bx - ax, by - ay
    across = ((gx - ax) * -uy + (gy - ay) * ux) / math.hypot(ux, uy)
    return math.exp(-(across / BAND_WIDE) ** 2)


def _milky(row, col):
    """The milky way's glow, running across the page from top right to bottom left."""
    x0, y0 = col * PITCH, row * PITCH
    noise = _milky_noise()
    lo, hi = noise.getextrema()
    k = 8
    small = Image.new('RGB', (SIZE // k + 1, SIZE // k + 1))
    px = small.load()
    npx = noise.load()
    for j in range(small.height):
        for i in range(small.width):
            gx, gy = x0 + i * k, y0 + j * k
            nv = (npx[min(noise.width - 1, gx // 16), min(noise.height - 1, gy // 16)] - lo) / max(1, hi - lo)
            band = _band(gx, gy) * (0.25 + 1.1 * nv * nv) * _smooth((HORIZON - 4 - j * k) / 40)
            px[i, j] = tuple(int(c * band) for c in BAND_GLOW)
    return small.resize((SIZE + k, SIZE + k), Image.BICUBIC).crop((0, 0, SIZE, SIZE))


def _stars(row, col):
    """The stars in this key's sky (key size RGB, as light to add): a few bright
    ones anywhere, and the milky way's dust where it runs."""
    rng = random.Random(9000 + 31 * row + 7 * col)
    n = SIZE * S
    layers = {c: Image.new('L', (n, n), 0) for c in STARS}
    draws = {c: ImageDraw.Draw(m) for c, m in layers.items()}
    for _ in range(rng.randint(15, 21)):
        x, y = rng.uniform(10, SIZE - 10), rng.uniform(8, HORIZON - 22)
        r = rng.choice((0.45, 0.5, 0.55, 0.6, 0.7, 0.8, 0.95)) * S
        v = int(255 * rng.uniform(0.35, 1.0) * _smooth((HORIZON - 14 - y) / 50))
        c = rng.choices(STARS, (5, 4, 2, 1))[0]
        draws[c].ellipse((x * S - r, y * S - r, x * S + r, y * S + r), fill=v)
    for _ in range(BAND_DUST):
        x, y = rng.uniform(6, SIZE - 6), rng.uniform(4, HORIZON - 12)
        if rng.random() > _band(col * PITCH + x, row * PITCH + y) ** 1.5:
            continue
        r = rng.uniform(0.32, 0.5) * S
        v = int(255 * rng.uniform(0.18, 0.55) * _smooth((HORIZON - 10 - y) / 45))
        c = rng.choices(STARS, (4, 4, 1, 1))[0]
        draws[c].ellipse((x * S - r, y * S - r, x * S + r, y * S + r), fill=v)
    img = Image.new('RGB', (SIZE, SIZE), (0, 0, 0))
    for c, m in layers.items():
        img = ImageChops.add(img, _tint(m.resize((SIZE, SIZE), Image.LANCZOS), c))
    return img


def _moon(img, x, y, r):
    """A crescent with earthshine and a cool halo, at (x, y), radius r."""
    halo = Image.new('L', (SIZE, SIZE), 0)
    ImageDraw.Draw(halo).ellipse((x - r * 1.2, y - r * 1.2, x + r * 1.2, y + r * 1.2), fill=255)
    img = ImageChops.add(img, _tint(halo.filter(ImageFilter.GaussianBlur(r * 1.3)), (60, 80, 150), 0.55))
    img = ImageChops.add(img, _tint(halo.filter(ImageFilter.GaussianBlur(r * 3.2)), (30, 44, 96), 0.7))
    n = SIZE * S
    disc = Image.new('L', (n, n), 0)
    ImageDraw.Draw(disc).ellipse(((x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S), fill=255)
    bite = Image.new('L', (n, n), 0)
    off = r * 0.55
    ImageDraw.Draw(bite).ellipse(((x - r - off) * S, (y - r - off * 0.7) * S, (x + r - off) * S, (y + r - off * 0.7) * S),
                                 fill=255)
    lit = ImageChops.subtract(disc, bite).resize((SIZE, SIZE), Image.LANCZOS)
    disc = disc.resize((SIZE, SIZE), Image.LANCZOS)
    img.paste(EARTHSHINE, (0, 0), _scaled(disc, 0.45))
    img.paste(MOON, (0, 0), lit)
    return img


@lru_cache(maxsize=1)
def _vignette():
    """Dark toward the key's rim, so no bright square edge meets the black panel."""
    n = SIZE // 4
    img = Image.new('L', (n, n), 0)
    px = img.load()
    for y in range(n):
        for x in range(n):
            u = abs((x + 0.5) / n * 2 - 1)
            v = abs((y + 0.5) / n * 2 - 1)
            d = (u ** 5 + v ** 5) ** 0.2
            px[x, y] = int(255 * (0.22 + 0.78 * (1 - _smooth((d - 0.55) / 0.45))))
    return Image.merge('RGB', (img.resize((SIZE, SIZE), Image.BICUBIC),) * 3)


def _distant(row, col, img):
    """A few far fireflies by the trees, faint, each on its own."""
    rng = random.Random(5100 + 13 * row + 5 * col)
    spots = Image.new('L', (SIZE * 2, SIZE * 2), 0)
    draw = ImageDraw.Draw(spots)
    for _ in range(rng.randint(1, 3)):
        x, y = rng.uniform(20, SIZE - 20), rng.uniform(HORIZON + 3, HORIZON + 12)
        r = rng.uniform(0.7, 1.1)
        draw.ellipse(((x - r) * 2, (y - r) * 2, (x + r) * 2, (y + r) * 2), fill=rng.randint(150, 230))
    spots = spots.resize((SIZE, SIZE), Image.LANCZOS)
    img = ImageChops.add(img, _tint(spots.filter(ImageFilter.GaussianBlur(2.0)), (90, 200, 10), 1.4))
    return ImageChops.add(img, _tint(spots, (200, 255, 90), 1.0))


def _meadow(row, col, full, light, moon=None, far=True):
    """The night behind a key: sky, milky way, stars, moon, trees, mist, floor
    (RGB), and the grass's masks, drawn over the light's glow later. full: where
    the sign's light is; no star shows through it, and the mist catches it."""
    img = ImageChops.add(_sky(), _milky(row, col))
    clear = ImageOps.invert(_scaled(full.filter(ImageFilter.GaussianBlur(2.5)), 3.0))
    img = ImageChops.add(img, ImageChops.multiply(_stars(row, col), Image.merge('RGB', (clear,) * 3)))
    if moon:
        img = _moon(img, *moon)
    land, rim, grass, tips = _land(row, col)
    img.paste(TREES, (0, 0), land)
    below = Image.new('L', (SIZE, SIZE), 0)
    ImageDraw.Draw(below).rectangle((0, HORIZON + 2, SIZE, SIZE), fill=255)
    img.paste(_floor(), (0, 0), below.filter(ImageFilter.GaussianBlur(2)))
    img = ImageChops.add(img, _tint(rim, TREE_RIM, 0.45))
    mist = _mist(row, col)
    img.paste(MIST, (0, 0), _scaled(mist, 0.24))
    near = _scaled(full.filter(ImageFilter.GaussianBlur(10.0)), 4.0)
    img = ImageChops.add(img, _tint(ImageChops.multiply(mist, near), light['wash'], 0.30))
    if far:
        img = _distant(row, col, img)
    return img, grass, tips, below


# -- a key ---------------------------------------------------------------------

def _compose(row, col, strokes, light, pen=PEN, dots=(), moon=None, far=True, head=True):
    trail, full = _trail(strokes, light, pen, dots)
    img, grass, tips, below = _meadow(row, col, full, light, moon, far)
    img = ImageChops.multiply(img, _vignette())
    # its light on the ground below, faint: the grass takes most of it
    pool = ImageChops.offset(full, 0, 16).filter(ImageFilter.GaussianBlur(12.0))
    img = ImageChops.add(img, _tint(ImageChops.multiply(_scaled(pool, 2.0), below), light['wash'], 0.12))
    img = ImageChops.add(img, _glow(full, light, 0.8))
    # the grass at the foot, dark against the meadow, lit from above where the light is near
    img.paste(_grass_colour(), (0, 0), grass)
    img = ImageChops.add(img, _tint(ImageChops.multiply(tips, _vignette().getchannel(0)), GRASS_RIM, 0.5))
    reach = _scaled(full.filter(ImageFilter.GaussianBlur(13.0)), 4.5)
    lit = ImageChops.multiply(ImageChops.multiply(grass, reach), _grass_height())
    img = ImageChops.add(img, _tint(lit, light['wash'], 0.55))
    img = ImageChops.add(img, _tint(ImageChops.multiply(tips, reach), light['glow'][0], 1.0))
    img = ImageChops.add(img, _glow(full, light, 0.22))
    img = ImageChops.add(img, trail)
    if head and strokes:                 # the lantern, still glowing where it finished
        x, y = strokes[-1][-1]
        spot = Image.new('L', (SIZE * 2, SIZE * 2), 0)
        r = pen * 0.5
        ImageDraw.Draw(spot).ellipse(((x - r) * 2, (y - r) * 2, (x + r) * 2, (y + r) * 2), fill=255)
        spot = spot.resize((SIZE, SIZE), Image.LANCZOS)
        img = ImageChops.add(img, _tint(spot.filter(ImageFilter.GaussianBlur(pen * 0.9)), light['glow'][0], 0.75))
        img = ImageChops.add(img, _tint(spot.filter(ImageFilter.GaussianBlur(pen * 0.25)), (255, 255, 110), 0.35))
    return img


def _sign(label):
    if len(label) == 1 and label in '0123456789':
        return _centred(_digit(label), SIZE / 2, TOP), ()
    if label == '.':
        return [], ((SIZE / 2, TOP + H + PEN / 2 - DOT, DOT),)
    raise KeyError(label)


def _door():
    """The door's 123: its strokes, each digit's light DOOR_GAP from the last,
    the whole centred on the key with its middle on the families' line."""
    w, h = DOOR_BOX
    digits = [_digit(ch, w, h) for ch in '123']
    wide = [max(x for pts in d for x, _ in pts) - min(x for pts in d for x, _ in pts) + DOOR_PEN for d in digits]
    x = SIZE / 2 - (sum(wide) + DOOR_GAP * (len(digits) - 1)) / 2
    strokes = []
    for d, dw in zip(digits, wide):
        strokes += _centred(d, x + dw / 2, pad.DOOR_Y - h / 2)
        x += dw + DOOR_GAP
    return strokes


def _arrow():
    """Back's strokes: the shaft, then the head in one stroke."""
    y, half, arm = TOP + H / 2, 37.0, 30.0
    tip = SIZE / 2 - half
    return [_line((SIZE / 2 + half, y), (tip, y)),
            _chain(_line((tip + arm, y - arm), (tip, y)), _line((tip, y), (tip + arm, y + arm)))]


@lru_cache(maxsize=None)
def _picture(label):
    row, col = PLACE[label]
    if label == 'back':
        return _compose(row, col, _arrow(), MOONLIGHT, PEN, head=False)
    if label == 'door':
        return _compose(row, col, _door(), FIREFLY, DOOR_PEN, moon=(127, 29, 9.0), head=False)
    strokes, dots = _sign(label)
    return _compose(row, col, strokes, FIREFLY, PEN, dots, far=label != '.', head=label != '.')


def picture(label):
    """The key's picture: a new 160 x 160 RGB image. label: '0'..'9', '.',
    'back' or 'door'; any other raises KeyError."""
    if label not in LABELS:
        raise KeyError(label)
    return _picture(label).copy()


def sign(label):
    """The sign's trail, alone, its pen's whole width (L, key size): what the
    tests measure against the families' size (pad_keys.DIGIT_H)."""
    if label not in LABELS:
        raise KeyError(label)
    if label == 'back':
        return _pen(_arrow(), PEN)
    if label == 'door':
        return _pen(_door(), DOOR_PEN)
    strokes, dots = _sign(label)
    return _pen(strokes, PEN, dots)

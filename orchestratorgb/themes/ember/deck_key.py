"""The ember key: live coals in their flame.

Two chunks of char lean together with a red-hot chip between their feet; the
fire's heart glows in the gap and a flame stands up out of it. The coals are
faceted and nearly black: the faces turned up to the flame catch its light,
the edges facing it carry a thin bright rim, the sides facing the heart glow
through from red to orange, and fine cracks run gold. The flame is three
tongues in three clean layers (red, orange, a tinted gold core that pales
into the heart), each layer shaded by how deep in the flame it is.

Motion (6 s loop, every part in whole cycles):
  the tongues sway on waves that travel up them, bulges climb their edges and
      the two side tongues lick up and down against each other;
  the coals breathe: heat drifts over them, each one on its own slow clock;
  once a loop the bellows: a deep breath (in fast, out slow) lifts the flame,
      brightens the heart and the coals, and throws three sparks that dart
      up, slow and hang, cooling from gold to red. Now and then a lone spark.
POSTER_S is the top of that breath, before its sparks: the tallest flame and
the brightest heart, so the sleeping still keeps its shape.

Everything hot is drawn as heat (0-255) and coloured through one ramp, the
theme's palette continued to its tinted white-hot, so nothing goes pure white.
Drawn with PIL at 2x; the coals' unchanging parts are made once.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

LOOP_S = 6.0
POSTER_S = 4.0
KEY = 160
SS = 2                                 # drawn at 2x, then scaled down
S = KEY * SS
TWO_PI = 2 * math.pi

# heat -> colour: anims.EMBER_PALETTE, then on to WHITE_HOT
HEAT = ((0, (0, 0, 0)), (28, (26, 0, 0)), (64, (84, 2, 0)), (104, (170, 8, 0)),
        (146, (255, 45, 0)), (188, (255, 115, 4)), (226, (255, 180, 36)), (255, (255, 226, 150)))

# the coals, in key pixels, back to front: (outline, the face turned up to the
# flame, how much its front glows on its own)
COALS = (
    (((28, 140), (31, 118), (44, 104), (63, 106), (76, 124), (72, 138), (56, 144)),
     ((31, 118), (44, 104), (63, 106), (74, 121), (54, 120)), 0.0),
    (((88, 128), (96, 106), (112, 94), (128, 100), (134, 120), (128, 138), (108, 145), (92, 140)),
     ((96, 106), (112, 94), (128, 100), (134, 120), (114, 115)), 0.0),
    (((62, 144), (66, 135), (77, 132), (86, 137), (87, 144)),
     ((66, 135), (77, 132), (86, 137), (75, 138)), 0.5),
)
CRACKS = (                             # as (x, y, width) runs
    ((90, 120, 2.2), (100, 126, 1.9), (109, 124, 1.5), (118, 130, 1.1), (126, 135, 0.6)),
    ((109, 124, 1.3), (107, 133, 1.1), (110, 141, 0.6)),
    ((74, 122, 1.9), (64, 127, 1.6), (58, 137, 1.1), (50, 141, 0.6)),
    ((51, 107, 0.7), (56, 114, 1.2), (54, 120, 0.8)),
)
HEART = (81, 122)                      # the fire's heart, in the gap between the coals
LIGHT = (81, 80)                       # where the flame's light falls on the coals from

# the flame's tongues: (x, base y, half width, height, lean, bend, phase, sway,
# how far it licks up and down); angles in radians from upright
TONGUES = ((81, 130, 28, 110, -0.03, 0.26, 0.0, 0.22, 0.0),
           (59, 124, 17, 66, -0.15, 0.14, 4.0, 0.26, 0.08),
           (105, 124, 16, 50, 0.17, -0.14, 2.1, 0.26, 0.10))
BREATH_AT = 4.1                        # s: the top of the bellows' breath
# sparks: (birth s, x, y, drift px/s, launch px/s, life s); the last three fly on the breath
SPARKS = ((0.30, 68, 84, -7, 44, 1.5), (1.55, 96, 80, 9, 38, 1.4), (2.40, 80, 62, 4, 46, 1.4),
          (4.30, 86, 76, 5, 60, 1.7), (4.48, 72, 82, -13, 54, 1.5), (4.70, 95, 78, 15, 50, 1.6))

_PARTS = None                          # everything that never changes, made on the first frame


def _ramp(stops):
    """Three 256-entry tables (r, g, b) through the colour stops."""
    out = ([], [], [])
    for v in range(256):
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= v <= b:
                f = (v - a) / (b - a)
                for ch in range(3):
                    out[ch].append(round(ca[ch] + (cb[ch] - ca[ch]) * f))
                break
    return out


RAMP = _ramp(HEAT)


def _glow(heat):
    """A heat picture (L) in its colours (RGB)."""
    return Image.merge("RGB", tuple(heat.point(table) for table in RAMP))


def _scale(img, k, top=255):
    return img.point(lambda v: min(top, int(v * k)))


def _tint(color, mask):
    return ImageChops.multiply(Image.new("RGB", mask.size, color), Image.merge("RGB", (mask,) * 3))


def _firm(mask, radius, soft=1.6):
    """Round a mask's corners: blur it, then pull the edge tight again."""
    gain = 2.5 * radius / soft
    return mask.filter(ImageFilter.GaussianBlur(radius)).point(
        lambda v: max(0, min(255, int((v - 128) * gain + 128))))


def _fade(y0, y1, top, bottom, mode="RGB"):
    """From top at key row y0 to bottom at y1, flat outside."""
    col = Image.new(mode, (1, S))
    px = col.load()
    for y in range(S):
        f = max(0.0, min(1.0, (y / SS - y0) / (y1 - y0)))
        px[0, y] = int(top + (bottom - top) * f) if mode == "L" else tuple(
            int(a + (b - a) * f) for a, b in zip(top, bottom))
    return col.resize((S, S))


def _shape(points, blur=0.0):
    m = Image.new("L", (S, S))
    ImageDraw.Draw(m).polygon([(x * SS, y * SS) for x, y in points], fill=255)
    return m.filter(ImageFilter.GaussianBlur(blur * SS)) if blur else m


def _spot(cx, cy, rx, ry):
    """A soft round patch of light (L), brightest at (cx, cy)."""
    n = KEY // 2
    patch = bytes(int(255 * math.exp(-(((i * 2 + 1 - cx) / rx) ** 2 + ((j * 2 + 1 - cy) / ry) ** 2)))
                  for j in range(n) for i in range(n))
    return Image.frombytes("L", (n, n), patch).resize((S, S), Image.BICUBIC)


def _build():
    parts = {}
    coal = Image.new("RGB", (S, S))                # the coals as they are with no light on them…
    rims = Image.new("RGB", (S, S))                # …and the bright rims the flame gives them
    crust = Image.new("L", (S, S))                 # where there is coal
    faces = Image.new("L", (S, S))                 # where a coal's upturned face shows
    black = Image.new("RGB", (S, S))
    sheen = _spot(LIGHT[0], LIGHT[1] + 22, 30, 22)
    reach = _fade(100, 140, 255, 40, "L")          # less of the flame's light reaches the lower edges
    for outline, face, _ in COALS:
        m = _firm(_shape(outline), 0.9 * SS)
        up = _shape(face, 0.5)
        top, bottom = min(y for _, y in outline), max(y for _, y in outline)
        body = _fade(top, bottom, (20, 8, 6), (6, 2, 2))
        body.paste(ImageChops.add(_fade(top, bottom, (40, 17, 10), (24, 10, 7)), _tint((52, 20, 6), sheen)),
                   (0, 0), up)
        cx, cy = sum(x for x, _ in outline) / len(outline), sum(y for _, y in outline) / len(outline)
        dx, dy = LIGHT[0] - cx, LIGHT[1] - cy
        far = math.hypot(dx, dy)
        away = m.transform(m.size, Image.AFFINE, (1, 0, dx / far * 1.2 * SS, 0, 1, dy / far * 1.2 * SS))
        rim = ImageChops.subtract(m, away).filter(ImageFilter.GaussianBlur(0.4 * SS))
        coal.paste(body, (0, 0), m)
        rims.paste(black, (0, 0), m)
        rims = ImageChops.add(rims, _tint((255, 122, 26), ImageChops.multiply(rim, reach)))
        crust = ImageChops.lighter(crust, m)
        faces.paste(0, (0, 0), m)
        faces = ImageChops.lighter(faces, ImageChops.multiply(up, m))
    parts['coal'], parts['rims'], parts['crust'] = coal, rims, crust
    parts['haze'] = Image.merge("RGB", (crust.point(lambda v: 255 - int(v * 0.6)),) * 3)   # bloom spares the coals

    # the coals' own heat: the cracks, the sides facing the heart, the chip's whole front
    lines = Image.new("L", (S, S))
    d = ImageDraw.Draw(lines)
    for run in CRACKS:
        for (x0, y0, w0), (x1, y1, w1) in zip(run, run[1:]):
            for i in range(25):
                f = i / 24
                x, y, r = (x0 + (x1 - x0) * f) * SS, (y0 + (y1 - y0) * f) * SS, (w0 + (w1 - w0) * f) * SS / 2
                d.ellipse((x - r, y - r, x + r, y + r), fill=255)
    lines = _scale(lines.filter(ImageFilter.GaussianBlur(0.7 * SS)), 0.80)
    side = _scale(ImageChops.multiply(_spot(*HEART, 24, 27), ImageChops.invert(faces)), 0.85)
    front = Image.new("L", (S, S))
    d = ImageDraw.Draw(front)
    for outline, face, hot in COALS:
        d.polygon([(x * SS, y * SS) for x, y in outline], fill=int(255 * hot))
        d.polygon([(x * SS, y * SS) for x, y in face], fill=int(255 * hot * 0.25))
    side = ImageChops.lighter(side, front.filter(ImageFilter.GaussianBlur(0.6 * SS)))
    parts['ember'] = ImageChops.multiply(ImageChops.lighter(lines, side), crust)
    parts['outlines'] = [[(x * SS, y * SS) for x, y in outline] for outline, _, _ in COALS]

    parts['heart'] = _spot(*HEART, 16, 27)
    parts['night'] = _fade(0, 160, (6, 2, 2), (15, 4, 2))
    floor = Image.new("L", (S, S))
    ImageDraw.Draw(floor).ellipse((24 * SS, 133 * SS, 136 * SS, 154 * SS), fill=255)
    parts['floor'] = _tint((120, 26, 0), floor.filter(ImageFilter.GaussianBlur(7 * SS)))
    parts['cool'] = _fade(14, 74, 190, 255, "L")   # the flame cools toward its tips
    n = 40                                         # the grid the drifting heat is worked out on
    parts['grid'] = [((i + 0.5) * KEY / n, (j + 0.5) * KEY / n) for j in range(n) for i in range(n)]
    parts['near'] = [math.exp(-(((x - HEART[0]) / 42) ** 2 + ((y - HEART[1]) / 30) ** 2)) for x, y in parts['grid']]
    return parts


def _breath(t):
    """How hard the fire is drawing: a slow irregular wander round 0.3, and once a
    loop the bellows, up to about 0.75 (in fast, out slow)."""
    p = TWO_PI * t / LOOP_S
    d = (t - BREATH_AT + LOOP_S / 2) % LOOP_S - LOOP_S / 2
    swell = math.exp(-(d / (0.45 if d < 0 else 0.95)) ** 2)
    return 0.30 + 0.10 * math.sin(p - 0.6) + 0.06 * math.sin(2 * p + 1.9) + 0.54 * swell


def _drift(parts, t, breath):
    """The heat that wanders over the coals (L): strongest near the heart, three slow waves across it."""
    p = TWO_PI * t / LOOP_S
    base = 0.66 + 0.34 * breath
    out = bytearray(len(parts['grid']))
    for k, ((x, y), near) in enumerate(zip(parts['grid'], parts['near'])):
        v = ((0.34 + 0.66 * near) * base
             + 0.13 * math.sin(p - 0.055 * x - 0.03 * y + 1.0)
             + 0.09 * math.sin(2 * p + 0.085 * x - 0.06 * y)
             + 0.05 * math.sin(3 * p - 0.13 * x + 0.11 * y + 2.0))
        out[k] = max(0, min(255, int(v * 255)))
    return Image.frombytes("L", (40, 40), bytes(out)).resize((S, S), Image.BICUBIC)


def _tongue(x0, y0, length, width, lean, bend, t, phase, sway):
    """A flame tongue's outline: a centreline that bends as waves travel up it,
    a belly low down and a long point, bulges climbing its two edges."""
    p = TWO_PI * t / LOOP_S
    n = 30
    left, right = [], []
    x, y, step = x0, y0, length / n
    for j in range(n + 1):
        s = j / n
        angle = (lean + bend * s * s + sway * s ** 1.3 * math.sin(3 * p - 4.4 * s + phase)
                 + 0.45 * sway * s * s * math.sin(5 * p - 7.5 * s + 2.3 * phase))
        w = width * (1 - s) ** 1.3 * (0.55 + 2.2 * s) / 0.765
        bulge = 0.07 * math.sin(math.pi * s) ** 0.5
        wl = w * (1 + bulge * math.sin(4 * p - 9.0 * s + phase))
        wr = w * (1 + bulge * math.sin(4 * p - 9.0 * s + phase + 2.2))
        left.append(((x - wl * math.cos(angle)) * SS, (y - wl * math.sin(angle)) * SS))
        right.append(((x + wr * math.cos(angle)) * SS, (y + wr * math.sin(angle)) * SS))
        x += math.sin(angle) * step
        y -= math.cos(angle) * step
    return left + right[::-1]


def _flame(parts, t, breath):
    """The flame as (heat, outline): three layers, each hotter toward its middle."""
    p = TWO_PI * t / LOOP_S
    out, mid, core = (Image.new("L", (S, S)) for _ in range(3))
    do, dm, dc = ImageDraw.Draw(out), ImageDraw.Draw(mid), ImageDraw.Draw(core)
    for i, (x, base, w, h, lean, bend, ph, sway, lick) in enumerate(TONGUES):
        h *= (1 + 0.05 * math.sin(5 * p + ph) + 0.03 * math.sin(7 * p + 2 * ph) + lick * math.sin(2 * p + ph)
              + 0.16 * (breath - 0.4))
        do.polygon(_tongue(x, base, h, w, lean, bend, t, ph, sway), fill=255)
        dm.polygon(_tongue(x, base - 4, h * 0.70, w * 0.66, lean, bend, t, ph + 0.5, sway * 0.85), fill=255)
        if i == 0:
            dc.polygon(_tongue(x, base - 4, h * 0.50, w * 0.44, lean, bend, t, ph + 0.9, sway * 0.7), fill=255)
    deep = out.filter(ImageFilter.GaussianBlur(6 * SS)).point(lambda v: max(0, min(255, (v - 120) * 2)))
    inner = mid.filter(ImageFilter.GaussianBlur(4 * SS)).point(lambda v: max(0, min(255, (v - 120) * 2)))
    out = out.filter(ImageFilter.GaussianBlur(0.6 * SS))
    mid = mid.filter(ImageFilter.GaussianBlur(0.9 * SS))
    core = core.filter(ImageFilter.GaussianBlur(1.5 * SS))
    heat = ImageChops.add(_scale(deep, 0.13), _scale(mid, 0.15), 1, 134)
    heat = ImageChops.add(heat, ImageChops.add(_scale(inner, 0.04), _scale(core, 0.16)))
    return ImageChops.multiply(heat, parts['cool']), out


def render(t):
    global _PARTS
    parts = _PARTS = _PARTS or _build()
    t %= LOOP_S
    p = TWO_PI * t / LOOP_S
    breath = _breath(t)
    img = ImageChops.add(parts['night'], _scale(parts['floor'], 0.6 + 0.5 * breath))

    # the fire behind the coals: the flame, and the heart showing between them
    heat, outline = _flame(parts, t, breath)
    fire = Image.new("RGB", (S, S))
    fire.paste(_glow(heat), (0, 0), outline)
    fire = ImageChops.lighter(fire, _glow(_scale(parts['heart'], 0.80 + 0.20 * breath)))
    img = ImageChops.add(img, fire)

    # the coals: their rims flicker with the flame, and each glows through on its own clock
    flicker = 0.80 + 0.10 * math.sin(5 * p) + 0.30 * (breath - 0.4)
    img.paste(ImageChops.add(parts['coal'], _scale(parts['rims'], flicker)), (0, 0), parts['crust'])
    own = Image.new("L", (S, S))
    d = ImageDraw.Draw(own)
    for i, shape in enumerate(parts['outlines']):
        beat = 0.5 + 0.5 * math.sin((1 + i % 2) * p + 2.4 * i)
        d.polygon(shape, fill=int(255 * (0.50 + 0.25 * breath + 0.25 * beat)))
    own = ImageChops.multiply(own.filter(ImageFilter.GaussianBlur(2 * SS)), _drift(parts, t, breath))
    ember = _glow(_scale(ImageChops.multiply(parts['ember'], own), 2.2, 184))
    img = ImageChops.add(img, ember)

    # bloom: a tight one, and a wide soft one for the air round the fire
    small = ImageChops.add(ember, fire).resize((S // 4, S // 4), Image.BILINEAR)
    tight = small.filter(ImageFilter.GaussianBlur(5)).resize((S, S), Image.BILINEAR)
    wide = small.resize((S // 8, S // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(6)).resize((S, S), Image.BILINEAR)
    bloom = ImageChops.add(_scale(tight, 0.36), _scale(wide, 0.34))
    img = ImageChops.screen(img, ImageChops.multiply(bloom, parts['haze']))

    # sparks: each darts up, slows and hangs, cooling from gold to red
    sparks = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(sparks)
    for born, x0, y0, drift, launch, life in SPARKS:
        age = (t - born) % LOOP_S
        if age >= life:
            continue
        q = age / life

        def at(age):
            return (x0 + drift * age + 2.5 * math.sin(5.0 * age + born),
                    y0 - launch * 0.55 * (1 - math.exp(-age / 0.55)) - 7 * age)
        (x, y), (xb, yb) = at(age), at(max(0.0, age - 0.05))
        level = min(1.0, q / 0.08) * (1 - q) ** 0.7
        warmth = max(0, min(255, int(262 - 175 * q)))
        color = tuple(int(table[warmth] * level) for table in RAMP)
        r = (1.7 - 0.6 * q) * SS
        d.line((xb * SS, yb * SS, x * SS, y * SS), fill=color, width=max(1, round(2 * r)))
        d.ellipse((x * SS - r, y * SS - r, x * SS + r, y * SS + r), fill=color)
    img = ImageChops.add(img, sparks.filter(ImageFilter.GaussianBlur(1.8 * SS)))
    img = ImageChops.add(img, sparks.filter(ImageFilter.GaussianBlur(0.35 * SS)))
    return img.resize((KEY, KEY), Image.LANCZOS)

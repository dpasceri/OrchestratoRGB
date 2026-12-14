"""The ember key. A fire in a clearing at dusk.

The distant ridges and pines are still. Twin flames rise out of one
low fire between the coals. A gust lifts the fire and stirs up sparks once a loop.
The flames move in whole cycles over six seconds. The sleeping key shows
the fire near the top of its rise.

Everything hot is drawn as heat (0-255) and coloured through one ramp, the
theme's palette continued to its tinted white-hot, so nothing goes pure white.
Drawn with PIL at 2x. The coals and the clearing are built once.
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
    ((58, 137, 1.0), (55, 130, 1.5), (48, 127, 0.5)),
    ((109, 124, 1.6), (114, 116, 1.5), (112, 110, 0.7)),
    ((51, 107, 0.7), (56, 114, 1.2), (54, 120, 0.8)),
)
HEART = (81, 122)                      # the fire's heart, in the gap between the coals
LIGHT = (81, 80)                       # where the flame's light falls on the coals from

# Flame shapes in key pixels. Lean and bend are fractions of height.
# x, base y, half width, height, lean, bend, phase in radians, sway, vertical motion
TONGUES = ((64, 132, 21, 104, 0.063, -0.42, 0.0, 10, 0.025),
           (96, 131, 20, 88, 0.175, 0.10, 0.93, 9, 0.065),
           (81, 131, 17, 44, 0.054, -0.11, 4.4, 6, 0.07))
BREATH_AT = 4.1                        # s: the top of the bellows' breath
# sparks: (birth s, x, y, drift px/s, launch px/s, life s); the last three fly on the breath
SPARKS = ((0.14, 45, 95, -10, 103, 1.4), (0.68, 110, 86, 14, 94, 1.7),
          (1.40, 66, 63, -13, 72, 1.35), (2.11, 121, 94, 9, 108, 1.5),
          (2.75, 46, 88, -9, 96, 1.5), (3.26, 81, 82, 2, 74, 1.6),
          (5.48, 61, 74, -13, 94, 1.6),
          (4.18, 94, 71, 11, 92, 1.7), (4.37, 52, 93, -15, 109, 1.5),
          (4.64, 104, 79, 17, 82, 1.5))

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


def _clearing():
    """Distant layers catch the last light. The nearest pines frame the fire."""
    sky = _fade(0, 96, (7, 6, 20), (94, 32, 58))
    sky = ImageChops.add(sky, _tint((68, 17, 2), _spot(80, 80, 69, 29)))
    pen = ImageDraw.Draw(sky)

    def ridge(points, colour):
        pen.polygon([(x * SS, y * SS) for x, y in points + [(160, 160), (0, 160)]], fill=colour)

    def pine(x, y, height, colour):
        for f in (0, 0.18, 0.37, 0.56):
            w = height * (0.088 + 0.18 * f)
            top, bottom = y + height * f, y + height * (f + 0.34 + 0.2 * f)
            pen.polygon([(x * SS, top * SS), ((x - w) * SS, bottom * SS),
                         (x * SS, (bottom - 0.045 * height) * SS), ((x + w) * SS, bottom * SS)], fill=colour)

    ridge([(0, 69), (34, 51), (66, 78), (100, 71), (120, 49), (132, 58), (160, 42)], (63, 26, 50))
    ridge([(0, 58), (31, 71), (75, 90), (111, 82), (160, 57)], (39, 18, 39))
    for x, y, h in ((1, 33, 68), (17, 52, 46), (29, 61, 42), (43, 79, 28),
                    (123, 68, 35), (135, 60, 49), (150, 38, 66), (160, 53, 45)):
        pine(x, y, h, (18, 11, 27))
    ridge([(0, 78), (33, 91), (83, 101), (117, 94), (160, 82)], (18, 11, 27))
    for x, y, h in ((13, 33, 86), (30, 70, 48), (128, 72, 49), (146, 45, 79)):
        pine(x, y, h, (6, 5, 14))
    ridge([(0, 96), (35, 107), (98, 119), (160, 96)], (6, 5, 14))
    return sky.filter(ImageFilter.GaussianBlur(0.83 * SS))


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
    lines = _scale(lines.filter(ImageFilter.GaussianBlur(0.9 * SS)), 0.74)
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
    parts['night'] = _clearing()
    floor = Image.new("L", (S, S))
    ImageDraw.Draw(floor).ellipse((24 * SS, 133 * SS, 136 * SS, 154 * SS), fill=255)
    parts['floor'] = _tint((120, 26, 0), floor.filter(ImageFilter.GaussianBlur(7 * SS)))
    parts['cool'] = _fade(14, 74, 220, 255, "L")   # the flame cools toward its tips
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
    left, right = [], []
    for j in range(45):
        s = j / 44
        wave = 3 * p - 7.6 * s + phase
        curl = sway * (math.sin(wave) + 0.32 * math.sin(5 * p - 13 * s + phase))
        x = x0 + length * (lean * s + bend * s * (1 - s)) + s ** 1.35 * curl
        y = y0 - length * s
        w = width * (1 - s) ** 1.20 * (0.62 + 2.65 * s)
        billow = 0.21 * math.sin(math.pi * s)
        left.append(((x - w * (1 + billow * math.sin(wave - 2.5 * s))) * SS, y * SS))
        right.append(((x + w * (1 + billow * math.sin(wave - 3 * s + 2.1))) * SS, y * SS))
    return left + right[::-1]


def _flame(parts, t, breath):
    """The flame as (heat, outline): three layers, each hotter toward its middle."""
    p = TWO_PI * t / LOOP_S
    out, mid, core = (Image.new("L", (S, S)) for _ in range(3))
    do, dm, dc = ImageDraw.Draw(out), ImageDraw.Draw(mid), ImageDraw.Draw(core)
    for i, (x, base, w, h, lean, bend, ph, sway, lick) in enumerate(TONGUES):
        h *= (1 + 0.048 * math.sin(5 * p + ph) + 0.024 * math.sin(7 * p + 2 * ph) + lick * math.sin(2 * p + ph)
              + 0.16 * (breath - 0.4))
        do.polygon(_tongue(x, base, h, w, lean, bend, t, ph, sway), fill=255)
        dm.polygon(_tongue(x, base - 4, h * 0.72, w * 0.64, lean, bend, t, ph + 1.6, sway * 0.84), fill=255)
        if i == 2:
            dc.polygon(_tongue(x, base, h * 0.43, w * 0.28, lean, bend, t, ph, sway), fill=165)
        else:
            dc.polygon(_tongue(x, base - 4, h * 0.51, w * 0.39, lean, bend, t, ph + 2.9, sway * 0.65), fill=255)
    deep = out.filter(ImageFilter.GaussianBlur(6 * SS)).point(lambda v: max(0, min(255, (v - 120) * 2)))
    inner = mid.filter(ImageFilter.GaussianBlur(4 * SS)).point(lambda v: max(0, min(255, (v - 120) * 2)))
    out = out.filter(ImageFilter.GaussianBlur(0.6 * SS))
    mid = mid.filter(ImageFilter.GaussianBlur(0.9 * SS))
    core = core.filter(ImageFilter.GaussianBlur(1.5 * SS))
    heat = ImageChops.add(_scale(deep, 0.17), _scale(mid, 0.20), 1, 122)
    heat = ImageChops.add(heat, ImageChops.add(_scale(inner, 0.055), _scale(core, 0.22)))
    return ImageChops.multiply(heat, parts['cool']), out


def render(t):
    global _PARTS
    parts = _PARTS = _PARTS or _build()
    t %= LOOP_S
    p = TWO_PI * t / LOOP_S
    breath = _breath(t)
    img = ImageChops.add(parts['night'], _scale(parts['floor'], 0.9 + 0.7 * breath))

    # the fire behind the coals: the flame, and the heart showing between them
    heat, outline = _flame(parts, t, breath)
    fire = Image.new("RGB", (S, S))
    fire.paste(_glow(heat), (0, 0), outline)
    fire = ImageChops.lighter(fire, _glow(_scale(parts['heart'], 0.80 + 0.20 * breath)))
    img = ImageChops.lighter(img, fire)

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
    bloom = ImageChops.add(_scale(tight, 0.22), _scale(wide, 0.24))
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
        (x, y), (xb, yb) = at(age), at(max(0.0, age - 0.10))
        level = min(1.0, q / 0.08) * (1 - q) ** 0.7
        warmth = max(0, min(255, int(262 - 175 * q)))
        color = tuple(int(table[warmth] * level) for table in RAMP)
        r = (1.7 - 0.6 * q) * SS
        d.line((xb * SS, yb * SS, x * SS, y * SS), fill=color, width=max(1, round(2 * r)))
        d.ellipse((x * SS - r, y * SS - r, x * SS + r, y * SS + r), fill=color)
    img = ImageChops.add(img, sparks.filter(ImageFilter.GaussianBlur(1.8 * SS)))
    img = ImageChops.add(img, sparks.filter(ImageFilter.GaussianBlur(0.45 * SS)))
    return img.filter(ImageFilter.GaussianBlur(0.93 * SS)).resize((KEY, KEY), Image.LANCZOS)

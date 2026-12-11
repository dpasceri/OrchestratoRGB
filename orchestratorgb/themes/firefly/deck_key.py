"""The firefly key: a firefly hovering in a night meadow under a crescent moon,
its lantern breathing, while the swarm behind it drifts into one synchronized
flash. Drawn with PIL at 2x and scaled down; every motion uses whole cycles per
loop, so the last frame runs into the first."""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

LOOP_S = 4.0
POSTER_S = 0.0             # the still a sleeping key shows
KEY = 160
SS = 2                     # drawn at 2x, then scaled down: smooth edges
S = KEY * SS
TWO_PI = 2 * math.pi


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


_GRADIENTS = {}


def _vgrad(top, bottom, size=(S, S)):
    """Vertical gradient image (cached)."""
    key = (top, bottom, size)
    if key not in _GRADIENTS:
        g = Image.new("RGB", (1, 256))
        px = g.load()
        for i in range(256):
            f = i / 255
            px[0, i] = tuple(int(a + (b - a) * f) for a, b in zip(top, bottom))
        _GRADIENTS[key] = g.resize(size, Image.BILINEAR)
    return _GRADIENTS[key]


def _mask(draw_fn, blur=0.0):
    m = Image.new("L", (S, S))
    draw_fn(ImageDraw.Draw(m))
    return m.filter(ImageFilter.GaussianBlur(blur)) if blur else m


def _fill(canvas, mask, fill):
    """Paint fill (a color or an image) through mask."""
    if isinstance(fill, tuple):
        fill = Image.new("RGB", (S, S), fill)
    canvas.paste(fill, (0, 0), mask)


def _glow(canvas, mask, color, radius, level=1.0):
    """Add light: the shape blurred wide, tinted, added on top."""
    halo = mask.filter(ImageFilter.GaussianBlur(radius))
    if level != 1.0:
        halo = halo.point(lambda v: int(v * level))
    light = Image.new("RGB", (S, S), color)
    return ImageChops.add(canvas, ImageChops.multiply(light, Image.merge("RGB", (halo,) * 3)))


LANTERN = (190, 255, 40)
STARS = [(random.Random(100 + i).uniform(14, 306), random.Random(200 + i).uniform(10, 150),
          random.Random(300 + i).randint(1, 3), random.Random(400 + i).uniform(0, TWO_PI))
         for i in range(16)]
# swarm: home (x, y), path (a, b) whole cycles per loop, own blink time; at
# SYNC_T they all flash together, rippling left -> right
SWARM = [((30 + 37 * i, 186 + 46 * ((i * 3) % 4) / 3), (1 + i % 2, 1 + (i + 1) % 3),
          random.Random(500 + i).uniform(0, 4.0)) for i in range(8)]
SYNC_T = 2.7
GRASS = [(random.Random(600 + i).uniform(-6, S + 6), random.Random(700 + i).uniform(36, 92),
          random.Random(800 + i).uniform(5, 9)) for i in range(40)]


def _blink(t, at, loop, length=0.5):
    d = (t - at) % loop
    if d >= length:
        return 0.0
    p = d / length
    return _smooth(p / 0.2) if p < 0.2 else (1 - (p - 0.2) / 0.8) ** 2


def _draw(t):
    loop = LOOP_S
    img = _vgrad((4, 8, 40), (3, 26, 18)).copy()
    d = ImageDraw.Draw(img)
    for x, y, r, ph in STARS:
        v = 0.45 + 0.55 * max(0.0, math.sin(TWO_PI * (1 + r % 2) * t / loop + ph)) ** 3
        c = tuple(int(v * c) for c in (170, 190, 255))
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)

    # crescent moon with a cool halo
    moon = ImageChops.subtract(_mask(lambda m: m.ellipse((234, 30, 290, 86), fill=255)),
                               _mask(lambda m: m.ellipse((250, 18, 304, 72), fill=255)))
    moon = moon.filter(ImageFilter.GaussianBlur(0.8))
    img = _glow(img, moon, (110, 140, 255), 14, 0.6)
    _fill(img, moon, (226, 232, 255))

    # the swarm: soft flashes, each on its own time, and once per loop all
    # together in a ripple
    swarm = Image.new("L", (S, S))
    sd = ImageDraw.Draw(swarm)
    for (hx, hy), (a, b), own in SWARM:
        x = hx + 16 * math.sin(TWO_PI * a * t / loop + hx)
        y = hy + 10 * math.sin(TWO_PI * b * t / loop + hy)
        v = max(_blink(t, own, loop, 0.6) * 0.75, _blink(t, SYNC_T + 0.5 * hx / S, loop))
        if v > 0.01:
            sd.ellipse((x - 7, y - 7, x + 7, y + 7), fill=int(255 * v))
    img = _glow(img, swarm, LANTERN, 13, 2.2)
    img = _glow(img, swarm, (235, 255, 160), 0.01)

    # grass, swaying once per loop
    blades = []
    for x, h, w in GRASS:
        lean = 10 * math.sin(TWO_PI * t / loop + x * 0.02)
        blades.append([(x - w, S + 2), (x + w, S + 2), (x + lean * 1.4, S - h)])
    grass = _mask(lambda m: [m.polygon(p, fill=255) for p in blades], blur=0.8)
    _fill(img, grass, _vgrad((26, 104, 36), (4, 26, 10)))

    # the hero: hovering, wings beating, lantern breathing with the swarm
    bob = 7 * math.sin(TWO_PI * 2 * t / loop)
    lit = max(0.62, _blink(t, SYNC_T + 0.25, loop, 0.9), 0.85 * _blink(t, 0.6, loop, 0.9))
    cx, cy = 156, 150 + bob
    wing = 0.5 + 0.5 * math.sin(TWO_PI * 10 * t / loop)
    wings = Image.new("L", (S, S))
    wd = ImageDraw.Draw(wings)
    for side in (-1, 1):
        ang = math.radians(side * (34 + 22 * wing))
        pts = []
        for k in range(24):
            u = TWO_PI * k / 24
            ex, ey = 13 * math.cos(u), 34 * math.sin(u) - 30
            pts.append((cx + side * 10 + ex * math.cos(ang) - ey * math.sin(ang),
                        cy - 6 + ex * math.sin(ang) + ey * math.cos(ang)))
        wd.polygon(pts, fill=80)
    img = _glow(img, wings.filter(ImageFilter.GaussianBlur(1.2)), (200, 220, 255), 0.01, 0.8)

    lantern = _mask(lambda m: m.ellipse((cx - 19, cy + 18, cx + 19, cy + 66), fill=255), blur=1.0)
    img = _glow(img, lantern, LANTERN, 34, 1.5 * lit)
    img = _glow(img, lantern, LANTERN, 12, 1.1 * lit)
    _fill(img, lantern, tuple(int(40 + (c - 40) * lit) for c in (215, 255, 110)))
    # wing covers: dark, pale-edged, parted over the lantern
    for side in (-1, 1):
        cover = _mask(lambda m: m.polygon([(cx, cy - 18), (cx + side * 20, cy - 12),
                                           (cx + side * 22, cy + 30), (cx + side * 6, cy + 38)],
                                          fill=255), blur=0.8)
        _fill(img, cover, (58, 44, 30))
        edge = _mask(lambda m: m.line([(cx + side * 20, cy - 12), (cx + side * 22, cy + 30)],
                                      fill=255, width=3), blur=0.8)
        _fill(img, edge, (190, 170, 90))
    # head shield (red-orange with the dark spot), head, antennae
    shield = _mask(lambda m: m.ellipse((cx - 17, cy - 38, cx + 17, cy - 12), fill=255), blur=0.8)
    _fill(img, shield, (214, 86, 52))
    _fill(img, _mask(lambda m: m.ellipse((cx - 6, cy - 32, cx + 6, cy - 20), fill=255), blur=1.0),
          (40, 22, 18))
    _fill(img, _mask(lambda m: m.ellipse((cx - 9, cy - 46, cx + 9, cy - 32), fill=255), blur=0.8),
          (30, 26, 24))
    ant = _mask(lambda m: [m.line([(cx + s * 4, cy - 44), (cx + s * 14, cy - 62),
                                   (cx + s * 24, cy - 70)], fill=255, width=3)
                           for s in (-1, 1)], blur=0.6)
    _fill(img, ant, (60, 54, 48))
    return img


def render(t):
    """One frame at key size (RGB)."""
    return _draw(t).resize((KEY, KEY), Image.LANCZOS)

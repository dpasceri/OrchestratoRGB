"""The screen saver key's picture: the curved ultrawide monitor, playing a small
impression of the theme's screen saver. One loop per theme (each theme's
screensaver_key.py, in its folder, calls draw() with its name); the key shows the
one for the lights' theme, asleep while the screen saver is off. A theme of a
PC's own that brings no such file has the monitor in its two colours (plain()).

Drawn at three times the key's size and shrunk, because Pillow's shapes have no
soft edges of their own. Every motion runs a whole number of times per loop, so
the loop's end meets its start.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

KEY, S = 160, 3
LOOP_S = 6.0
POSTER_S = 1.5
TAU = 2 * math.pi

# the screen on the key, in key pixels: 21:9, its sides a little taller than its
# middle, the way a curved monitor looks from the chair
CX, CY, HALF_W, HALF_H, BOW = 80, 68, 73, 30, 5

EMBER = [(50, 0, 0), (170, 8, 0), (255, 45, 0), (255, 115, 4), (255, 180, 36)]
FADE = [(0.00, (30, 255, 130)), (0.10, (0, 224, 255)), (0.45, (34, 51, 230)),
        (0.75, (138, 34, 224)), (1.00, (255, 20, 147))]
FLY = (175, 255, 20)
GLOW = {'ember': (255, 90, 10), 'beads': (120, 60, 240), 'firefly': (120, 220, 40),
        'monitor': (150, 185, 255)}


def _mix(a, b, p):
    return tuple(round(x + (y - x) * p) for x, y in zip(a, b))


def _ember(heat):
    heat = max(0.0, min(1.0, heat)) * (len(EMBER) - 1)
    i = min(len(EMBER) - 2, int(heat))
    return _mix(EMBER[i], EMBER[i + 1], heat - i)


def _fade(p):
    p = max(0.0, min(1.0, p))
    for (a, ca), (b, cb) in zip(FADE, FADE[1:]):
        if p <= b:
            return _mix(ca, cb, (p - a) / (b - a))
    return FADE[-1][1]


def _rand(i, salt=0):
    """A fixed number in 0..1 for each i: the same picture every time."""
    x = math.sin(i * 127.1 + salt * 311.7) * 43758.5453
    return x - math.floor(x)


def _outline():
    """The screen's shape as a polygon, in drawing pixels."""
    points = []
    for step in range(33):                       # top edge, left to right
        u = step / 16 - 1
        points.append(((CX + u * HALF_W) * S, (CY - HALF_H - BOW * u * u + BOW * 0.5) * S))
    for step in range(32, -1, -1):               # bottom edge, right to left
        u = step / 16 - 1
        points.append(((CX + u * HALF_W) * S, (CY + HALF_H + BOW * u * u - BOW * 0.5) * S))
    return points


_OUTLINE = _outline()
_MASK = Image.new('L', (KEY * S, KEY * S), 0)
ImageDraw.Draw(_MASK).polygon(_OUTLINE, fill=255)
_LEFT, _TOP = (CX - HALF_W) * S, (CY - HALF_H - BOW) * S
_W, _H = 2 * HALF_W * S, 2 * (HALF_H + BOW) * S


def _dot(draw, x, y, r, color):
    draw.ellipse((x - r, y - r, x + r, y + r), fill=color)


def _ember_screen(draw, p):
    """A fissure running the width of a black coal bed with short branches off it,
    the glow travelling along it, and sparks rising."""
    def lit(u):
        wave = 0.5 + 0.5 * math.sin(TAU * (p - u))
        return 0.28 + 0.72 * wave * wave

    def seam(u):
        return _TOP + _H * (0.74 + 0.07 * math.sin(u * 11.0) + 0.05 * math.sin(u * 23.0 + 1.3))
    steps = 40
    for step in range(steps):
        u0, u1 = step / steps, (step + 1) / steps
        heat = lit(u0)
        draw.line((_LEFT + _W * u0, seam(u0), _LEFT + _W * u1, seam(u1)),
                  fill=_ember(heat), width=round(S * (1.2 + 1.1 * heat)))
    for branch in range(5):
        u = 0.06 + 0.88 * (branch + _rand(branch, 1)) / 5
        x, y = _LEFT + _W * u, seam(u)
        heading = (0.5 if branch % 2 else -0.5) * math.pi + (_rand(branch, 2) - 0.5) * 1.2
        heat = lit(u) * 0.8
        for piece in range(2):
            heading += (_rand(branch * 7 + piece, 3) - 0.5) * 0.9
            nx = x + math.cos(heading) * _W * 0.035
            ny = min(y + math.sin(heading) * _H * 0.085, _TOP + _H * 0.97)
            draw.line((x, y, nx, ny), fill=_ember(heat * (1 - 0.25 * piece)), width=round(S * (1.6 - 0.35 * piece)))
            x, y = nx, ny
    for spark in range(3):
        life = (p * (1 + spark % 2) + _rand(spark, 5)) % 1.0
        u = 0.1 + 0.8 * _rand(spark, 6)
        x = _LEFT + _W * u + math.sin(TAU * (life + _rand(spark, 7))) * 5 * S
        y = seam(u) - _H * 0.62 * life
        level = math.sin(math.pi * life) ** 0.6
        _dot(draw, x, y, S * (0.8 + 0.9 * level), _mix((0, 0, 0), _ember(1.0 - 0.6 * life), level))


def _beads_screen(draw, p):
    """Glossy drips of the fade hanging from the top edge; one lets a bead go."""
    for drip in range(6):
        u = (drip + 0.5) / 6 + (_rand(drip, 1) - 0.5) * 0.06
        x = _LEFT + _W * u
        color = _fade(u)
        top = _TOP + (BOW * (2 * u - 1) ** 2 * -1 + BOW * 0.5 + BOW) * S
        swell = 0.5 + 0.5 * math.sin(TAU * (p * (1 + drip % 2) + _rand(drip, 2)))
        length = _H * (0.16 + 0.30 * _rand(drip, 3) + 0.10 * swell)
        width = S * (2.4 + 1.4 * _rand(drip, 4))
        draw.rounded_rectangle((x - width, top - 2 * S, x + width, top + length), radius=width, fill=color)
        _dot(draw, x, top + length, width * (1.25 + 0.25 * swell), color)
        _dot(draw, x - width * 0.35, top + length - width * 0.3, width * 0.32, _mix(color, (255, 255, 255), 0.8))
    # the fifth drip lets a bead go once a loop
    x = _LEFT + _W * ((4 + 0.5) / 6 + (_rand(4, 1) - 0.5) * 0.06)
    fall = (p + 0.25) % 1.0
    floor = _TOP + _H * 0.93
    if fall < 0.55:
        y = _TOP + _H * 0.5 + (floor - _TOP - _H * 0.5) * (fall / 0.55) ** 2
        _dot(draw, x, y, S * 3.0, _fade(1.0))
        _dot(draw, x - S, y - S, S * 0.9, (255, 200, 235))
    else:
        ring = (fall - 0.55) / 0.45
        color = _mix(_fade(1.0), (0, 0, 0), ring)
        rx, ry = S * (3 + 22 * ring), S * (1 + 3.5 * ring)
        draw.ellipse((x - rx, floor - ry, x + rx, floor + ry), outline=color, width=round(S * 1.2))


def _firefly_screen(draw, p):
    """A night with a thin moon and a treeline; the fireflies fall into step and drift apart."""
    for row in range(int(_H)):                        # the sky, darker toward the top
        y = _TOP + row
        draw.line((_LEFT, y, _LEFT + _W, y), fill=_mix((3, 6, 34), (2, 22, 30), row / _H))
    for star in range(6):
        x, y = _LEFT + _W * _rand(star, 1), _TOP + _H * (0.08 + 0.42 * _rand(star, 2))
        twinkle = 0.55 + 0.45 * math.sin(TAU * (p * (1 + star % 3) + _rand(star, 3)))
        _dot(draw, x, y, S * 0.5, _mix((3, 8, 36), (150, 170, 255), twinkle))
    mx, my = _LEFT + _W * 0.84, _TOP + _H * 0.27
    _dot(draw, mx, my, S * 4.2, (196, 206, 240))
    _dot(draw, mx + S * 1.9, my - S * 0.9, S * 3.9, (3, 9, 38))      # the bite that makes it a crescent
    ground = _TOP + _H * 0.78
    hills = [(_LEFT, _TOP + _H)]
    for step in range(25):
        u = step / 24
        hills.append((_LEFT + _W * u, ground - _H * (0.05 + 0.07 * _rand(step, 4) + 0.05 * math.sin(u * 9))))
    hills.append((_LEFT + _W, _TOP + _H))
    draw.polygon(hills, fill=(0, 9, 8))
    together = 0.5 - 0.5 * math.cos(TAU * p)          # 0 scattered .. 1 in step
    for fly in range(11):
        x = _LEFT + _W * (0.06 + 0.88 * _rand(fly, 5)) + math.sin(TAU * (p + _rand(fly, 6))) * 3 * S
        y = _TOP + _H * (0.50 + 0.36 * _rand(fly, 7)) + math.cos(TAU * (p + _rand(fly, 8))) * 2 * S
        own = _rand(fly, 9)
        phase = (3 * p - own * (1 - together)) % 1.0
        flash = max(0.0, 1 - phase / 0.42) ** 1.6
        _dot(draw, x, y, S * (1.1 + 1.9 * flash), _mix((20, 48, 8), FLY, flash))


_SCREENS = {'ember': _ember_screen, 'beads': _beads_screen, 'firefly': _firefly_screen}
_POOLS = {}


def _glow(name):
    """The colour a screen lights what is round it in: the theme's here, or the colour handed in its name's place."""
    return GLOW[name] if name in GLOW else name


def _pool(name):
    """The screen's light pooled on the desk under it (blurred once per theme)."""
    if name not in _POOLS:
        pool = Image.new('RGB', (KEY, KEY), (0, 0, 0))
        ImageDraw.Draw(pool).ellipse((CX - 60, CY + 46, CX + 60, CY + 70),
                                     fill=tuple(round(c * 0.46) for c in _glow(name)))
        _POOLS[name] = pool.filter(ImageFilter.GaussianBlur(9)).resize((KEY * S, KEY * S), Image.BILINEAR)
    return _POOLS[name]


def draw(name, t):
    """The key's picture for theme `name` at loop time t: a 160 x 160 RGB image."""
    return compose(_SCREENS[name], name, t)


def plain(key, accent, t):
    """The key's picture at loop time t for a theme with no screen of its own here, in its
    two colours (themes/own.py, two): the key's colour deep across the glass, and a band of
    its second colour that crosses it once a loop."""
    key, accent = tuple(key), tuple(accent)
    deep = _mix((0, 0, 0), key, 0.3)

    def paint(draw, p):
        for step in range(48):
            lit = (0.5 + 0.5 * math.cos(TAU * (step / 48 - p))) ** 3
            draw.rectangle((_LEFT + _W * step / 48, _TOP, _LEFT + _W * (step + 1) / 48, _TOP + _H),
                           fill=_mix(_mix(deep, key, lit), accent, lit * lit))
    return compose(paint, key, t)


def compose(paint, name, t):
    """The monitor with paint(draw, p) on its glass, lit in GLOW[name]'s colour (or in the
    colour handed in the name's place)."""
    p = (t % LOOP_S) / LOOP_S
    big = KEY * S
    content = Image.new('RGB', (big, big), (0, 0, 0))
    paint(ImageDraw.Draw(content), p)
    screen = Image.new('RGB', (big, big), (0, 0, 0))
    screen.paste(content, (0, 0), _MASK)
    # the screen's own light round it (blurred small: it is soft anyway)
    halo = screen.resize((KEY, KEY), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4)).resize((big, big), Image.BILINEAR)
    breath = 0.82 + 0.18 * math.sin(TAU * p)
    picture = ImageChops.add(Image.new('RGB', (big, big), (2, 2, 4)), _pool(name).point(lambda v: int(v * breath)))
    canvas = ImageDraw.Draw(picture)
    # the stand: a neck and a foot, lit from above by the screen
    stand = _mix((52, 54, 66), _glow(name), 0.22)
    canvas.rounded_rectangle(((CX - 3) * S, (CY + HALF_H) * S, (CX + 3) * S, (CY + 50) * S), radius=S, fill=stand)
    canvas.rounded_rectangle(((CX - 26) * S, (CY + 48) * S, (CX + 26) * S, (CY + 53) * S), radius=2 * S, fill=stand)
    canvas.polygon(_OUTLINE, fill=(0, 0, 0))
    picture = ImageChops.add(picture, halo.point(lambda v: v * 2 // 5))
    picture.paste(screen, (0, 0), _MASK)
    # the bezel: one thin bright line round the glass
    ImageDraw.Draw(picture).line(_OUTLINE + _OUTLINE[:1], fill=_mix((112, 118, 140), _glow(name), 0.3),
                                 width=round(S * 1.3))
    return picture.resize((KEY, KEY), Image.LANCZOS)

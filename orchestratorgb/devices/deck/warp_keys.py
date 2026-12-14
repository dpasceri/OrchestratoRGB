"""The pictures on the deck's Time Warp keys (warp_menu.py says which key is which).

Ten keys show one of the case's fans, face on: its square frame, the light loop
round the bore, seven swept blades, the lit hub. Nine are lit in one colour each;
the tenth is lit in the theme's own colours (a theme of a PC's own: its two
colours) and says THEME under it, which is what it does to the real fans. A fan that is not in Time Warp is drawn the way a
running fan looks, its blades one soft disc; a fan in Time Warp has its blades
standing, crisp. So the one the fans hold now stands still inside a bright
frame. Back and Off are no fans at all, so neither can be taken for a colour: an
arrow, and a power mark over the word OFF.

Every function returns a 160x160 RGB picture at full brightness and holds no
state: the same arguments give the same picture, and each call hands out a
picture of the caller's own, so the caller may keep it or draw on it (the deck
scales a picture by the brightness dial, squeezes it under a press and sends it
only when it changed).

    door(light, frozen)  the key on the main page that opens the page
    back()               leave the page
    off(chosen)          Time Warp off
    theme(scene, chosen) Time Warp on the theme's own picture
    swatch(rgb, chosen)  Time Warp in one colour

chosen: this key is what the fans are doing now.

Shapes are drawn at S times the key's size and shrunk, because Pillow's shapes
have no soft edges of their own. The blades' blur is the real thing in small: the
standing blades turned through the arc they sweep and averaged. Those pictures
are made once (warm() makes them all; otherwise the first key that needs one
waits for it).
"""
from functools import lru_cache
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .gauges import font
from .key_icons import _screen
from ...engine.stretch import nearest
from ...themes import own

SIZE = 160
OWN = {theme.name: own.two(theme) for theme in own.live()}      # this PC's own themes: each one's two colours
S = 4                       # shapes are drawn this many times larger
FROZEN_STEPS = 8            # door() draws its blades in this many steps from blur to still

C = SIZE / 2
BLADES = 7                  # a QX fan's
PITCH = 360.0 / BLADES
FRAME_HALF, FRAME_ROUND = 73, 21        # the fan's square frame, in key pixels
BORE_R = 65
LOOP = (57.0, 63.5)         # the light loop at the bore: inner and outer radius
TIP_R, HUB_R = 54.5, 21.0
HUB_LOOP = (14.0, 17.5)
SWEEP, ROOT_W, TIP_W = 40.0, 31.0, 38.0     # degrees: a blade's lean from root to tip, and its width
SETTLE_TURN = 64.0          # degrees the blades still turn as they settle from blur to still

NIGHT = (4, 5, 8)           # the key behind the fan
FROST = (30, 34, 44)        # a blade with no light on it
UNLIT = (64, 72, 90)        # the loop of a fan that shows no colour (door() while Time Warp is off)
PLAIN = (214, 226, 255)     # Back's arrow, Off's mark, the words; and a fan with no colours of its own
MARK = (244, 247, 255)      # the frame round the chosen key
RESTING = 0.8               # a key that is not the chosen one is this bright
RUNNING_WASH = 0.34         # a running fan's disc: this much of the loop's colour over it,
RUNNING_SHEEN = 0.30        # and its two sheens this strong
ASLEEP = 0.55               # the door while Time Warp is off: as dim as the other sleeping keys


# -- small tools ---------------------------------------------------------------

def _mix(a, b, p):
    return tuple(round(x + (y - x) * p) for x, y in zip(a, b))


def _tint(mask, rgb, k=1.0):
    """An L picture as light of one colour."""
    return Image.merge('RGB', [mask.point(lambda v, c=c: min(255, int(v * c * k / 255))) for c in rgb])


def _light(mask, light, k=1.0):
    """An L picture as light: of one colour (a tuple), or coloured by a picture
    the size of the key (the theme's colours laid over the fan)."""
    if isinstance(light, tuple):
        return _tint(mask, light, k)
    if k != 1.0:
        mask = mask.point(lambda v: min(255, int(v * k)))
    return ImageChops.multiply(Image.merge('RGB', (mask, mask, mask)), light)


def _whiter(light, p):
    if isinstance(light, tuple):
        return _mix(light, (255, 255, 255), p)
    return Image.blend(light, Image.new('RGB', light.size, (255, 255, 255)), p)


def _level(img, k):
    return img if k >= 1.0 else img.point(lambda v: int(v * k))


def _disc(draw, r, fill, c=C):
    draw.ellipse(((c - r) * S, (c - r) * S, (c + r) * S, (c + r) * S), fill=fill)


def _small(img):
    return img.resize((SIZE, SIZE), Image.LANCZOS)


def _loop_mask(inner, outer):
    img = Image.new('L', (SIZE * S, SIZE * S), 0)
    draw = ImageDraw.Draw(img)
    _disc(draw, outer, 255)
    _disc(draw, inner, 0)
    return _small(img)


# -- the blades ----------------------------------------------------------------

def _blade(a0, lo, hi, n=20):
    """One blade's outline between lo and hi of its width (0 its leading edge, 1 its
    trailing one), root at angle a0. It leans forward toward the tip and closes
    there in a round end."""
    sides = []
    for part in (lo, hi):
        side = []
        for i in range(n + 1):
            u = i / n
            r = HUB_R - 2.0 + (TIP_R - HUB_R + 2.0) * u
            middle = a0 + SWEEP * u ** 1.25
            width = ROOT_W + (TIP_W - ROOT_W) * u
            if u > 0.78:
                width *= math.sqrt(max(0.0, 1.0 - ((u - 0.78) / 0.22) ** 2))
            a = math.radians(middle + width * (part - 0.5))
            side.append(((C + r * math.cos(a)) * S, (C + r * math.sin(a)) * S))
        sides.append(side)
    return sides[0] + sides[1][::-1]


@lru_cache(maxsize=1)
def _standing():
    """(cover, shade), drawn large: where the standing blades are, and how much
    light each part of a blade takes (its leading edge the most)."""
    cover = Image.new('L', (SIZE * S, SIZE * S), 0)
    shade = Image.new('L', (SIZE * S, SIZE * S), 0)
    dc, ds = ImageDraw.Draw(cover), ImageDraw.Draw(shade)
    cuts = ((0.0, 0.2, 255), (0.2, 0.45, 222), (0.45, 0.72, 188), (0.72, 1.0, 150))
    for b in range(BLADES):
        a0 = b * PITCH - 90.0
        dc.polygon(_blade(a0, 0.0, 1.0), fill=255)
        for lo, hi, light in cuts:
            ds.polygon(_blade(a0, lo, hi), fill=light)
    return cover, shade.filter(ImageFilter.GaussianBlur(1.2 * S))


def _turned(img, degrees, resample=Image.BICUBIC):
    if not degrees:
        return img
    return img.rotate(degrees, resample=resample, center=(img.width / 2, img.height / 2))


@lru_cache(maxsize=FROZEN_STEPS + 1)
def _blades(step):
    """(cover, shade, edge) at key size for one step from blur (0) to still
    (FROZEN_STEPS): the standing blades smeared over the arc they sweep, a whole
    pitch at step 0 (one even disc), nothing at the last; edge is the thin light
    along each leading edge, which only standing blades have. A smear has no
    fine detail to keep, so it is averaged on a picture half as large."""
    f = step / FROZEN_STEPS
    arc = PITCH * (1.0 - f) ** 1.4
    turn = SETTLE_TURN * (1.0 - f) ** 2
    cover, shade = _standing()
    if arc < 0.5:
        cover, shade = _turned(cover, -turn), _turned(shade, -turn)
    else:
        half = (SIZE * S // 2, SIZE * S // 2)
        n = max(2, math.ceil(arc / 2.5))
        mean = []
        for img in (cover, shade):
            img = img.resize(half, Image.BILINEAR)
            acc = None
            for j in range(n):
                one = _turned(img, -turn + arc * (j / n - 0.5), Image.BILINEAR)
                acc = one if acc is None else Image.blend(acc, one, 1.0 / (j + 1))
            mean.append(acc)
        cover, shade = mean
    edge = ImageChops.subtract(cover, _turned(cover, 2.6, Image.BILINEAR))
    return _small(cover), _small(shade), _small(edge)


# -- the fan -------------------------------------------------------------------

@lru_cache(maxsize=1)
def _frame_picture():
    """The fan with no light and no blades: the key, the frame with its four
    screw holes, the dark bore."""
    n = SIZE * S
    img = Image.new('RGB', (n, n), NIGHT)
    # the frame: graphite, a little lighter toward the top, where the room's light falls
    fade = Image.new('RGB', (1, 2))
    fade.putpixel((0, 0), (40, 44, 54))
    fade.putpixel((0, 1), (15, 17, 22))
    fade = fade.resize((n, n), Image.BILINEAR)
    shape = Image.new('L', (n, n), 0)
    box = ((C - FRAME_HALF) * S, (C - FRAME_HALF) * S, (C + FRAME_HALF) * S, (C + FRAME_HALF) * S)
    ImageDraw.Draw(shape).rounded_rectangle(box, radius=FRAME_ROUND * S, fill=255)
    img.paste(fade, (0, 0), shape)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(box, radius=FRAME_ROUND * S, outline=(62, 68, 82), width=round(1.1 * S))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = (C + sx * 60) * S, (C + sy * 60) * S
            draw.ellipse((x - 5.2 * S, y - 5.2 * S, x + 5.2 * S, y + 5.2 * S), fill=(9, 10, 13),
                         outline=(54, 60, 72), width=round(0.9 * S))
    _disc(draw, BORE_R + 1.6, (10, 11, 15))
    _disc(draw, BORE_R, (3, 4, 6))
    return _small(img)


@lru_cache(maxsize=1)
def _masks():
    """The masks that do not depend on the blades: the light loop, its glow, the
    hub's loop, its glow, how the loop's light falls off toward the hub, and the
    hub's own disc and cap."""
    loop = _loop_mask(*LOOP)
    hub_loop = _loop_mask(*HUB_LOOP)
    n = SIZE * S
    reach = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(reach)
    steps = 72
    for i in range(steps + 1):                   # from the tips inward: the light dies toward the hub
        u = 1.0 - i / steps
        _disc(draw, HUB_R + (TIP_R + 3.0 - HUB_R) * u, round(255 * (0.13 + 0.87 * u ** 1.9)))
    reach = _small(reach)
    hub = Image.new('L', (n, n), 0)
    _disc(ImageDraw.Draw(hub), HUB_R, 255)
    cap = Image.new('L', (n, n), 0)
    _disc(ImageDraw.Draw(cap), HUB_LOOP[0] - 2.5, 255)
    # a running rotor under a light: two soft sheens across its disc, opposite each other
    sheen = Image.new('L', (SIZE, SIZE), 0)
    draw = ImageDraw.Draw(sheen)
    box = (C - TIP_R, C - TIP_R, C + TIP_R, C + TIP_R)
    for at, wide, light in ((-52.0, 15.0, 255), (128.0, 12.0, 170)):
        draw.pieslice(box, at - wide, at + wide, fill=light)
    sheen = sheen.filter(ImageFilter.GaussianBlur(6.5))
    disc = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(disc)
    _disc(draw, TIP_R, 255)
    _disc(draw, HUB_R, 0)
    disc = _small(disc)
    return {'loop': loop, 'glow': loop.filter(ImageFilter.GaussianBlur(5.5)),
            'hub_loop': hub_loop, 'hub_glow': hub_loop.filter(ImageFilter.GaussianBlur(3.0)),
            'reach': reach, 'hub': _small(hub), 'cap': _small(cap),
            'sheen': ImageChops.multiply(sheen, disc), 'wash': ImageChops.multiply(reach, disc)}


def _down(stops, top, bottom):
    """Colours laid down the key: stops are (0..1 from top to bottom, colour)."""
    img = Image.new('RGB', (1, SIZE))
    for y in range(SIZE):
        u = max(0.0, min(1.0, (y - top) / (bottom - top)))
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if u <= b:
                img.putpixel((0, y), _mix(ca, cb, (u - a) / (b - a)))
                break
    return nearest(img, (SIZE, SIZE))


@lru_cache(maxsize=16)
def _theme_light(scene):
    """The theme's own colours over the fan, as the real fans wear them: ember's
    fire, gold at the bed and red above; beads' fade, teal at the top down to
    pink; firefly's night with the swarm's green in it; a theme of this PC's own
    in its two colours, its second at the top down to its key's. None for another
    scene."""
    top, bottom = C - LOOP[1], C + LOOP[1]
    if scene in OWN:
        key, accent = OWN[scene]
        return _down(((0.0, accent), (1.0, key)), top, bottom)
    if scene == 'ember':
        e = _screen.EMBER
        return _down(((0.0, e[1]), (0.34, e[2]), (0.72, e[3]), (1.0, e[4])), top, bottom)
    if scene == 'beads':
        return _down(_screen.FADE, top, bottom)
    if scene == 'firefly':
        img = Image.new('RGB', (SIZE, SIZE), (10, 44, 92))
        spots = Image.new('L', (SIZE, SIZE), 0)
        draw = ImageDraw.Draw(spots)
        for at, r, size, light in ((-118, 60, 15, 255), (-8, 60, 13, 230), (74, 60, 16, 255), (166, 60, 12, 200),
                                   (-60, 34, 11, 210), (118, 38, 12, 235), (20, 16, 8, 255)):
            a = math.radians(at)
            x, y = C + r * math.cos(a), C + r * math.sin(a)
            draw.ellipse((x - size, y - size, x + size, y + size), fill=light)
        spots = spots.filter(ImageFilter.GaussianBlur(5.0))
        img.paste(Image.new('RGB', (SIZE, SIZE), _screen.FLY), (0, 0), spots)
        return img
    return None


@lru_cache(maxsize=96)
def _fan(light, step):
    """The fan, its blades at that step from blur (0) to still, lit in one
    colour (a tuple) or in a theme's own colours (the scene's name)."""
    m = _masks()
    cover, shade, edge = _blades(step)
    rgb = light if isinstance(light, tuple) else _theme_light(light)
    hot = _whiter(rgb, 0.3)
    img = _frame_picture().copy()
    img = ImageChops.add(img, _light(m['glow'], rgb, 0.5))           # the loop's light on the frame
    # the blades: frosted, taking the loop's colour most at the tips, their leading edges catching it
    lit = ImageChops.multiply(shade, m['reach'])
    blades = ImageChops.add(_tint(shade, FROST), _light(lit, rgb, 0.92))
    img.paste(blades, (0, 0), cover)
    img = ImageChops.add(img, _light(edge, hot, 0.55))
    running = 1.0 - step / FROZEN_STEPS                             # a running rotor: one glowing disc
    if running > 0.0:
        img = ImageChops.add(img, _light(m['wash'], rgb, RUNNING_WASH * running))
        img = ImageChops.add(img, _light(m['sheen'], hot, RUNNING_SHEEN * running))
    img = ImageChops.add(img, _light(m['glow'], rgb, 0.3))           # and its glow over the blade tips
    img.paste(_light(m['loop'], hot), (0, 0), m['loop'])
    # the hub: a dark disc, its own small loop, a cap with a glint
    img.paste((11, 12, 16), (0, 0), m['hub'])
    img = ImageChops.add(img, _light(m['hub_glow'], rgb, 0.45))
    img.paste(_light(m['hub_loop'], hot, 0.9), (0, 0), m['hub_loop'])
    img.paste((22, 25, 32), (0, 0), m['cap'])
    draw = ImageDraw.Draw(img)
    draw.ellipse((C - 6.5, C - 7.5, C - 1.5, C - 3.5), fill=(70, 78, 94))
    return img


@lru_cache(maxsize=16)
def _chosen_frame(rgb):
    """The bright frame round the chosen key, as light to add: mostly white, a
    little of the key's own colour, glowing inward."""
    n = SIZE * S
    line = Image.new('L', (n, n), 0)
    ImageDraw.Draw(line).rounded_rectangle((2.5 * S, 2.5 * S, n - 2.5 * S, n - 2.5 * S),
                                           radius=25 * S, outline=255, width=round(4.2 * S))
    line = _small(line)
    colour = _mix(MARK, rgb, 0.3)
    return ImageChops.add(_tint(line, colour), _tint(line.filter(ImageFilter.GaussianBlur(5.0)), colour, 0.9))


def _chosen(img, rgb=MARK):
    return ImageChops.add(img, _chosen_frame(tuple(rgb)))


# -- the keys ------------------------------------------------------------------

def door(light=None, frozen=0.0):
    """The key on the main page. light: what the fans hold: a colour (r, g, b),
    or the scene's name while they hold the theme's picture (the fan is then lit
    in that theme's colours, as on the page's theme key; plain for a scene with
    none here), None while Time Warp is off. frozen: 0 = the blades a spinning
    blur, 1 = standing still, between the two as they settle or let go (any
    number; drawn in steps of 1/FROZEN_STEPS)."""
    step = round(max(0.0, min(1.0, frozen)) * FROZEN_STEPS)
    if light is None:
        return _level(_fan(UNLIT, step), ASLEEP)
    if isinstance(light, str):
        return _fan(light if _theme_light(light) is not None else PLAIN, step).copy()
    return _fan(tuple(light), step).copy()


def swatch(rgb, chosen):
    """Time Warp in one colour: rgb is the fans' colour (warp_menu.COLORS). A
    running fan in that colour; the chosen one stands still in the bright frame."""
    rgb = tuple(rgb)
    if chosen:
        return _chosen(_fan(rgb, FROZEN_STEPS), rgb)
    return _level(_fan(rgb, 0), RESTING)


WORD_Y = 139                # the baseline of the word under a picture
FAN_SMALL = 110             # a fan with a word under it is this large


def _word(img, letters, size=24, gap=4.0, fill=PLAIN):
    """The word under a key's picture: heavy, spaced, centred."""
    face = font(size, 100, 800)
    draw = ImageDraw.Draw(img)
    widths = [draw.textlength(ch, font=face) for ch in letters]
    x = (SIZE - sum(widths) - gap * (len(letters) - 1)) / 2
    for ch, w in zip(letters, widths):
        draw.text((x, WORD_Y), ch, font=face, fill=fill, anchor='ls')
        x += w + gap


def _stroke(lines, w=12.0, arcs=()):
    """Round-ended lines (and arcs: (centre x, y, radius, from, to in degrees))
    as an L picture: the arrow's and the power mark's one line weight."""
    n = SIZE * S
    img = Image.new('L', (n, n), 0)
    draw = ImageDraw.Draw(img)
    wide = round(w * S)

    def dot(x, y):
        draw.ellipse((x * S - wide / 2, y * S - wide / 2, x * S + wide / 2, y * S + wide / 2), fill=255)

    for (ax, ay), (bx, by) in lines:
        draw.line((ax * S, ay * S, bx * S, by * S), fill=255, width=wide)
        dot(ax, ay)
        dot(bx, by)
    for cx, cy, r, start, end in arcs:
        o = r + w / 2
        draw.arc(((cx - o) * S, (cy - o) * S, (cx + o) * S, (cy + o) * S), start, end, fill=255, width=wide)
        for at in (start, end):
            dot(cx + r * math.cos(math.radians(at)), cy + r * math.sin(math.radians(at)))
    return _small(img)


def _glyph(line):
    """A line picture as the page's plain light on the dark key, with its glow."""
    img = Image.new('RGB', (SIZE, SIZE), NIGHT)
    img = ImageChops.add(img, _tint(line.filter(ImageFilter.GaussianBlur(7.0)), (90, 120, 200), 0.5))
    img.paste(_tint(line, PLAIN), (0, 0), line)
    return img


def off(chosen):
    """Time Warp off: the fans go back to the theme. A power mark and the word,
    and no fan: beside nine fans a white-lit one read as the colour white."""
    return _off(bool(chosen)).copy()


@lru_cache(maxsize=2)
def _off(chosen):
    cx, cy, r = C, 62.0, 33.0
    img = _glyph(_stroke((((cx, cy - r - 9.0), (cx, cy - 4.0)),), 11.0, ((cx, cy, r, -52, 232),)))
    _word(img, 'OFF', 25, 5.0)
    return _chosen(img) if chosen else _level(img, RESTING)


def back():
    """Leave the page; the fans stay as they are. An arrow pointing back."""
    return _back().copy()


@lru_cache(maxsize=1)
def _back():
    return _level(_glyph(_stroke((((112, 80), (50, 80)), ((78, 51), (49, 80)), ((49, 80), (78, 109))))), 0.85)


def theme(scene, chosen):
    """Time Warp on the theme's own picture: a fan lit in the theme's colours,
    with the word under it, running while not chosen and standing while chosen
    like the nine colours. scene: the lights' scene (ember, beads, firefly, or a
    theme of this PC's own); for any other the fan is lit plain."""
    return _theme(scene if _theme_light(scene) is not None else None, bool(chosen)).copy()


@lru_cache(maxsize=32)
def _theme(scene, chosen):
    img = Image.new('RGB', (SIZE, SIZE), NIGHT)
    fan = _fan(scene or PLAIN, FROZEN_STEPS if chosen else 0)
    img.paste(fan.resize((FAN_SMALL, FAN_SMALL), Image.LANCZOS), ((SIZE - FAN_SMALL) // 2, 5))
    _word(img, 'THEME', 23, 3.5)
    return _chosen(img) if chosen else _level(img, RESTING)


def warm():
    """Make every blade picture now, off the deck's thread, so no key waits for one."""
    for step in range(FROZEN_STEPS + 1):
        _blades(step)
    _masks()
    _frame_picture()
    _back()
    for chosen in (False, True):
        _off(chosen)

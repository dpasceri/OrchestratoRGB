"""The Stream Deck LCD dashboard: brightness and fan gauges over the scene's wash.
While Time Warp is on the left one is the blades' way instead (WarpGauge).

Each gauge is a dark glass disk holding an engraved groove, and in it a glossy
candy tube that fills in the active theme's colors: lit from the top-left, a
crisp specular line and a soft sheen along it, a glass rim light, a glowing
candy bead at its head. Now and then a glint of light slides along the tube.
The number eases toward the dial, a turned dial wakes its gauge, the sun's
rays grow with brightness, the fan turns with the fan setting, and under FANS
sit the intake and exhaust air temperatures from the fans' own sensors.

The LCD refreshes at only ~18 Hz, so everything that moves moves slowly
(a few pixels per frame) and every edge is drawn supersampled — PIL's shapes
are not antialiased, and at 1x they read as jagged. Static parts (glass,
groove, ticks, the tube filled to each value) are rendered once and cached;
a frame blends one cached plate per gauge plus a few small sprites, on the
deck thread, over the already brightness-scaled wash.

While a slave's fans are on the fans' dial, the word under the fans'
number is the dial's way (PC 1, PC 2, SYNC), and for a moment after the knob
is stepped the three stand in a row with a line under the chosen one (WayRow).
"""
import math
import random
import threading
import time
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from ...themes.anims import scene_palette
from ...map.linkmap import FANS, make_palette

FONT = "/usr/share/fonts/truetype/ubuntu/UbuntuSans[wdth,wght].ttf"
FONT_FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

BOX = 340                  # each gauge's square of the 720x384 LCD
C = BOX // 2
CENTERS = (180, 196), (540, 196)
R = 134                    # tube centerline radius
W = 22                     # tube width
START, SWEEP = 135, 270    # degrees, clockwise from 3 o'clock; the gap is at the bottom
LIGHT = 225                # light comes from the top-left
SS = 2                     # supersampling for everything static
# the tube runs through its theme's palette (or a slice of it); ember's own
# palette starts in dark reds that sink into its dark screen, so its tube is
# molten instead: deep orange -> gold -> white-hot at 100 %
SLICE = {'firefly': (0.30, 1.0)}
TUBE = {'ember': make_palette([(0.00, (214, 46, 0)), (0.40, (255, 98, 0)),
                               (0.75, (255, 164, 22)), (1.00, (255, 214, 100))])}
ACCENT = {'ember': (255, 172, 40)}      # numbers' glow, % and sub-line
GLASS = {'ember': (12, 6, 4)}           # warm glass on the fire's screen
DEFAULT_GLASS = (7, 7, 16)
GLASS_ALPHA = 160          # how dark the glass is over the (blurred) screen behind it
FROST = 4                  # the glass blurs what's behind it: scaled down this much
NAMES = {'ember': 'EMBER', 'beads': 'BEADS', 'firefly': 'FIREFLY'}
WAYS = {'pc1': 'PC 1', 'pc2': 'PC 2', 'sync': 'SYNC'}       # the fans' dial's three ways, as the gauge names them
WAY_NAMES = tuple(WAYS.values())    # in the dial's order, as its row reads (WayRow)
ROW = 18                   # the dial's three names in their row: a little smaller than the word (21)
ROW_SPACING = 2            # and their letters a little closer
ROW_GAP = 14               # px from one name's ink to the next one's
ROW_DIM = 1 / 3            # the two names the knob is not on, against the one it is on
ROW_HOLD_S = 1.6           # the row stands this long after the knob was last stepped
ROW_GLIDE_S = 0.34         # the word <-> its place in the row: it shrinks or grows, the strip slides
ROW_SLIDE_S = 0.28         # the line from one name to the next while the row stands
WRAP = 1.3                 # ... and this many times that from SYNC back to PC 1, twice as far
LAG = 0.2                  # the line's back end follows its front by this much of a slide: it stretches on the way
LINE_LEN, LINE_THICK = 22, 2.6      # the line under the name the knob is on, px
LINE_TOP = 124.5           # its top edge under the gauge's middle: 3.5 px under the names' ink
LINE_PAD = 4               # room round it in its mask for its halo
RIM = 100                  # px from the middle: a name fades out on its way past here (the glass ends ~104-113 there)
SUB_S = 0.4                # the small line under the word fades over to the new way's in this long
EASE_S = 0.12              # the number glides to the dial with this time constant
WAKE_S = 1.2               # a turned dial lights its gauge up this long
FLOW_LOOP = 300            # degrees: the flow's pulses repeat along this much arc
TICKS = 11                 # the dots round the groove, every tenth
# the left gauge while Time Warp is on (WarpGauge): the left dial's place,
# warp_page.Warp.turn, -PLACES (counterclockwise fast) .. PLACES (clockwise fast)
PLACES = 3
TOP = START + SWEEP // 2   # 270: twelve o'clock, the middle of the groove: standing still
PLACE_DEG = SWEEP / 2 / PLACES      # 45: one place along the groove
WARP_TICKS = 2 * PLACES + 1         # a dot at every place
WARP_WORDS = ('STILL', 'SLOW', 'MEDIUM', 'FAST')    # by how far from standing still
WARP_SPIN = (0, 30, 70, 120)        # degrees a second the fan picture turns, at each speed
WARP_FLOW = (0, 24, 48, 80)         # and the light running in the tube
WARP_SIZE = 58                      # the word's size: MEDIUM sits inside the tube with room
WARP_WAY_WIDTH = 82                 # the way's line a little narrow: COUNTERCLOCKWISE stays on the glass
AIR = {'in': {str(ch) for ch, f in FANS.items() if 'Intake' in f[0]},
       'out': {str(ch) for ch, f in FANS.items() if 'Exhaust' in f[0]}}


@lru_cache(maxsize=16)
def font(size, width=100, weight=700):
    try:
        f = ImageFont.truetype(FONT, size)
        f.set_variation_by_axes([width, weight])
    except (OSError, ValueError, AttributeError):    # font or variation support missing
        f = ImageFont.truetype(FONT_FALLBACK, round(size * 0.85))
    return f


@lru_cache(maxsize=256)
def text_mask(text, size, width=100, weight=700, spacing=0):
    """(mask, glow mask) of a text, tightly cropped; spacing adds letter-spacing."""
    f = font(size, width, weight)
    advance = [f.getlength(ch) + spacing for ch in text]
    w = math.ceil(sum(advance) - spacing) + 24
    asc, desc = f.getmetrics()
    m = Image.new("L", (w, asc + desc + 24))
    d = ImageDraw.Draw(m)
    x = 12
    for ch, a in zip(text, advance):
        d.text((x, 12), ch, font=f, fill=255)
        x += a
    box = m.getbbox() or (0, 0, 1, 1)
    m = m.crop((box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10))
    return m, m.filter(ImageFilter.GaussianBlur(7))


def _pt(angle_deg, r, c=C):
    a = math.radians(angle_deg)
    return c + r * math.cos(a), c + r * math.sin(a)


def _circle(r, c=C * SS):
    return (c - r, c - r, c + r, c + r)


def _band(d, r, a0, a1, fill, width):
    """An arc band centered on radius r (PIL grows arc width inward from the
    box, so the box is pushed out by half the width)."""
    d.arc(_circle(r + width / 2), a0, a1, fill=fill, width=max(1, round(width)))


def _down(img):
    return img.resize((BOX, BOX), Image.LANCZOS)


def _lit(angle):
    """0..1: how much a point of the tube at this angle faces the light."""
    return 0.5 + 0.5 * math.cos(math.radians(angle - LIGHT))


def _rgb(pal, t):
    return tuple(int(c) for c in pal(t))


def _tube_pal(scene):
    """The tube's colors, u = 0 (empty end) -> 1 (full)."""
    if scene in TUBE:
        return TUBE[scene]
    pal = scene_palette(scene)
    t0, t1 = SLICE.get(scene, (0.0, 1.0))
    return lambda u: pal(t0 + (t1 - t0) * u)


# -- static layers (rendered once) ---------------------------------------------------

@lru_cache(maxsize=8)
def _base(glass_color=DEFAULT_GLASS, ticks=TICKS):
    """Drop shadow, glass disk with its rim light, the engraved groove and
    `ticks` dots along it (the ends and the middle larger): one RGBA layer."""
    S = BOX * SS
    out = Image.new("RGBA", (S, S))
    shadow = Image.new("L", (S, S))
    ImageDraw.Draw(shadow).ellipse(_circle(156 * SS, C * SS + 5 * SS), fill=110)
    out.paste((0, 0, 0, 255), (0, 0), shadow.filter(ImageFilter.GaussianBlur(9 * SS)))
    glass = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(glass)
    gd.ellipse(_circle(158 * SS), fill=glass_color + (GLASS_ALPHA,))
    # a faint reflection across the top of the glass
    sheen = Image.new("L", (S, S))
    ImageDraw.Draw(sheen).ellipse((C * SS - 120 * SS, C * SS - 150 * SS,
                                   C * SS + 120 * SS, C * SS - 20 * SS), fill=16)
    glass.alpha_composite(_tint((255, 255, 255), sheen.filter(ImageFilter.GaussianBlur(14 * SS))))
    out.alpha_composite(glass)
    d = ImageDraw.Draw(out)
    # rim light: brightest where the glass edge faces the light
    for a in range(0, 360, 2):
        _band(d, 158 * SS, a, a + 2.5, (255, 255, 255, int(16 + 58 * _lit(a) ** 3)), 1.5 * SS)
    # the groove the tube runs in: dark, shadowed on its lit side, catching light below
    groove = Image.new("L", (S, S))
    gd = ImageDraw.Draw(groove)
    _band(gd, R * SS, START, START + SWEEP, 150, W * SS)
    for a in (START, START + SWEEP):            # rounded ends
        x, y = _pt(a, R * SS, C * SS)
        gd.ellipse((x - W * SS / 2, y - W * SS / 2, x + W * SS / 2, y + W * SS / 2), fill=150)
    out.paste((0, 0, 0), (0, 0), groove)
    for a in range(START, START + SWEEP, 2):
        _band(d, (R - W / 2 + 1.5) * SS, a, a + 2.5, (0, 0, 0, int(40 + 70 * _lit(a))), 3 * SS)
        _band(d, (R + W / 2 - 0.5) * SS, a, a + 2.5, (255, 255, 255, int(10 + 30 * (1 - _lit(a)))), SS)
    for i in range(ticks):
        x, y = _pt(START + SWEEP * i / (ticks - 1), R + 21, C * SS)
        x, y = C * SS + (x - C * SS) * SS, C * SS + (y - C * SS) * SS
        big = i in (0, (ticks - 1) // 2, ticks - 1)
        r = (2.6 if big else 1.7) * SS
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 150 if big else 90))
    return _down(out)


@lru_cache(maxsize=1)
def _disk():
    """The glass disk's area, antialiased."""
    m = Image.new("L", (BOX * SS, BOX * SS))
    ImageDraw.Draw(m).ellipse(_circle(158 * SS), fill=255)
    return _down(m)


@lru_cache(maxsize=1)
def _disk_box():
    """The square the disk covers (its mask is 0 outside it) and the mask there."""
    disk = _disk()
    box = disk.getbbox()
    return box, disk.crop(box)


def _frost(region):
    """Frosted glass: what moves behind the disk shows through, softly. The
    screen shrunk FROST times and blurred, stretched back only over the disk's
    square (Image.resize's box: each pixel as stretching all of it gives it),
    since outside it the paste through the disk changes nothing."""
    box, mask = _disk_box()
    soft = region.reduce(FROST).filter(ImageFilter.GaussianBlur(2))
    region.paste(soft.resize((box[2] - box[0], box[3] - box[1]), Image.BILINEAR,
                             box=tuple(v / FROST for v in box)), box[:2], mask)


def _tint(color, mask):
    layer = Image.new("RGBA", mask.size, color + (0,))
    layer.putalpha(mask)
    return layer


@lru_cache(maxsize=1)
def _tube_shade():
    """Across the tube: lambert-ish roundness (darker edges, lit core)."""
    S = BOX * SS
    shade = Image.new("L", (S, S))
    d = ImageDraw.Draw(shade)
    half = W * SS / 2
    steps = int(half * 2)
    for k in range(steps + 1):                 # concentric fills, outside in
        r = R * SS + half - k
        u = (r - R * SS) / half
        d.ellipse(_circle(r), fill=int(255 * (0.58 + 0.42 * math.sqrt(max(0.0, 1 - u * u)))))
    d.ellipse(_circle(R * SS - half - 1), fill=0)
    return shade


CAP = 12                   # the tube runs this many degrees past both ends: room for round caps


@lru_cache(maxsize=8)
def _tube(scene, centred=False):
    """The full tube in the theme's gradient: candy color x roundness, a crisp
    specular line and a soft sheen toward the light, a rim light on the far
    edge. Runs CAP degrees past both ends so _plate can round them off.
    RGBA at BOX size, no glow (that depends on how far it is filled).
    centred: the gradient runs from the top out to both ends (WarpGauge)."""
    pal = _tube_pal(scene)
    S = BOX * SS
    color = Image.new("RGB", (S, S))
    d = ImageDraw.Draw(color)
    a = START - CAP
    while a < START + SWEEP + CAP:
        if centred:
            u = min(1.0, abs(a - TOP) / (SWEEP / 2))
        else:
            u = max(0.0, min(1.0, (a - START) / SWEEP))
        _band(d, R * SS, a, a + 1.6, _rgb(pal, u), W * SS)
        a += 1.0
    shaded = ImageChops.multiply(color, Image.merge("RGB", (_tube_shade(),) * 3))
    alpha = Image.new("L", (S, S))
    _band(ImageDraw.Draw(alpha), R * SS, START - CAP, START + SWEEP + CAP, 255, W * SS)
    tube = shaded.convert("RGBA")
    tube.putalpha(alpha)
    hi = Image.new("L", (S, S))
    hd = ImageDraw.Draw(hi)
    for a in range(START - CAP, START + SWEEP + CAP, 1):
        lit = _lit(a)
        _band(hd, (R - W * 0.22) * SS, a, a + 1.5, int(70 + 150 * lit ** 2), 2.2 * SS)
        _band(hd, (R - W * 0.05) * SS, a, a + 1.5, int(28 + 40 * lit), 5 * SS)
        _band(hd, (R + W * 0.38) * SS, a, a + 1.5, int(20 + 70 * (1 - lit) ** 2), SS)
    hi = ImageChops.multiply(hi.filter(ImageFilter.GaussianBlur(0.8 * SS)), alpha)
    tube.alpha_composite(_tint((255, 255, 255), hi))
    return _down(tube)


GLOW = 11                  # the filled tube's glow: a Gaussian blur this wide,
GLOW_REACH = 36            # which reaches 33 px (Pillow: three box passes of 11), and some room
END_BOX = 22               # _fill_mask: half the box round each end of a fill made exactly


def _fill_mask(a0, a1):
    """How much of the tube the fill from a0 to a1 degrees (round at both
    ends, drawn at SS) covers: _down of it, wherever the tube is. Elsewhere
    the tube's own alpha zeroes it, so it is not made there, and it is not
    shrunk with LANCZOS as a whole (3 ms a gauge value): away from the fill's
    two ends every pixel's LANCZOS window lies all inside the fill or all
    outside, so the pixel is 255 or 0, as the 2x2 mean (reduce) has it; round
    each end, where the tube crosses the fill's edge and its cap, the box is
    LANCZOS-shrunk exactly (Image.resize's box gives each pixel as the whole
    picture's). Every plate either gauge can show (_plate 0-100, _warp_plate
    -30..30, five scenes) came out byte for byte as with _down when this was checked."""
    S = BOX * SS
    mask = Image.new("L", (S, S))
    md = ImageDraw.Draw(mask)
    md.pieslice((0, 0, S, S), a0, a1, fill=255)
    for a in (a0, a1):                              # round caps, no balls
        x, y = _pt(a, R * SS, C * SS)
        md.ellipse((x - W * SS / 2, y - W * SS / 2, x + W * SS / 2, y + W * SS / 2), fill=255)
    out = mask.reduce(SS)
    for a in (a0, a1):
        x, y = (int(v) for v in _pt(a, R))
        box = (max(0, x - END_BOX), max(0, y - END_BOX), min(BOX, x + END_BOX + 1), min(BOX, y + END_BOX + 1))
        out.paste(mask.resize((box[2] - box[0], box[3] - box[1]), Image.LANCZOS,
                              box=tuple(v * SS for v in box)), box[:2])
    return out


@lru_cache(maxsize=8)
def _glow_rgb(*tube):
    """The glow's colour, however far the tube is filled: the whole tube's RGB
    blurred (Pillow blurs each band on its own, so only its alpha follows the
    fill). tube: _tube's arguments, as it is called (its cache keys them so)."""
    return _tube(*tube).convert("RGB").filter(ImageFilter.GaussianBlur(GLOW))


def _fill(plate, scene, a0, a1, centred=False):
    """Onto plate: the tube (_tube(scene), or _tube(scene, True) centred) from
    a0 to a1 degrees with round ends, over its glow twice. The pixels are the
    ones blurring and compositing the whole masked tube gives; made only on
    the boxes they cover, since alpha_composite leaves a pixel under a
    transparent one as it was and the glow reaches only GLOW_REACH past the tube."""
    key = (scene, True) if centred else (scene,)    # _plate's and _warp_plate's _tube calls
    tube = _tube(*key)
    alpha = ImageChops.multiply(tube.getchannel("A"), _fill_mask(a0, a1))
    box = alpha.getbbox()
    if box is None:
        return
    reach = (max(0, box[0] - GLOW_REACH), max(0, box[1] - GLOW_REACH),
             min(BOX, box[2] + GLOW_REACH), min(BOX, box[3] + GLOW_REACH))
    glow = _glow_rgb(*key).crop(reach).convert("RGBA")
    glow.putalpha(alpha.crop(reach).filter(ImageFilter.GaussianBlur(GLOW)))
    plate.alpha_composite(glow, reach[:2])
    plate.alpha_composite(glow, reach[:2])
    part = tube.crop(box)
    part.putalpha(alpha.crop(box))
    plate.alpha_composite(part, box[:2])


@lru_cache(maxsize=8)
def _plate(scene, value):
    """Glass, groove, ticks and the tube filled to value (0-100) with round
    ends and its glow, the ticks it has passed lit in its colors — merged into
    one layer so a frame blends it onto the LCD once: (rgb, alpha)."""
    plate = _base(GLASS.get(scene, DEFAULT_GLASS)).copy()
    if value > 0:
        end = START + SWEEP * value / 100
        _fill(plate, scene, START, end)
        pal = _tube_pal(scene)
        for i in range(11):                         # the ticks it has passed light up
            a = START + SWEEP * i / 10
            if a <= end + 0.5:
                x, y = _pt(a, R + 21)
                big = i % 5 == 0
                _paste_dot(plate, x, y, 4.5 if big else 3.4, _rgb(pal, i / 10) + (255,), 0.35)
                _paste_dot(plate, x, y, 2.4 if big else 1.6, _rgb(pal, i / 10) + (255,))
    return plate.convert("RGB"), plate.getchannel("A")


@lru_cache(maxsize=8)
def _warp_plate(scene, tenths):
    """WarpGauge's glass, groove and a dot at every place, and the tube from
    the top of the groove (standing still) to `tenths` tenths of a place
    (clockwise positive), round at both ends, with its glow; the dots it
    reaches lit in its colors, the top one always: (rgb, alpha)."""
    plate = _base(GLASS.get(scene, DEFAULT_GLASS), WARP_TICKS).copy()
    end = TOP + PLACE_DEG * tenths / 10
    a0, a1 = min(TOP, end), max(TOP, end)
    pal = _tube_pal(scene)
    if tenths:                                      # round caps, as _plate's
        _fill(plate, scene, a0, a1, True)
    for i in range(WARP_TICKS):
        a = START + SWEEP * i / (WARP_TICKS - 1)
        if a0 - 0.5 <= a <= a1 + 0.5:
            x, y = _pt(a, R + 21)
            big = i in (0, PLACES, WARP_TICKS - 1)
            u = abs(i - PLACES) / PLACES
            _paste_dot(plate, x, y, 4.5 if big else 3.4, _rgb(pal, u) + (255,), 0.35)
            _paste_dot(plate, x, y, 2.4 if big else 1.6, _rgb(pal, u) + (255,))
    return plate.convert("RGB"), plate.getchannel("A")


# -- small sprites (rendered at 4x, cached) ------------------------------------------

TIP = 112                  # tip glow box: wide enough that the glow fades out inside it


@lru_cache(maxsize=1)
def _tip_glow():
    """The soft light around the tube's burning tip, TIP px."""
    n, k = TIP, 4
    S = n * k
    c, r = S / 2, 18 * k
    glow = Image.new("L", (S, S))
    ImageDraw.Draw(glow).ellipse((c - r, c - r, c + r, c + r), fill=255)
    return glow.filter(ImageFilter.GaussianBlur(r * 0.62)).resize((n, n), Image.LANCZOS)


# streak shapes: (length px, width px, tail falloff) — light lying along the tube
STREAKS = {'molten': (24, 8.0, 2.2), 'gloss': (18, 3.2, 2.6), 'fly': (34, 7.0, 2.0),
           'fly_core': (14, 3.0, 2.4), 'tip': (16, 7.5, 1.6)}


@lru_cache(maxsize=1024)
def _streak(kind, step):
    """A soft streak of light pointing along the tube's direction of travel at
    angle step*3 degrees: bright head, tail fading behind it, antialiased.
    Centered on its middle. One paste per pulse instead of a row of dots."""
    length, width, falloff = STREAKS[kind]
    k = 4
    n = int(length + width * 2 + 8)
    S = n * k
    m = Image.new("L", (S, S))
    d = ImageDraw.Draw(m)
    steps = int(length * 2)
    for i in range(steps, -1, -1):                 # tail first, head last (on top)
        x = S / 2 + (length / 2 - length * i / steps) * k
        v = int(255 * math.exp(-falloff * i / steps))
        r = width / 2 * k * (1 - 0.45 * i / steps)
        d.ellipse((x - r, S / 2 - r, x + r, S / 2 + r), fill=v)
    m = m.filter(ImageFilter.GaussianBlur(width * k * 0.18)).resize((n, n), Image.LANCZOS)
    return m.rotate(-(step * 3 + 90), resample=Image.BICUBIC)


@lru_cache(maxsize=4096)
def _streak_at(kind, step, level):
    """_streak at level/16 opacity (fading a mask each frame costs more than this cache)."""
    m = _streak(kind, step)
    return m if level >= 16 else m.point(lambda v: v * level // 16)


@lru_cache(maxsize=64)
def _faded(name, level):
    """A cached mask (the tip glow) at level/32 opacity, up to 48/32."""
    m = {'tip': _tip_glow}[name]()
    return m.point(lambda v: min(255, v * level // 32))


def _paste_streak(img, kind, head_angle, radius, color, alpha=1.0, back=False):
    """A streak whose head is at head_angle on the circle of that radius,
    travelling clockwise (back: counterclockwise)."""
    level = round(max(0.0, min(1.0, alpha)) * 16)
    if not level:
        return
    length = STREAKS[kind][0]
    half = math.degrees(length / 2 / radius)
    mid = head_angle + half if back else head_angle - half
    m = _streak_at(kind, (round(mid / 3) + (60 if back else 0)) % 120, level)
    x, y = _pt(mid, radius)
    img.paste(color, (round(x - m.width / 2), round(y - m.height / 2)), m)


@lru_cache(maxsize=32)
def _star(r10):
    """A four-point glint, arms r10/10 px long: thin, bright, antialiased."""
    r = r10 / 10
    n = int(r * 2 + 6) | 1
    k = 4
    S = n * k
    c = S / 2
    m = Image.new("L", (S, S))
    d = ImageDraw.Draw(m)
    d.polygon([(c - r * k, c), (c, c - 0.9 * k), (c + r * k, c), (c, c + 0.9 * k)], fill=255)
    d.polygon([(c, c - r * k), (c - 0.9 * k, c), (c, c + r * k), (c + 0.9 * k, c)], fill=255)
    d.ellipse((c - 1.6 * k, c - 1.6 * k, c + 1.6 * k, c + 1.6 * k), fill=255)
    halo = m.filter(ImageFilter.GaussianBlur(2.5 * k)).point(lambda v: v * 0.6)
    return ImageChops.lighter(m, halo).resize((n, n), Image.LANCZOS)


@lru_cache(maxsize=32)
def _dot(r10):
    """A soft round dot, radius r10/10 px: antialiased core with a faint halo."""
    r = r10 / 10
    n = int(r * 6 + 4) | 1
    k = 4
    m = Image.new("L", (n * k, n * k))
    c = n * k / 2
    ImageDraw.Draw(m).ellipse((c - r * k, c - r * k, c + r * k, c + r * k), fill=255)
    halo = m.filter(ImageFilter.GaussianBlur(r * k * 1.1)).point(lambda v: v * 0.55)
    return ImageChops.lighter(m, halo).resize((n, n), Image.LANCZOS)


@lru_cache(maxsize=128)
def _number_glow(text, size, level):
    """The big number's glow mask at level/16 opacity (WarpGauge's word too)."""
    mask = text_mask(text, size, 82, 800)[1]
    return mask if level >= 16 else mask.point(lambda v: v * level // 16)


@lru_cache(maxsize=16)
def _status_halo(text):
    """The status line's dark halo: its glow mask three times as strong."""
    return text_mask(text, 18, 100, 600)[1].point(lambda v: min(255, v * 3))


@lru_cache(maxsize=1024)
def _dot_at(r10, level):
    """_dot at level/32 opacity."""
    m = _dot(r10)
    return m if level >= 32 else m.point(lambda v: v * level // 32)


def _paste_dot(img, x, y, r, color, alpha=1.0):
    level = round(max(0.0, min(1.0, alpha)) * 32)
    if level:
        m = _dot_at(max(5, round(r * 10)), level)
        img.paste(color, (round(x - m.width / 2), round(y - m.height / 2)), m)


@lru_cache(maxsize=80)
def _fan_icon(step):
    """Five swept blades and a hub, turned step degrees (0-71: the blades
    repeat every 72), with a faint trail behind each blade: 64 px mask."""
    n, k = 64, 4
    S = n * k
    c = S / 2
    out = Image.new("L", (S, S))
    for ghost, level in ((-5, 70), (-2.5, 130), (0, 255)):
        layer = Image.new("L", (S, S))
        d = ImageDraw.Draw(layer)
        for b in range(5):
            base = math.radians(step + ghost + b * 72)
            pts_a, pts_b = [], []
            for j in range(9):
                s = j / 8
                rr = (8 + 19 * s) * k
                sweep = base + math.radians(38 * s)
                half = math.radians(10 + 14 * s * (1 - 0.35 * s))
                pts_a.append((c + rr * math.cos(sweep + half), c + rr * math.sin(sweep + half)))
                pts_b.append((c + rr * math.cos(sweep - half * 0.55), c + rr * math.sin(sweep - half * 0.55)))
            d.polygon(pts_a + pts_b[::-1], fill=level)
        out = ImageChops.lighter(out, layer)
    d = ImageDraw.Draw(out)
    d.ellipse((c - 30 * k, c - 30 * k, c + 30 * k, c + 30 * k), outline=150, width=int(2.2 * k))
    d.ellipse((c - 8 * k, c - 8 * k, c + 8 * k, c + 8 * k), fill=0)
    d.ellipse((c - 5 * k, c - 5 * k, c + 5 * k, c + 5 * k), fill=255)
    return out.resize((n, n), Image.LANCZOS)


@lru_cache(maxsize=128)
def _sun_icon(step, reach):
    """Disk and eight round-capped rays, turned step degrees (0-44), rays
    reach px long: 64 px mask."""
    n, k = 64, 4
    S = n * k
    c = S / 2
    m = Image.new("L", (S, S))
    d = ImageDraw.Draw(m)
    d.ellipse((c - 11 * k, c - 11 * k, c + 11 * k, c + 11 * k), fill=255)
    w = 3.6 * k
    for b in range(8):
        a = math.radians(step + b * 45)
        p0 = (c + 17 * k * math.cos(a), c + 17 * k * math.sin(a))
        p1 = (c + (17 + reach) * k * math.cos(a), c + (17 + reach) * k * math.sin(a))
        d.line((p0, p1), fill=255, width=int(w))
        for x, y in (p0, p1):
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=255)
    return m.resize((n, n), Image.LANCZOS)


# -- the fans' dial's ways (WayRow) ---------------------------------------------------

def _ease(u):
    """0..1 -> 0..1, slow at both ends."""
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


@lru_cache(maxsize=256)
def _level_table(level):
    return [v * level // 255 for v in range(256)]


def _dimmed(mask, level):
    """The mask at level/255 of itself. ImageDraw.bitmap on an RGB picture takes the
    colour of its fill and not its alpha (the mask is the only alpha there is), so a
    word shows dimmer only through its mask."""
    return mask if level >= 255 else mask.point(_level_table(max(0, level)))


def _word_at(text):
    """The word under the number, as Gauge.draw places FANS: its mask and
    top-left in the gauge's square."""
    mask, _ = text_mask(text, 21, 100, 700, spacing=3)
    return mask, (C - mask.width // 2, C + 98)


@lru_cache(maxsize=1)
def _row_layout():
    """The dial's three names in their row, centred under the number, each one's ink
    ROW_GAP from the next and its top on the word's: name -> (mask, top-left in
    whole pixels, the middle of its ink across)."""
    masks = [text_mask(name, ROW, 100, 700, spacing=ROW_SPACING)[0] for name in WAY_NAMES]
    inks = [m.width - 20 for m in masks]               # text_mask pads the ink by 10 px a side
    x = round(C - (sum(inks) + ROW_GAP * (len(inks) - 1)) / 2)
    out = {}
    for name, mask, ink in zip(WAY_NAMES, masks, inks):
        out[name] = (mask, (x - 10, C + 98), x + ink / 2)
        x += ink + ROW_GAP
    return out


def _placed(mask, ox, oy, kx=1.0, ky=1.0):
    """The mask scaled kx by ky with its top-left corner at (ox, oy), both in
    fractions of a pixel: (x, y, mask) to draw at whole pixels. PIL places text and
    shapes at whole pixels only, so a word that glides would hop; this resamples it
    instead (exactly the mask again at whole pixels and scale 1). Its first row and
    column are left out (text_mask's are empty), so the box stays inside the mask."""
    ix, iy = math.floor(ox) + 1, math.floor(oy) + 1
    bx, by = (ix - ox) / kx, (iy - oy) / ky
    w, h = int((mask.width - bx) * kx), int((mask.height - by) * ky)
    return ix, iy, mask.resize((w, h), Image.LANCZOS, box=(bx, by, bx + w / kx, by + h / ky))


def _glider(rest, row, ink, e):
    """The word part of the way between its two sizes (e: 0 the word at rest, 1 its
    place in the row), its ink fitted to the box `ink` (x0, y0, x1, y1, fractions of a
    pixel): (x, y, mask). Drawn from the word at rest's mask, from the row's across the
    middle of the glide, both at once in between, so nothing changes all of a sudden;
    at either end the mask is exactly that size's."""
    take = _ease((e - 0.35) / 0.3)                  # how much of the row's mask
    parts = []
    for src, weight in ((rest, 1 - take), (row, take)):
        if weight > 0:
            kx, ky = (ink[2] - ink[0]) / (src.width - 20), (ink[3] - ink[1]) / (src.height - 20)
            parts.append(_placed(src, ink[0] - 10 * kx, ink[1] - 10 * ky, kx, ky))
    if len(parts) == 1:
        return parts[0]
    (ax, ay, a), (bx, by, b) = parts
    x0, y0 = min(ax, bx), min(ay, by)
    size = (max(ax + a.width, bx + b.width) - x0, max(ay + a.height, by + b.height) - y0)
    both = []
    for x, y, m in parts:
        canvas = Image.new("L", size)
        canvas.paste(m, (x - x0, y - y0))
        both.append(canvas)
    return x0, y0, ImageChops.blend(both[0], both[1], take)


@lru_cache(maxsize=96)
def _line(length4, phase8):
    """The line under the name the knob is on, length4/4 px long and LINE_THICK thick,
    round-ended, its left end phase8/8 px into the pixel after LINE_PAD: drawn 8x and
    shrunk, with a faint halo: a mask."""
    length, fx, fy = length4 / 4, phase8 / 8, LINE_TOP % 1
    k = 8
    w, h = math.ceil(length + fx) + 2 * LINE_PAD, math.ceil(LINE_THICK + fy) + 2 * LINE_PAD
    m = Image.new("L", (w * k, h * k))
    x0, y0 = (LINE_PAD + fx) * k, (LINE_PAD + fy) * k
    ImageDraw.Draw(m).rounded_rectangle((x0, y0, x0 + length * k, y0 + LINE_THICK * k),
                                        radius=LINE_THICK * k / 2, fill=255)
    core = m.reduce(k)
    return ImageChops.lighter(core, core.filter(ImageFilter.GaussianBlur(1.5)).point(lambda v: v // 2))


def _line_at(d, left, length, color, level):
    """Draw _line with its left end at x = left (gauge square, fractions of a pixel),
    at level/255."""
    ix = math.floor(left)
    phase = round((left - ix) * 8)
    if phase == 8:
        ix, phase = ix + 1, 0
    d.bitmap((ix - LINE_PAD, math.floor(C + LINE_TOP) - LINE_PAD),
             _dimmed(_line(round(length * 4), phase), level), fill=color)


# -- the gauges ---------------------------------------------------------------------

class Gauge:
    def __init__(self, kind):
        self.kind = kind          # 'bright' or 'fan'
        self.shown = None
        self.target = None
        self.woke = -10.0
        self.particles = []
        self.spin = 0.0
        self.row = WayRow()       # the fans' dial's ways, when it is handed one as its label

    def update(self, value, now, dt):
        if value != self.target:
            if self.target is not None:
                self.woke = now
            self.target = value
        if self.shown is None:
            self.shown = float(value)
        self.shown += (value - self.shown) * (1 - math.exp(-dt / EASE_S))
        if abs(self.shown - value) < 0.05:
            self.shown = float(value)

    def draw(self, img, center, scene, now, dt, sub, label=None, stepped=None):
        """label: the word under the number when it is not the gauge's own: one of
        WAY_NAMES, the fans' dial's way (WayRow draws it). stepped: seconds since the
        knob was last stepped to another way, None when it never was."""
        pal = _tube_pal(scene)
        accent = ACCENT.get(scene) or _rgb(pal, 1.0)
        wake = max(0.0, 1 - (now - self.woke) / WAKE_S)
        x0, y0 = center[0] - C, center[1] - C
        region = img.crop((x0, y0, x0 + BOX, y0 + BOX))
        value = round(self.shown)
        frac = value / 100
        _frost(region)          # frosted glass: what moves behind the disk shows through, softly
        plate, alpha = _plate(scene, value)
        region.paste(plate, (0, 0), alpha)

        end = START + SWEEP * frac
        head = _pt(end, R)
        head_col = _rgb(pal, frac)
        if value > 0:
            self._flow(region, scene, end, frac, now)
            self._tip(region, end, head, head_col, now, wake)
        self._particles(region, scene, head, head_col, value, now, dt)

        icon = (self._sun(frac, now) if self.kind == 'bright' else self._fan(frac, dt))
        region.paste((255, 255, 255), (C - 32, C - 106), icon)

        size = 104 + 2 * round(4 * wake)        # the number swells while the dial turns
        num, _ = text_mask(str(value), size, 82, 800)
        pct, _ = text_mask("%", 38, 90, 700)
        total = num.width + pct.width - 18
        nx = C - total // 2
        ny = C - num.height // 2 + 12
        region.paste(accent, (nx, ny), _number_glow(str(value), size, 8 + round(8 * wake)))
        d = ImageDraw.Draw(region, "RGBA")
        d.bitmap((nx, ny), num, fill=(255, 255, 255, 255))
        d.bitmap((nx + num.width - 18, ny + 4), pct, fill=accent + (255,))

        if label in WAY_NAMES:
            self.row.draw(d, label, stepped, now, sub, accent)
        else:
            self.row.reset()
            lab, xy = _word_at(label or ("BRIGHTNESS" if self.kind == 'bright' else "FANS"))
            d.bitmap(xy, lab, fill=(255, 255, 255, 215))
            self._sub(d, sub, accent)
        img.paste(region, (x0, y0))

    @staticmethod
    def _sub(d, parts, accent, level=255):
        """The small line under the label: [(text, accent?, gap after)] pieces,
        centered (text masks carry 10 px of padding on each side). level: how much
        of it shows, of 255 (WayRow fades it over to a new way's). The alphas in the
        fills do nothing (_dimmed): the line is drawn at full."""
        if not parts or level <= 0:
            return
        masks = [(text_mask(text, 19, 100, 700 if hot else 600, spacing=1)[0], hot, gap)
                 for text, hot, gap in parts]
        width = sum(m.width - 20 + gap for m, _, gap in masks) - masks[-1][2]
        x = C - width // 2 - 10
        for m, hot, gap in masks:
            d.bitmap((x, C + 124), _dimmed(m, level), fill=accent + (240,) if hot else (255, 255, 255, 150))
            x += m.width - 20 + gap

    # -- the moving bits: slow, so they stay smooth at the LCD's ~18 Hz -------------
    def _tip(self, region, end, head, col, now, wake, way=1):
        """The tube's end burns: a breathing glow, and the last few degrees of
        the tube brighten into a white-hot point — light, not a ball. way: the
        tube runs clockwise to it (1), counterclockwise (-1), or is not there (0)."""
        pulse = 0.5 + 0.18 * math.sin(now * 2.6) + 0.4 * wake
        region.paste(col, (round(head[0]) - TIP // 2, round(head[1]) - TIP // 2),
                     _faded('tip', min(48, round(pulse * 32))))
        if way:
            hot = tuple(c + (255 - c) * 6 // 10 for c in col)
            _paste_streak(region, 'tip', end + 2 * way, R, hot, 0.85, back=way < 0)
        _paste_dot(region, head[0], head[1], 2.4, (255, 255, 255), 0.85)

    def _flow(self, region, scene, end, frac, now):
        """Energy moving along the filled tube toward the tip, faster the
        higher the gauge stands; each theme its own kind."""
        if scene == 'firefly':
            self._flow_firefly(region, end, frac, now)
            return
        ember = scene == 'ember'
        speed = (18 + 32 * frac) if ember else (14 + 26 * frac)        # degrees/s
        count = 5 if ember else 4
        for k in range(count):
            a = START + (now * speed + k * FLOW_LOOP / count) % FLOW_LOOP
            if a > end - 4:
                continue
            fade = min(1.0, (a - START) / 25, (end - a) / 18)
            if ember:      # molten hot spots, flickering, trailing heat
                flick = 0.7 + 0.3 * math.sin(now * 11 + k * 2.3)
                _paste_streak(region, 'molten', a, R, (255, 236, 175), 0.9 * fade * flick)
            else:          # candy: glossy highlights sliding along the glass tube
                _paste_streak(region, 'gloss', a, R - W * 0.22, (255, 255, 255), 0.95 * fade)

    def _flow_firefly(self, region, end, frac, now):
        """Pulses of firefly light racing along the tube; every 7 s the whole
        tube flashes at once, the way the fireflies fall into step."""
        fly, core = (175, 255, 20), (235, 255, 170)
        speed = 32 + 34 * frac
        for k in range(3):
            a = START + (now * speed + k * FLOW_LOOP / 3) % FLOW_LOOP
            if a > end - 4:
                continue
            fade = min(1.0, (a - START) / 25, (end - a) / 18)
            _paste_streak(region, 'fly', a, R, fly, 0.75 * fade)
            _paste_streak(region, 'fly_core', a, R, core, 0.95 * fade)
        p = (now % 7.0) / 0.9
        if p < 1.0:                                  # the sync flash
            env = math.sin(math.pi * p) ** 2
            a = START + 30
            while a <= end + 1:
                _paste_streak(region, 'fly', a, R, fly, 0.45 * env)
                a += 28

    def _particles(self, region, scene, head, col, value, now, dt):
        ps = self.particles
        style = scene if scene in ('ember', 'firefly') else 'beads'
        if style == 'firefly':
            for k in range(3):     # fireflies circling, each on its own blink
                a = now * (0.16 + 0.04 * k) * (-1 if self.kind == 'fan' else 1) + k * 2.1
                rr = R + 34 + 5 * math.sin(now * 0.7 + k)
                x, y = C + rr * math.cos(a), C + rr * math.sin(a)
                ph = (now / 2.8 + k * 0.37) % 1.0
                v = 0.22 + 0.78 * (math.sin(math.pi * ph / 0.3) ** 2 if ph < 0.3 else 0.0)
                _paste_dot(region, x, y, 6.5, (170, 255, 40), 0.35 * v)
                _paste_dot(region, x, y, 2.4, (235, 255, 160), v)
            return
        if value > 0:
            rate = 3.0 if style == 'ember' else 2.2
            if random.random() < rate * dt and len(ps) < 12:
                if style == 'ember':
                    ps.append([head[0] + random.uniform(-4, 4), head[1] - 4,
                               random.uniform(-8, 8), random.uniform(-42, -24), 0.0,
                               random.uniform(1.2, 1.9), random.uniform(0, 6.3)])
                else:
                    ps.append([head[0] + random.uniform(-16, 16), head[1] + random.uniform(-16, 16),
                               0.0, 0.0, 0.0, random.uniform(0.5, 0.8), random.uniform(3.5, 6.0)])
        keep = []
        for p in ps:
            p[4] += dt
            if p[4] >= p[5]:
                continue
            keep.append(p)
            age = p[4] / p[5]
            if style == 'ember':          # sparks drift up, sway, cool and fade
                p[0] += (p[2] + 10 * math.sin(now * 2.2 + p[6])) * dt
                p[1] += p[3] * dt
                heat = 1 - age
                c = (255, int(110 + 120 * heat), int(70 * heat))
                _paste_dot(region, p[0], p[1], 1.3 + 1.6 * heat, c, min(1.0, 2.5 * heat))
            else:                         # candy sparkle: a glint that twinkles and goes
                tw = math.sin(math.pi * age)
                m = _star(5 * round(p[6] * (0.5 + 0.5 * tw) * 2))    # cached in 0.5 px steps
                if tw > 0.05:
                    m = m.point(lambda v: int(v * tw))
                    region.paste((255, 255, 255), (round(p[0] - m.width / 2), round(p[1] - m.height / 2)), m)
        self.particles = keep

    @staticmethod
    def _sun(frac, now):
        return _sun_icon(int(now * 6) % 45, round(5 + 9 * frac))

    def _fan(self, frac, dt):
        self.spin = (self.spin + (25 + 95 * frac) * dt) % 72      # 25-120 deg/s
        return _fan_icon(int(self.spin))


class WayRow:
    """The fans' dial's way in FANS's place. At rest one word, the way the knob is on,
    in FANS's own type and
    place: drawn exactly as FANS is. For ROW_HOLD_S after a step of the knob the three
    ways stand in a row, a little smaller, the one it is on bright with a short line
    in the theme's accent under it, the other two dim.

    Everything is placed from how long ago the way changed and what showed then, so a
    step at any moment carries on from where things stand, and moves in fractions of
    a pixel (_placed), eased at both ends:
    - The row opens: the word shrinks into its place in the row while the row slides
      under it as one strip, so no name ever crosses another; the other two fade in,
      coming in from the glass's rim where they start past it; the line grows in
      under the new way as it arrives, and the brightness passes from the old name
      to the new. All in ROW_GLIDE_S.
    - A step while the row stands: the line slides to the next name in ROW_SLIDE_S,
      its back end a little behind its front (LAG), so that at the LCD's 18 frames
      a second it reads as one movement, not as hops; the brightness passes over.
    - The row closes, ROW_HOLD_S after the last step: the strip slides the chosen
      name to the middle and it grows back into the word; the other two and the line
      fade. ROW_GLIDE_S again.
    - The small line under the word fades over to the new way's in SUB_S."""

    def __init__(self):
        self.reset()

    def reset(self):
        """Forget it all: the next frame starts at rest on the way it is handed
        (Gauge.draw, while the gauge shows FANS)."""
        self.on = None            # the name the knob is on, as last drawn
        self.mover = None         # the name that is the word in the middle when the row is shut
        self.stepped = None       # `stepped` last frame
        self.at = 0.0             # when the way last changed (monotonic seconds)
        self.o = self.o0 = 0.0    # how far the row was open last frame, and when the way changed: 0 shut .. 1 open
        self.line = self.line0 = None   # the line's middle last frame and when the way changed (x in the gauge's square)
        self.slide = 0.0          # how long the line takes to its new name this time (0: it comes in under it)
        self.passing = 0.0        # and the brightness from the old name to the new
        self.lit, self.lit0 = {}, {}    # each name's brightness, 0 dim .. 1 bright
        self.sub = None           # the small line's pieces last frame
        self.old = None           # the old way's pieces, fading out, and how much of them showed then
        self.old_level = 0.0
        self.level = 1.0          # how much of the current pieces shows

    def draw(self, d, label, stepped, now, sub, accent):
        layout = _row_layout()
        step = stepped is not None and (self.stepped is None or stepped < self.stepped)
        opening = stepped is not None and stepped < ROW_HOLD_S     # the row shows, or is on its way
        if self.on is None:                         # the first frame: the knob stepped here `stepped` ago
            self.on = self.mover = label
            self.lit = self.lit0 = {name: float(name == label) for name in WAY_NAMES}
            self.at = now - (stepped or 0.0)
            self.slide = self.passing = 0.0
        elif step or label != self.on:              # a step (or the way changed by itself)
            self.o0, self.line0, self.lit0 = self.o, self.line, dict(self.lit)
            if label != self.on:
                self.old, self.old_level, self.level = self.sub, self.level, 0.0
            if self.o > 0:                          # the row shows: the line slides over to the new name
                near = abs(WAY_NAMES.index(label) - WAY_NAMES.index(self.on)) <= 1
                self.slide = self.passing = max(ROW_SLIDE_S * (1 if near else WRAP), (1 - self.o) * ROW_GLIDE_S)
            elif opening:                           # it opens: the line comes in under the new name, with the row
                self.slide, self.passing = 0.0, ROW_GLIDE_S
            else:                                   # no step, nothing shows: the new word at once
                self.slide = self.passing = 0.0
            self.at = now - stepped if step else now
            self.on = label
        self.stepped, self.sub = stepped, sub
        since = now - self.at

        if opening:
            o = min(1.0, self.o0 + since / ROW_GLIDE_S)
        elif stepped is not None:
            o = max(0.0, 1 - (stepped - ROW_HOLD_S) / ROW_GLIDE_S)
        else:
            o = 0.0
        if o >= 1 or (o <= 0 and not opening):
            self.mover = self.on                    # the strip stands still here: the chosen name is the one to glide
        self.o = o
        rest, (rx, ry) = _word_at(self.mover)
        _, (sx, sy), smid = layout[self.mover]
        e = _ease(o)
        shift = (1 - e) * (rx + rest.width / 2 - smid)    # the strip slides the mover's place under the middle

        # the brightness goes to the name the knob is on, and the line: from where it
        # stood to where that name stands in the open row, its front end leading
        p = _ease(since / self.passing) if self.passing else 1.0
        self.lit = {name: self.lit0[name] + (float(name == self.on) - self.lit0[name]) * p for name in WAY_NAMES}
        u = since / self.slide if self.slide else 1.0
        if u < 1:
            start, end = self.line0, layout[self.on][2]
            front = start + (end - start) * _ease(u / (1 - LAG))
            back = start + (end - start) * _ease((u - LAG) / (1 - LAG))
            self.line = start + (end - start) * _ease(u)
        else:                                       # it rides under its name, as the strip slides
            front = back = self.line = layout[self.on][2] + shift

        if self.old is not None:                    # the small line: the old way's out, then the new way's in
            q = since / SUB_S
            old_level = self.old_level * (1 - _ease(q / 0.35))
            self.level = _ease((q - 0.35) / 0.65)
            if q >= 1:
                self.old, self.level = None, 1.0
        if o <= 0 and self.mover == self.on and self.old is None:
            mask, xy = _word_at(label)              # at rest: the word as FANS, and its line
            d.bitmap(xy, mask, fill=(255, 255, 255, 215))
            Gauge._sub(d, sub, accent)
            return

        white = (255, 255, 255)
        shown = _ease((o - 0.15) / 0.7)             # how much of the row beside the word shows
        rim = {}                                    # each name's way in from the rim, 0 .. 1
        for name in WAY_NAMES:
            mask, (x, y), _ = layout[name]
            level = 255 * (ROW_DIM + (1 - ROW_DIM) * self.lit[name])     # full white, as the word always is
            if name == self.mover and o < 1:        # the word, shrinking into its place or growing out of it
                ink = [a + (b - a) * e for a, b in zip((rx + 10, ry + 10, rx + rest.width - 10, ry + rest.height - 10),
                                                       (sx + 10, sy + 10, sx + mask.width - 10, sy + mask.height - 10))]
                ix, iy, m = _glider(rest, mask, ink, e)
                d.bitmap((ix, iy), _dimmed(m, round(level)), fill=white)
                continue
            if name != self.mover:                  # the other two: in as the row opens, out at the rim
                rim[name] = _ease((RIM - max(C - (x + shift + 10), x + shift + mask.width - 10 - C)) / 14)
                level *= shown * rim[name]
            if level >= 1:
                if shift:
                    x, y, mask = _placed(mask, x + shift, y)
                d.bitmap((x, y), _dimmed(mask, round(level)), fill=white)

        if shown:                                   # the line grows in from its middle and shrinks away
            length = LINE_LEN * (0.5 + 0.5 * shown)
            left, right = min(front, back) - length / 2, max(front, back) + length / 2
            if u < 1:                               # sliding: out past the rim like a name
                shown *= _ease((RIM - max(C - left, right - C)) / 14)
            else:                                   # under its name: in and out with it
                shown *= rim.get(self.on, 1.0)
            if round(255 * shown):
                _line_at(d, left, right - left, accent, round(255 * shown))
        if self.old is not None:
            Gauge._sub(d, self.old, accent, round(255 * old_level))
        Gauge._sub(d, sub, accent, round(255 * self.level))


class WarpGauge(Gauge):
    """The left gauge while Time Warp is on, when the left dial sets which way
    the held fans' blades seem to turn (warp_page.Warp.turn): read from the top
    of the groove, which is standing still. Clockwise fills the tube from there
    to the right, counterclockwise to the left, a place each eighth of the
    groove, and it glides there as the brightness number does. The theme's
    light runs along it that way, faster the faster the blades; the fan above
    turns the same way at their speed, or stands; the word is their speed, or
    STILL, the line under TIME WARP their way. It is drawn in the gauges' own
    look."""

    def __init__(self):
        super().__init__('warp')

    def reset(self):
        """Time Warp went on: standing still, without a glide from last time."""
        self.shown = self.target = None

    def draw(self, img, center, scene, now, dt):
        pal = _tube_pal(scene)
        accent = ACCENT.get(scene) or _rgb(pal, 1.0)
        wake = max(0.0, 1 - (now - self.woke) / WAKE_S)
        x0, y0 = center[0] - C, center[1] - C
        region = img.crop((x0, y0, x0 + BOX, y0 + BOX))
        _frost(region)
        tenths = round(self.shown * 10)
        plate, alpha = _warp_plate(scene, tenths)
        region.paste(plate, (0, 0), alpha)

        turn = self.target
        way = (turn > 0) - (turn < 0)
        end = TOP + PLACE_DEG * tenths / 10
        head = _pt(end, R)
        head_col = _rgb(pal, abs(tenths) / (10 * PLACES))
        side = (tenths > 0) - (tenths < 0)      # where the tube is (gliding across the top it lags the way)
        if side and side == way:
            self._run(region, scene, end, way, WARP_FLOW[abs(turn)], now)
        self._tip(region, end, head, head_col, now, wake, side)
        self._particles(region, scene, head, head_col, abs(tenths), now, dt)

        self.spin = (self.spin + way * WARP_SPIN[abs(turn)] * dt) % 72
        region.paste((255, 255, 255), (C - 32, C - 106), _fan_icon(int(self.spin)))

        word = WARP_WORDS[abs(turn)]
        size = WARP_SIZE + 2 * round(2 * wake)  # the word swells while the dial turns, as the number
        mask, _ = text_mask(word, size, 82, 800)
        wx, wy = C - mask.width // 2, C - mask.height // 2 + 12
        region.paste(accent, (wx, wy), _number_glow(word, size, 8 + round(8 * wake)))
        d = ImageDraw.Draw(region, "RGBA")
        d.bitmap((wx, wy), mask, fill=(255, 255, 255, 255))

        lab, _ = text_mask("TIME WARP", 21, 100, 700, spacing=3)
        d.bitmap((C - lab.width // 2, C + 98), lab, fill=(255, 255, 255, 215))
        if way:                                 # as _sub draws its line, a little narrower
            line, _ = text_mask("CLOCKWISE" if way > 0 else "COUNTERCLOCKWISE", 19, WARP_WAY_WIDTH, 700, spacing=1)
            d.bitmap((C - line.width // 2, C + 124), line, fill=accent + (240,))
        img.paste(region, (x0, y0))

    @staticmethod
    def _run(region, scene, end, way, speed, now):
        """The theme's light running along the tube from the top toward its end,
        the way the blades turn and faster the faster they do (as _flow's kinds)."""
        reach = abs(end - TOP)
        count = 5 if scene == 'ember' else 3 if scene == 'firefly' else 4
        back = way < 0
        for k in range(count):
            gone = (now * speed + k * FLOW_LOOP / count) % FLOW_LOOP     # degrees from the top
            if gone > reach - 4:
                continue
            fade = min(1.0, gone / 12, (reach - gone) / 12)
            a = TOP + way * gone
            if scene == 'ember':
                flick = 0.7 + 0.3 * math.sin(now * 11 + k * 2.3)
                _paste_streak(region, 'molten', a, R, (255, 236, 175), 0.9 * fade * flick, back)
            elif scene == 'firefly':
                _paste_streak(region, 'fly', a, R, (175, 255, 20), 0.75 * fade, back)
                _paste_streak(region, 'fly_core', a, R, (235, 255, 170), 0.95 * fade, back)
            else:
                _paste_streak(region, 'gloss', a, R - W * 0.22, (255, 255, 255), 0.95 * fade, back)


_warming, _warming_lock = [], threading.Lock()     # the one warm-up of this process (Dashboard)


class Dashboard:
    """Both gauges plus the status line; owns the per-frame clock."""

    def __init__(self, telemetry, warm=True):
        self.telemetry = telemetry
        self.bright, self.fan, self.warp = Gauge('bright'), Gauge('fan'), WarpGauge()
        self.warping = False      # the left gauge showed the blades' way last frame
        self.last = None
        # the static layers take ~0.6 s (half of it Time Warp's): not on a theme switch. They
        # fill caches of the whole process, so one warm-up serves every Dashboard made in it
        # (a test makes dozens: a warm-up for each would leave dozens of threads drawing at
        # once, loading the cores under the tests' clocks)
        if warm:
            with _warming_lock:
                if not _warming:
                    _warming.append(threading.Thread(target=self.warm, name="gauges-warm", daemon=True))
                    _warming[0].start()

    @staticmethod
    def warm():
        _tip_glow()
        for kind in STREAKS:
            for step in range(120):
                _streak(kind, step)
        _disk()
        for scene in NAMES:
            glass = GLASS.get(scene, DEFAULT_GLASS)
            _base(glass)
            _tube(scene)
            # and the left gauge's while Time Warp is on (WarpGauge): made on
            # its first pictures they held up the deck's screen thread for
            # 0.1-0.2 s the first time Time Warp went on with a theme. Asked
            # for exactly as the draws ask (lru_cache keys _tube(scene) and
            # _tube(scene, False) apart).
            _base(glass, WARP_TICKS)
            _tube(scene, True)
        # the fans' dial's ways (WayRow): the three words, their row, the line under
        # each name and the small line's words, so the first double tap does not wait
        for name, (_, _, mid) in _row_layout().items():
            _word_at(name)
            left = mid - LINE_LEN / 2
            _line(LINE_LEN * 4, round((left - math.floor(left)) * 8) % 8)
        text_mask('BOTH PCS', 19, 100, 700, spacing=1)
        text_mask('RPM', 19, 100, 600, spacing=1)

    def draw(self, img, scene, brightness, fan, status='', turn=None, fans=None):
        """turn: None, or the left dial's place while Time Warp is on, which the
        left gauge then shows instead of the brightness (WarpGauge).

        fans: None, and the right gauge is the plain one (FANS, this PC's
        number, the air in and out). Or, while a slave's fans are on the dial
        (controls.Controls.fans_face), (way, stepped, rpm): the gauge names the way
        the dial is in where FANS stands, and under it shows, for PC 1 the air in and
        out, for PC 2 the speed worked out for that PC's fans (`rpm`, a
        plain number; nothing when there is none), for SYNC that it is both PCs."""
        now = time.monotonic()
        dt = min(0.2, now - self.last) if self.last is not None else 0.0
        self.last = now
        if turn is None:
            self.bright.update(brightness, now, dt)
        else:
            if not self.warping:
                self.warp.reset()
            self.warp.update(turn, now, dt)
        self.warping = turn is not None
        self.fan.update(fan, now, dt)
        if turn is None:
            self.bright.draw(img, CENTERS[0], scene, now, dt, [(NAMES.get(scene, scene.upper()), True, 0)])
        else:
            self.warp.draw(img, CENTERS[0], scene, now, dt)
        if fans is None:
            self.fan.draw(img, CENTERS[1], scene, now, dt, self.air())
        else:
            way, stepped, rpm = fans
            sub = (self.air() if way == 'pc1' else [('BOTH PCS', True, 0)] if way == 'sync'
                   else [(f'{rpm:,}', True, 7), ('RPM', False, 0)] if rpm is not None else [])
            self.fan.draw(img, CENTERS[1], scene, now, dt, sub, WAYS[way], stepped)
        if status:                 # on a dark halo: legible over a bright backdrop
            m, _ = text_mask(status, 18, 100, 600)
            xy = ((img.width - m.width) // 2, img.height - m.height - 4)
            img.paste((0, 0, 0), xy, _status_halo(status))
            ImageDraw.Draw(img, "RGBA").bitmap(xy, m, fill=(255, 210, 120, 230))
        return img

    def air(self):
        """IN / OUT air temperatures from the fans' sensors, as sub-line pieces."""
        parts = []
        for side, label in (('in', 'IN'), ('out', 'OUT')):
            t = self.telemetry.link_mean('temperature_c', AIR[side])
            if t is not None:
                parts += [(label, False, 6), (f"{t:.1f}°", True, 18)]
        return parts

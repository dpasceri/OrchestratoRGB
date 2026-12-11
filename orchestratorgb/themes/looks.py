"""What the looks share, and nothing of any device: a theme takes these
without loading a device's file, on any machine.

- A moment's shape over time: `smoothstep`, `swell`, and `flash` with the
  `window` it is spread over on each desk light.
- Chance without dice: `hashf`, the same number for the same two integers on
  every run and every machine.
- Colour: `toward` and `hue_lerp` blend two colours; `make_palette` makes a
  palette from its stops. The themes' palettes: `palette` (the standing
  theme's), `EMBER_PALETTE` (with `spark_color`, which goes on past its gold),
  `FIREFLY_PALETTE` and `NIGHT_FIELD`.
- The desk in case millimetres (`FAN_MM`, `PLACES`) and `travel`, the metres
  from one place on it to another. Where each fan and each thing on the desk
  is, is one PC's own: its build (build.py), read once as this file is loaded.
- `RING_ANGLE`: where the four lights of each of the deck's dial rings sit.

Here so that a theme need not load the deck's file for one number. anims.py,
linkmap.py and deck.py give every one of these names too. Plain Python:
nothing here opens a device, and the one thing read is the build."""
from bisect import bisect_left
import colorsys
import math

from ..pc import build


# -- a moment's shape over time ------------------------------------------------

def smoothstep(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def swell(tau, rise, length):
    """0..1..0 over `length` s: eases up for `rise` s, then ebbs away (for
    the mousepad's slow lights, which change 40 times a second)."""
    if tau < rise:
        q = tau / rise
        return q * q * (3.0 - 2.0 * q)
    q = 1.0 - (tau - rise) / (length - rise)
    return q * q if q > 0.0 else 0.0


# s between two frames a desk light really shows: the mouse at the fans' 95 a
# second (every second fan frame, engine.mouse_every), the mousepad (PAD_HZ)
# and the dial rings (RING_HZ, engine.py)
DEVICE_PERIOD = {'mouse': 1 / 47.5, 'pad': 1 / 40, 'rings': 1 / 30}


def window(device, dt):
    """What a flash on `device` should be averaged over (flash's window): the
    time between two of its frames, or dt when the fans' frames are slower."""
    return max(dt, DEVICE_PERIOD.get(device, 0.0))


def flash(age, rise, length, power=2.0, window=0.0):
    """0..1..0 over `length` s (rise < length): eases up for `rise` s, then falls
    as (1 - q) ** power, q going 0 -> 1, to exactly 0 at `length` (swell's
    shape); 0 up to age 0 and from `length` on. With window > 0 it is the mean
    of 4 samples spread over [age - window, age], so a flash shorter than a
    device's frame interval still carries its light instead of falling
    between two frames."""
    if window > 0.0:
        step = window / 4
        return 0.25 * sum(flash(age - step * (j + 0.5), rise, length, power) for j in range(4))
    if age <= 0.0 or age >= length:
        return 0.0
    if age < rise:
        q = age / rise
        return q * q * (3.0 - 2.0 * q)
    return (1.0 - (age - rise) / (length - rise)) ** power


# -- chance without dice ---------------------------------------------------------

_MASK64 = (1 << 64) - 1


def hashf(seed, k=0):
    """A number in [0, 1) from two integers, the same on every run (splitmix64):
    variety for each moment without drawing from any random stream."""
    x = (seed * 0x9E3779B97F4A7C15 + k * 0xD1B54A32D192ED03 + 0x632BE59BD9B4E019) & _MASK64
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & _MASK64
    return ((x ^ (x >> 31)) >> 11) / 9007199254740992.0


# -- colour ----------------------------------------------------------------------

def toward(c, target, w):
    """c blended toward target by w (clamped to 0..1)."""
    w = max(0.0, min(1.0, w))
    return (c[0] + (target[0] - c[0]) * w, c[1] + (target[1] - c[1]) * w,
            c[2] + (target[2] - c[2]) * w)


def hue_lerp(c1, c2, p):
    """Blend two colors around the hue wheel (shortest arc), keeping
    saturation — an RGB lerp between distant hues passes through gray/white,
    which is exactly what candy paint must never do."""
    p = max(0.0, min(1.0, p))
    h1, s1, v1 = colorsys.rgb_to_hsv(c1[0] / 255, c1[1] / 255, c1[2] / 255)
    h2, s2, v2 = colorsys.rgb_to_hsv(c2[0] / 255, c2[1] / 255, c2[2] / 255)
    dh = (h2 - h1 + 0.5) % 1.0 - 0.5
    r, g, b = colorsys.hsv_to_rgb((h1 + dh * p) % 1.0,
                                  s1 + (s2 - s1) * p, v1 + (v2 - v1) * p)
    return (r * 255, g * 255, b * 255)


# the theme palette (teal crown -> electric -> royal -> violet -> neon pink)
PALETTE = [(0.00, (30, 255, 130)), (0.10, (0, 224, 255)), (0.45, (34, 51, 230)),
           (0.75, (138, 34, 224)), (1.00, (255, 20, 147))]


def _float(x):
    """An int as the float that holds it exactly, anything else as it is: an
    int and a float are added and multiplied as two floats, so the sums are
    the same, and two floats take Python's quicker way."""
    if type(x) is int:
        try:
            y = float(x)
        except OverflowError:
            return x
        if y == x:
            return y
    return x


def make_palette(stops):
    """A palette() for a list of (t, (r, g, b)) stops: t is clamped to 0..1 and
    the color interpolated linearly between the stops around it.

    Called a few hundred times a frame, so each segment's numbers are worked
    out once here; the arithmetic per call is the same as the plain
    `a + (b - a) * f` per channel, so the colors are exactly the same. The
    segment holding t is the first that ends at or past it, found by bisection
    when the stops go up (every palette here), else by walking them."""
    segments = tuple((t1, t0, t1 - t0, t1 > t0, c0[0], c0[1], c0[2],
                      c1[0] - c0[0], c1[1] - c0[1], c1[2] - c0[2])
                     for (t0, c0), (t1, c1) in zip(stops, stops[1:]))
    last = stops[-1][1]
    ends = tuple(s[0] for s in segments)
    if all(a <= b for a, b in zip(ends, ends[1:])):
        # (t0, span, rising, r, g, b, dr, dg, db) of each, then None: past the last
        found = tuple((_float(t0), _float(span), rising, *map(_float, numbers))
                      for _, t0, span, rising, *numbers in segments) + (None,)

        def pal(t):
            if t < 0.0:
                t = 0.0
            elif not t <= 1.0:           # above 1, or NaN (which max/min turned into 1)
                t = 1.0
            segment = found[bisect_left(ends, t)]
            if segment is None:
                return last
            t0, span, rising, r, g, b, dr, dg, db = segment
            f = (t - t0) / span if rising else 0.0
            return (r + dr * f, g + dg * f, b + db * f)
        return pal

    def pal(t):
        if t < 0.0:
            t = 0.0
        elif not t <= 1.0:               # above 1, or NaN (which max/min turned into 1)
            t = 1.0
        for t1, t0, span, rising, r, g, b, dr, dg, db in segments:
            if t <= t1:
                f = (t - t0) / span if rising else 0.0
                return (r + dr * f, g + dg * f, b + db * f)
        return last
    return pal


palette = make_palette(PALETTE)

# ember's palette, from a dull coal to gold
EMBER_PALETTE = make_palette([(0.00, (50, 0, 0)), (0.28, (170, 8, 0)),
                              (0.52, (255, 45, 0)), (0.76, (255, 115, 4)),
                              (1.00, (255, 180, 36))])
WHITE_HOT = (255, 226, 150)        # a spark's core: tinted, never white


def spark_color(heat):
    """Ember palette, continued past gold toward white-hot for heat > 1."""
    if heat <= 1.0:
        return EMBER_PALETTE(heat)
    p = min(1.0, (heat - 1.0) / 0.3)
    gold = EMBER_PALETTE(1.0)
    return tuple(a + (b - a) * p for a, b in zip(gold, WHITE_HOT))


# firefly's palette, from the night's blue to the fireflies' green
FIREFLY_PALETTE = make_palette([(0.00, (6, 10, 64)), (0.30, (0, 64, 58)),
                                (0.55, (6, 130, 30)), (0.80, (90, 210, 0)),
                                (1.00, (190, 255, 30))])
# the night by case height: sky on the top fans, treeline, meadow at the bottom
NIGHT_FIELD = make_palette([(0.00, (4, 9, 60)), (0.34, (3, 14, 52)), (0.46, (0, 34, 40)),
                            (0.62, (0, 44, 18)), (0.82, (3, 64, 12)), (1.00, (5, 78, 12))])


# -- the desk in case millimetres ------------------------------------------------

# The desk in case millimetres, as the 3D viewer draws it: +X toward the case
# front, +Y up, +Z toward the glass, the origin at the centre of the case floor.
# Where each fan's middle and each thing on the desk is, is this PC's build
# (build.py says what each name is, and checks every number before it is here);
# where a PC's own folder says nothing, the sample build, whose numbers are the
# page's own (case-fans.js CASE_MOUNTS for the fans, the *_POSE of case-stand.js,
# case-mouse.js and case-mousepad.js for the desk; the deck's keys and rings are
# estimates, beside the keyboard's right end). If one of those moves, the
# sample moves with it.
_BUILD = build.get()
FAN_MM = {int(ch): at for ch, at in _BUILD['fans'].items()}      # {a fan's channel: its middle (x, y, z)}
PLACES = dict(_BUILD['places'])                                  # {a place's name: where it is (x, y, z)}
_TRAVEL = {}


def where(p):
    """Case millimetres (x, y, z) of a fan channel, a PLACES name or an (x, y, z)."""
    if isinstance(p, str):
        return PLACES[p]
    if isinstance(p, int):
        return FAN_MM[p]
    x, y, z = p
    return (x, y, z)


def travel(a, b):
    """Metres in a straight line between two of: a fan channel, a PLACES name or
    an (x, y, z) in case millimetres."""
    named = isinstance(a, (int, str)) and isinstance(b, (int, str))    # moving points: not kept
    d = _TRAVEL.get((a, b)) if named else None
    if d is None:
        d = math.dist(where(a), where(b)) / 1000.0
        if named:
            _TRAVEL[(a, b)] = d
    return d


# -- the deck's dial rings ---------------------------------------------------------

# Where the four lights of each ring sit (the order deck.Deck.ring_colors takes
# them in), in turns clockwise from the top of the knob (away from the seat):
# top, left, bottom, right — they run anticlockwise. Seen by eye on a real one:
# red/green/blue/white on 0-3 of both rings showed as top/left/bottom/right.
RING_ANGLE = (0.0, 0.75, 0.5, 0.25)

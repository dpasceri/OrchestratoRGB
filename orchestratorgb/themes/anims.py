"""Scenes for the orchestratorgb engine. Select with PUT /v1/controls and a scene name.

A scene is an object with render(frame, t, dt) that paints float (r, g, b)
tuples into frame.buf, indexed by Led.i (see linkmap). An optional
render_mouse(frame, t, dt) draws the mouse; without it the engine paints the
theme wash there, as it does on the keyboard and the Stream Deck. So do
render_stand, render_pad and render_rings(frame, t, dt, dials), which draws the
Stream Deck's two dial rings from the knobs' motion (controls.Dial), and
render_deck, which colours the deck keys in DECK_KEYS and should paint them
through a KeyPainter (the deck drops feature writes sent back-to-back; the
wash it gets otherwise is not limited). render() can read the knobs too, in
frame.dials (empty when a tool does not set them). Brightness is
the Stream Deck's left dial (controls.py) — scenes render at full level and the
engine scales every output. The tools the themes share that paint the fans or
the deck (ring_comet, streak, ring_spot, Trigger, KeyPainter) follow Painter;
the ones that need no device and no fan map (flash, hashf, toward, the
palettes, the desk in millimetres, ...) are in looks.py, and every one of
them can still be imported from here.
"""
import colorsys
import heapq
import importlib
import math
import random
import traceback

from ..map.linkmap import (LEDS, FANS, COLUMNS, ROWS, FAN_LEDS, FAN_OUTER, FAN_INNER,
                          STRAND_ORDER, STRAND_LEN, R_OUTER, column_leds)
from .looks import (DEVICE_PERIOD, EMBER_PALETTE, FAN_MM, FIREFLY_PALETTE, NIGHT_FIELD, PLACES,
                    RING_ANGLE, WHITE_HOT, flash, hashf, hue_lerp, make_palette, palette, smoothstep,
                    spark_color, swell, toward, travel, where, window)
from ..devices.nightsword import FRONT, SCROLL, LOGO, REAR
from ..devices import mm700
from ..devices import st100

TWO_PI = 2 * math.pi
# the deck keys a scene colours (render_deck): the row under the screen and the third row.
# The second row shows the shortcuts' pictures, and the bottom row, which is empty, shows
# the third row's colours again (controls.EMPTY_KEYS)
DECK_KEYS = (0, 1, 2, 6, 7, 8)
Y_COLOR = [palette(l.y) for l in LEDS]     # the case-height fade, per LED


class Identify:
    """Mapping check: each fan a distinct hue; outer rings bright, inner dim."""
    HUES = {ch: k / len(STRAND_ORDER) for k, ch in enumerate(STRAND_ORDER)}

    def render(self, frame, t, dt):
        buf = frame.buf
        for led in LEDS:
            buf[led.i] = _hsv(self.HUES[led.ch], 1.0, 255 if led.outer else 60)


class Fade:
    """The static drip fade, rendered live from case-space y (sanity check)."""
    def render(self, frame, t, dt):
        frame.buf[:] = Y_COLOR


class Droplets:
    """Drops of the theme palette leak from fan to fan down each column,
    over a dim background fade, and splash at the bottom."""

    GRAVITY = 0.55        # case-units / s^2
    SPAWN = 0.45          # drops per second per column
    BG = 0.10             # background fade level
    SIGMA = 0.05          # drop glow radius (case units)

    def __init__(self):
        self.drops = []       # dict(x, y, vy, lane, col)
        self.splashes = []    # dict(x, y, age)
        self._bg = [(r * self.BG, g * self.BG, b * self.BG) for r, g, b in Y_COLOR]

    def _column_geometry(self, col):
        chans = COLUMNS[col]
        top = min(FANS[c][3] for c in chans) - 0.11
        bottom = max(FANS[c][3] for c in chans) + 0.11
        x = FANS[chans[0]][2]
        return x, top, bottom

    def render(self, frame, t, dt):
        buf = frame.buf
        # background: the fade, dimmed
        buf[:] = self._bg

        # spawn
        for col in COLUMNS:
            rate = self.SPAWN * (0.4 if col == "rear" else 1.0)
            if random.random() < rate * dt:
                x, top, _ = self._column_geometry(col)
                self.drops.append({
                    "col": col, "x": x, "y": top,
                    "vy": 0.05,
                    "lane": random.choice((-0.055, 0.0, 0.055)),
                })

        # advance + draw drops
        keep = []
        for d in self.drops:
            d["vy"] += self.GRAVITY * dt
            d["y"] += d["vy"] * dt
            x, top, bottom = self._column_geometry(d["col"])
            if d["y"] >= bottom:
                self.splashes.append({"x": x, "y": bottom - 0.06, "age": 0.0})
                continue
            keep.append(d)
            dx_lane = d["x"] + d["lane"]
            base = palette(d["y"])
            for led in column_leds(x):           # only this column's fans
                dist2 = ((led.x - dx_lane) ** 2 + (led.y - d["y"]) ** 2)
                w = math.exp(-dist2 / (2 * self.SIGMA ** 2))
                if w < 0.02:
                    continue
                # glossy head: brighter than palette + white spark
                r, g, b = buf[led.i]
                buf[led.i] = (r + w * (base[0] * 1.5 + 50),
                              g + w * (base[1] * 1.5 + 60),
                              b + w * (base[2] * 1.5 + 60))
        self.drops = keep

        # splashes: expanding fading ring of the pool color
        alive = []
        for s in self.splashes:
            s["age"] += dt
            if s["age"] < 0.6:
                alive.append(s)
            radius = 0.03 + s["age"] * 0.25
            fade = max(0.0, 1.0 - s["age"] / 0.6) ** 2
            pool = palette(0.95)
            for led in LEDS:
                dist = math.hypot(led.x - s["x"], led.y - s["y"])
                w = math.exp(-((dist - radius) ** 2) / (2 * 0.03 ** 2)) * fade
                if w < 0.02:
                    continue
                r, g, b = buf[led.i]
                buf[led.i] = (r + w * pool[0], g + w * pool[1], b + w * pool[2])
        self.splashes = alive


class Theme:
    """The standing theme: QX fans a static drip gradient (side column in
    thirds, rear exhaust carries the full palette compressed), LX fans
    breathing between their gradient segment endpoints. The static part is
    precomputed once (THEME_STATIC); only the LX LEDs change per frame."""

    # cold-intake row (ch2/4/6) and floor LX-Rs (ch5/3) sit at the case
    # bottom: deep-palette spans sweeping front -> rear toward the pink pole
    QX_RANGE = {1: (0.0, 1.0), 15: (0.0, 0.33), 18: (0.33, 0.67), 13: (0.67, 1.0),
                2: (0.60, 0.80), 4: (0.72, 0.92), 6: (0.84, 1.0)}
    LX_SHIFT = {14: (0.05, 0.33), 16: (0.33, 0.67), 17: (0.67, 1.0),
                5: (0.70, 0.90), 3: (0.82, 1.0)}
    BREATHE_PERIOD = 6.0     # seconds per full there-and-back

    def render(self, frame, t, dt):
        phase = (1 - math.cos(2 * math.pi * t / self.BREATHE_PERIOD)) / 2
        buf = frame.buf
        buf[:] = THEME_STATIC
        for i, (ar, ag, ab), (zr, zg, zb) in THEME_BREATHE:
            buf[i] = (ar + (zr - ar) * phase, ag + (zg - ag) * phase,
                      ab + (zb - ab) * phase)


def theme_t(ch, angle, radius):
    """The standing theme's palette position for a LED on fan ch."""
    if ch in Theme.QX_RANGE:
        t0, t1 = Theme.QX_RANGE[ch]
    else:
        t0, t1 = Theme.LX_SHIFT[ch]
    if radius < 0.06:
        return (t0 + t1) / 2
    return t0 + (t1 - t0) * (1 - math.cos(angle)) / 2


THEME_STATIC = [(0.0, 0.0, 0.0)] * STRAND_LEN   # QX LEDs: fixed colors
THEME_BREATHE = []                               # LX LEDs: (i, color_a, color_b)
for _led in LEDS:
    if _led.ch in Theme.QX_RANGE:
        THEME_STATIC[_led.i] = palette(theme_t(_led.ch, _led.angle, _led.radius))
    else:
        _ta, _tb = Theme.LX_SHIFT[_led.ch]
        THEME_BREATHE.append((_led.i, palette(_ta), palette(_tb)))


# ---------------------------------------------------------------------------
# Overlay machinery: theme base + drip/blob/twinkle helpers
# ---------------------------------------------------------------------------

# column plumbing: (upper fan, lower fan) pairs a drop can traverse
DRIP_PAIRS = [(14, 16), (16, 17), (15, 18), (18, 13)]

CYCLONE_RPS = 0.55            # rear-exhaust cyclone, revolutions per second


def ang_dist(a, b):
    """Shortest angular distance (radians)."""
    d = (a - b) % TWO_PI
    return min(d, TWO_PI - d)


def fan_edge(ch, edge):
    """Case-space (x, y) of a fan's top or bottom rim point."""
    _, _, cx, cy = FANS[ch]
    return cx, cy + (R_OUTER if edge == "bottom" else -R_OUTER)


def nearest_fan(x, y):
    """Channel of the fan whose center is closest to a case-space point."""
    return min(FANS, key=lambda ch: (FANS[ch][2] - x) ** 2 + (FANS[ch][3] - y) ** 2)


def theme_t_for_y(x, y):
    """The standing theme's palette position at a case-space point (via the
    fan owning that point)."""
    ch = nearest_fan(x, y)
    if ch in Theme.QX_RANGE:
        t0, t1 = Theme.QX_RANGE[ch]
    else:
        t0, t1 = Theme.LX_SHIFT[ch]
    _, _, _, cy = FANS[ch]
    frac = max(0.0, min(1.0, (y - (cy - R_OUTER)) / (2 * R_OUTER)))
    return t0 + (t1 - t0) * frac


class Twinkles:
    """Managed sparkle pool: brief white-tinted glints on specific LEDs."""

    def __init__(self):
        self.pool = []   # dict(led, delay, life, age, color)

    def burst(self, leds, base_color, n=6, max_delay=0.5):
        for led in random.sample(leds, min(n, len(leds))):
            self.pool.append({
                "led": led, "age": 0.0,
                "delay": random.uniform(0.0, max_delay),
                "life": random.uniform(0.22, 0.5),
                # tinted glints, not white flashes
                "color": tuple(0.75 * c + 55 for c in base_color),
            })

    def render(self, frame, dt):
        buf = frame.buf
        alive = []
        for s in self.pool:
            s["age"] += dt
            a = s["age"] - s["delay"]
            if a < 0:
                alive.append(s)
                continue
            p = a / s["life"]
            if p >= 1.0:
                continue
            alive.append(s)
            w = math.sin(math.pi * p) ** 2 * 0.8
            r, g, b = s["color"]
            i = s["led"].i
            br, bg, bb = buf[i]
            buf[i] = (br + w * r, bg + w * g, bb + w * b)
        self.pool = alive


class Painter:
    """Painting helpers shared by every scene that draws objects."""
    # Lesson from footage: the fan FACE (blades, lit by the inner rings) is
    # the big visible surface; the outer ring is a thin halo. Objects must
    # occlude the theme (push it down) and replace it with saturated color —
    # additive stacking reads as "the fan turned white".

    def paint(self, frame, led, w, color, gain=1.0, occlude=0.65):
        """Blend: dim the base by the object's coverage, add its color."""
        if w < 0.02:
            return
        i = led.i
        r, g, b = frame.buf[i]
        k = 1.0 - occlude * (w if w < 1.0 else 1.0)
        ar, ag, ab = color[0] * w * gain, color[1] * w * gain, color[2] * w * gain
        m = ar if ar > ag else ag
        if ab > m:
            m = ab
        if m > 255.0:                       # cap hue-preserving
            ar = ar * 255.0 / m
            ag = ag * 255.0 / m
            ab = ab * 255.0 / m
        frame.buf[i] = (r * k + ar, g * k + ag, b * k + ab)

    def rim_wedge(self, frame, ch, angle, width, color, gain, body=1.25,
                  occlude=0.55):
        """Light a wedge of fan ch centred on `angle`; inner ring (the blade
        disc) carries the body of the shape, outer ring is the halo."""
        for led in FAN_LEDS[ch]:
            w = math.exp(-(ang_dist(led.angle, angle) ** 2) / (2 * width ** 2))
            if not led.outer:
                w = min(1.0, w * body)
            self.paint(frame, led, w, color, gain=gain, occlude=occlude)

    def glow_point(self, frame, x, y, sigma, color, gain, only_x=None,
                   body=1.4, occlude=0.6, wmul=1.0):
        """2D gaussian object at a case-space point; blades carry the body.
        only_x restricts it to the fan column at that x."""
        for led in (LEDS if only_x is None else column_leds(only_x)):
            d2 = (led.x - x) ** 2 + (led.y - y) ** 2
            w = math.exp(-d2 / (2 * sigma ** 2))
            if not led.outer:
                w = min(1.0, w * body)
            self.paint(frame, led, w * wmul, color, gain=gain,
                       occlude=occlude)

    def fan_keys(self, ch, top_half=False):
        """LEDs of fan ch (all, or just its top half)."""
        if top_half:
            return [l for l in FAN_LEDS[ch] if not l.y > FANS[ch][3]]
        return FAN_LEDS[ch]


# -- shared tools for the themes ---------------------------------------------
# The fans run at 95 frames a second, and each desk
# light shows its own share of those frames: the stand every one, the mouse
# every second (47.5 a second), the mousepad 40 and the dial rings 30 a second.
# These keep a moment looking the same on every light and at either rate, and
# none of them draws from a random stream. flash and the window it is spread
# over, hashf and the desk in millimetres are in looks.py.

COMET_TAIL = 0.6        # a comet's tail just behind its head, against the head's light
COMET_EASE = 1.0        # rad/s (a sixth of a turn a second): slower, a comet draws its tail in


def ring_comet(painter, frame, ch, head, color, gain=1.6, width=0.30, tail=1.2, speed=0.0,
               dt=0.0, occlude=0.75, wmul=1.0):
    """A comet round fan ch's outer ring (FAN_OUTER: both faces of a QX). Its
    head is at `head` radians (as Led.angle runs), `width` rad wide, moving at
    `speed` rad/s (the sign is its direction), with a tail `tail` rad long
    behind it. The tail grows with the speed up to COMET_EASE rad/s, so a
    comet easing to a stop or turning round draws its tail in and out again;
    standing still it has none, and a speed that jumps (a dead stop, a
    reversal in one frame) still moves the tail at once, so ease the speed.
    A fast head covers several LEDs in a frame (2.6 at 4 turns a second and
    36 fps), so it is blurred by the arc it covers in dt (a box that long
    spreads light by 0.29 of it) and keeps its light: it smears at 36 fps
    instead of skipping LEDs, as bright as at 95. The tail
    grows in where the head fades and is gone at the far side of the ring, so
    no LED steps as the comet goes past. Painted with painter.paint, so it
    stays saturated."""
    sigma = math.hypot(width, 0.29 * abs(speed) * dt)
    peak, s2 = width / sigma, 2.0 * sigma * sigma
    back = -1.0 if speed > 0.0 else 1.0 if speed < 0.0 else 0.0     # the sign of "behind"
    far = math.exp(-math.pi / tail) if tail > 0.0 else 0.0
    trail = COMET_TAIL * smoothstep(abs(speed) / COMET_EASE)
    exp, pi = math.exp, math.pi
    for led in FAN_OUTER[ch]:
        d = (led.angle - head + pi) % TWO_PI - pi              # rad ahead of the head
        g = exp(-d * d / s2)
        w = peak * g
        b = back * d
        if b > 0.0 and tail > 0.0:
            w += trail * (exp(-b / tail) - far) / (1.0 - far) * (1.0 - g)
        painter.paint(frame, led, w * wmul, color, gain=gain, occlude=occlude)


def streak(painter, frame, x, y, px, py, color, gain=1.8, sigma=0.03, tail=0.35, only_x=None,
           body=1.3, occlude=0.6, wmul=1.0):
    """A fast light painted along the path it covered since the last frame: a
    capsule `sigma` wide (case units) from (px, py), where it was dt ago, to
    (x, y), where it is now. Its weight is exp(-d^2 / 2 sigma^2) x (tail +
    (1 - tail) u), d the distance to the path and u going 0 at the back to 1
    at the head; the whole capsule gives the light of one still glow, so a
    light that crosses several LEDs in a frame shows as one streak, never a
    row of dots, with the same light at 36 and 95 fps. Blades (inner rings)
    carry the body as in glow_point; only_x keeps it to the fan column at
    that x. The back dims toward `tail` only as the path grows (halfway at
    2.5 sigma, all of it by many sigma), so a light standing still is a
    plain glow and a slow one stays one: a taper across a short path would
    be a hard edge through the glow, every LED it passes stepping by about
    its own light in one frame."""
    vx, vy = x - px, y - py
    l2 = vx * vx + vy * vy
    s2 = 2.0 * sigma * sigma
    c = math.sqrt(TWO_PI) * sigma
    path = math.sqrt(l2)
    tail = 1.0 - (1.0 - tail) * path / (path + c)
    # a still glow's light (2 pi sigma^2) over the capsule's: its two half-round
    # ends (pi sigma^2 (1 + tail)) and its body (L sqrt(2 pi) sigma (1 + tail) / 2)
    norm = 2.0 * c / ((1.0 + tail) * (path + c)) if l2 > 0.0 else 1.0
    exp = math.exp
    leds = LEDS if only_x is None else column_leds(only_x)
    # Painter.paint leaves an LED under weight 0.02 alone, and the weight is at
    # most `top` on the path and falls with exp(-d^2 / s2) away from it, so an LED
    # further than `reach` from the path's box gets nothing: it is not looked at,
    # and one nearer that still gets under 0.02 is not handed to paint().
    # (Another painter's paint may take less: then every LED is looked at and handed to it.)
    floor = -math.inf
    if getattr(getattr(painter, 'paint', None), '__func__', None) is Painter.paint:
        floor = 0.02
        top = (abs(norm) * max(1.0, abs(tail)) if l2 > 0.0 else 1.0) * max(1.0, abs(body)) * abs(wmul)
        if math.isfinite(top) and math.isfinite(x + y + px + py) and s2 > 0.0 and math.isfinite(s2):
            if top < 0.02 * (1.0 - 1e-6):
                return                      # no LED gets 0.02: paint() would leave every one
            # with room to spare for rounding: a weight there is under 0.02 by 1e-6 of it
            reach = math.sqrt(s2 * max(0.0, math.log(top / 0.02) + 1e-6)) * 1.0001 + 1e-9
            x0, x1 = (px, x) if px < x else (x, px)
            y0, y1 = (py, y) if py < y else (y, py)
            x0, x1, y0, y1 = x0 - reach, x1 + reach, y0 - reach, y1 + reach
            leds = [led for led in leds if x0 <= led.x <= x1 and y0 <= led.y <= y1]
    for led in leds:
        ax, ay = led.x - px, led.y - py
        if l2 > 0.0:
            u = (ax * vx + ay * vy) / l2
            u = 0.0 if u < 0.0 else 1.0 if u > 1.0 else u
            ax -= u * vx
            ay -= u * vy
            w = exp(-(ax * ax + ay * ay) / s2) * (tail + (1.0 - tail) * u) * norm
        else:
            w = exp(-(ax * ax + ay * ay) / s2)
        if not led.outer:
            w = min(1.0, w * body)
        w *= wmul
        if w < floor:
            continue
        painter.paint(frame, led, w, color, gain=gain, occlude=occlude)


# each dial ring's lights by index in frame.rings -> turns clockwise from the top
# of the knob (0 top, 0.25 right, 0.5 bottom, 0.75 left), for ring_spot
RING_TURNS = tuple({4 * e + j: a for j, a in enumerate(RING_ANGLE)} for e in (0, 1))


def ring_spot(lights, angles, center, sigma, color, weight=1.0):
    """Blend `color` into desk lights round a ring, never adding, so they stay
    at 255 or below and saturated: light i goes toward it by weight x
    exp(-d^2 / 2 sigma^2), d the distance in turns, the short way round, from
    angles[i] to center. angles maps a light's index to turns: st100.ANGLE for
    the stand's band (clockwise from above, 0 at the back, 0.75 the case's
    side), RING_TURNS[e] for dial ring e. A sigma of half an LED or more
    (stand 0.0625, rings 0.125) glides between LEDs."""
    m = max(color)
    if m > 255.0:                       # limit it without changing its hue
        color = tuple(c * 255.0 / m for c in color)
    s2 = 2.0 * sigma * sigma
    for i, a in angles.items():
        d = (a - center + 0.5) % 1.0 - 0.5
        w = weight * math.exp(-d * d / s2)
        if w > 0.001:
            lights[i] = toward(lights[i], color, w)


class Trigger:
    """Fires once each time a pure signal (bellows(t), gust(t)) rises above hi,
    and re-arms only when it falls back below lo (lo < hi). The first call only
    arms it, when the value is below lo, so selecting a theme never fires on
    its first frame. With chance < 1 the n-th crossing fires only if
    hashf(n, salt) < chance: the same on every run, and a signal that peaks on
    a beat no longer fires on one."""

    def __init__(self, hi, lo, chance=1.0, salt=0):
        self.hi, self.lo, self.chance, self.salt = hi, lo, chance, salt
        self.armed = None           # until the first call
        self.crossings = 0

    def __call__(self, value):
        if self.armed is None:
            self.armed = value < self.lo
            return False
        if not self.armed:
            if value < self.lo:
                self.armed = True
            return False
        if value <= self.hi:
            return False
        self.armed = False
        self.crossings += 1
        return self.chance >= 1.0 or hashf(self.crossings, self.salt) < self.chance


# the free deck keys as the owner sees the deck: (column, row), columns left to
# right, row 0 the keys right under the LCD (0-2), row 1 the third row (6-8);
# the shortcuts' row between them is skipped, so the two rows are neighbours
DECK_GRID = {k: (k % 3, 0 if k < 3 else 1) for k in DECK_KEYS}


def deck_neighbours(k):
    """The free keys next to key k: one column or one row away, not diagonal."""
    c, r = DECK_GRID[k]
    return tuple(j for j, (cj, rj) in DECK_GRID.items() if abs(cj - c) + abs(rj - r) == 1)


def deck_rgb(c):
    """A key colour as the deck shows it at full brightness (engine.clamp_colors,
    then Deck.send's & ~3): limited to 255 without changing its hue, in whole
    numbers, the two low bits dropped."""
    r, g, b = c
    m = r if r > g else g
    if b > m:
        m = b
    if m > 255.0:
        s = 255.0 / m
        r, g, b = r * s, g * s, b * s
    return (int(r) & ~3 if r > 0.0 else 0, int(g) & ~3 if g > 0.0 else 0,
            int(b) & ~3 if b > 0.0 else 0)


class KeyPainter:
    """A theme's deck key colours, kept to what the deck takes: each key colour
    is a feature write, and the deck drops feature writes sent back-to-back
    (deck.py). At most per_frame keys change in a frame, the largest change
    first, and at most per_s a second (a token bucket that saves up no more
    than per_frame + 4 changes); a key that gets no turn keeps its colour and
    catches up on a later frame. Colours are compared as the deck shows them
    at full brightness (deck_rgb), so a change it cannot show costs nothing.
    The first call shows every key at once, with no ramp up from black."""

    def __init__(self, per_s=60.0, per_frame=2, keys=DECK_KEYS):
        self.per_s, self.per_frame, self.keys = per_s, per_frame, tuple(keys)
        self.shown = None           # key -> (r, g, b) at full level, as last shown
        self.seen = {}              # key -> deck_rgb of it
        self.tokens = 0.0
        self.pending = 0            # keys still short of their wanted colour

    def show(self, frame, want, dt):
        """The last call of render_deck. want maps every key in keys to its
        (r, g, b) at full level; writes all of them into frame.deck_keys and
        returns how many changed this frame."""
        if self.shown is None:
            self.shown = {k: want[k] for k in self.keys}
            self.seen = {k: deck_rgb(want[k]) for k in self.keys}
            changed = len(self.keys)
        else:
            self.tokens = min(self.per_frame + 4.0, self.tokens + self.per_s * dt)
            moves = []
            for k in self.keys:
                a, b = deck_rgb(want[k]), self.seen[k]
                if a != b:
                    moves.append((-abs(a[0] - b[0]) - abs(a[1] - b[1]) - abs(a[2] - b[2]), k, a))
            moves.sort()
            changed = min(self.per_frame, int(self.tokens), len(moves))
            for _, k, a in moves[:changed]:
                self.shown[k], self.seen[k] = want[k], a
            self.tokens -= changed
            self.pending = len(moves) - changed
        keys, shown = frame.deck_keys, self.shown
        for k in self.keys:
            keys[k] = shown[k]
        return changed


class ThemeOverlay(Painter):
    """Base for scenes that paint on top of the unchanged standing theme."""

    def __init__(self):
        self.base = Theme()
        self.twinkles = Twinkles()

    def render(self, frame, t, dt):
        self.base.render(frame, t, dt)
        self.overlay(frame, t, dt)
        self.twinkles.render(frame, dt)

    def overlay(self, frame, t, dt):
        raise NotImplementedError


def cyclone(scene, frame, t):
    """Rear exhaust: the whole palette wrapped around the outer rings as a
    spinning wheel — teal pole and pink pole opposite each other, triangle-
    mapped so the hue is continuous everywhere (no seam), with a rotating
    brightness crest at the teal pole giving the cyclone its front."""
    head = (t * CYCLONE_RPS * TWO_PI) % TWO_PI
    for led in FAN_OUTER[1]:
        rel = (led.angle - head) % TWO_PI
        tt = 1.0 - abs(rel / math.pi - 1.0)     # 0 at crest -> 1 opposite
        col = palette(tt)
        gain = 0.95 + 0.45 * math.cos(rel)      # crest bright, tail calm
        scene.paint(frame, led, 1.0, col, gain=gain, occlude=0.85)


class CandyDrip(ThemeOverlay):
    """Candy paint: a bead swells at a fan's bottom rim, detaches, free-falls
    the gap, and lands on the fan below — spreading around its top rim and
    twinkling as it melts into that fan's own colors."""

    SPAWN = 0.30          # drips per second (whole case)
    GRAVITY = 0.50
    SWELL_T = 1.3
    ABSORB_T = 1.1

    def __init__(self):
        super().__init__()
        self.drips = []

    def overlay(self, frame, t, dt):
        if random.random() < self.SPAWN * dt and len(self.drips) < 4:
            up, down = random.choice(DRIP_PAIRS)
            color = palette(Theme.QX_RANGE.get(up, Theme.LX_SHIFT.get(up))[1])
            self.drips.append({"up": up, "down": down, "phase": "swell",
                               "age": 0.0, "vy": 0.0, "y": None, "color": color})

        keep = []
        for d in self.drips:
            d["age"] += dt
            up, down, col = d["up"], d["down"], d["color"]
            bx, by = fan_edge(up, "bottom")
            _, ty = fan_edge(down, "top")

            if d["phase"] == "swell":
                p = smoothstep(d["age"] / self.SWELL_T)
                # bead grows at the 6 o'clock wedge of the upper fan
                self.rim_wedge(frame, up, math.pi, 0.28 + 0.25 * p, col,
                               gain=1.9 * p)
                if d["age"] >= self.SWELL_T:
                    d.update(phase="fall", age=0.0, y=by, vy=0.03)
                keep.append(d)

            elif d["phase"] == "fall":
                d["vy"] += self.GRAVITY * dt
                d["y"] += d["vy"] * dt
                # the bead in flight: bottom of upper fan lets go while the
                # glow already reaches for the lower fan's top rim
                self.glow_point(frame, bx, d["y"], 0.045, col, gain=2.2,
                                only_x=bx)
                # faint white head
                self.glow_point(frame, bx, d["y"], 0.02, (90, 100, 100),
                                gain=1.0, only_x=bx)
                if d["y"] >= ty + 0.015:
                    d.update(phase="absorb", age=0.0)
                    land = palette(theme_t(down, 0.0, 1.0))
                    self.twinkles.burst(self.fan_keys(down, top_half=True),
                                        land, n=7, max_delay=0.55)
                keep.append(d)

            else:  # absorb: spread around the lower fan's top rim, fade out
                p = d["age"] / self.ABSORB_T
                if p < 1.0:
                    spread = 0.25 + 2.2 * smoothstep(p)      # wedge widens
                    fade = (1.0 - p) ** 1.6
                    self.rim_wedge(frame, down, 0.0, spread, col,
                                   gain=1.8 * fade)
                    keep.append(d)
                # else: drop fully melted — occasionally leak onward
                elif down in (16, 18) and random.random() < 0.35:
                    nxt = 17 if down == 16 else 13
                    col2 = palette(Theme.QX_RANGE.get(down, Theme.LX_SHIFT.get(down))[1])
                    self.drips.append({"up": down, "down": nxt, "phase": "swell",
                                       "age": 0.0, "vy": 0.0, "y": None,
                                       "color": col2})
        self.drips = keep


class Syrup(ThemeOverlay):
    """Slow candy syrup: the drop never detaches — it stretches, a glowing
    filament bridging both fans, then snaps and ripples into the lower fan
    with a shimmer. Viscous and glossy."""

    SPAWN = 0.22
    STRETCH_T = 3.2
    SNAP_T = 0.35
    RIPPLE_T = 1.4
    SHIMMER_HZ = 36

    def __init__(self):
        super().__init__()
        self.strands = []

    def overlay(self, frame, t, dt):
        if random.random() < self.SPAWN * dt and len(self.strands) < 3:
            up, down = random.choice(DRIP_PAIRS)
            col = palette(Theme.QX_RANGE.get(up, Theme.LX_SHIFT.get(up))[1])
            self.strands.append({"up": up, "down": down, "age": 0.0,
                                 "phase": "stretch", "color": col})

        keep = []
        for s in self.strands:
            s["age"] += dt
            up, down, col = s["up"], s["down"], s["color"]
            bx, by = fan_edge(up, "bottom")
            _, ty = fan_edge(down, "top")

            if s["phase"] == "stretch":
                p = smoothstep(s["age"] / self.STRETCH_T)
                head_y = by + (ty - by + 0.02) * p
                # source wedge holds while the filament reaches down
                self.rim_wedge(frame, up, math.pi, 0.30, col, gain=1.6)
                steps = 5
                # viscous shimmer: tiny noise on the strand, redrawn SHIMMER_HZ
                # times a second at any frame rate
                tick = int(t * self.SHIMMER_HZ + 1e-6)
                if s.get("tick") != tick:
                    s["tick"] = tick
                    s["shimmer"] = [0.9 + 0.2 * random.random() for _ in range(steps + 1)]
                for i in range(steps + 1):
                    yy = by + (head_y - by) * i / steps
                    g = 1.5 * (0.45 + 0.55 * (i / steps))    # brighter head
                    g *= s["shimmer"][i]
                    self.glow_point(frame, bx, yy, 0.028, col, gain=g / steps * 3,
                                    only_x=bx)
                if s["age"] >= self.STRETCH_T:
                    s.update(phase="snap", age=0.0)
                keep.append(s)

            elif s["phase"] == "snap":
                # held to 1: the frame a snap ends on (after a stall, many SNAP_T past
                # it) painted the flick with a negative gain, found by
                # tests/test_prop_looks.py
                p = min(1.0, s["age"] / self.SNAP_T)
                # strand recoils upward: bright flick at the source
                self.rim_wedge(frame, up, math.pi, 0.22, col,
                               gain=2.4 * (1 - p))
                if s["age"] >= self.SNAP_T:
                    s.update(phase="ripple", age=0.0)
                    land = palette(theme_t(down, 0.0, 1.0))
                    self.twinkles.burst(self.fan_keys(down), land, n=9,
                                        max_delay=0.8)
                keep.append(s)

            else:  # ripple: two wavefronts run around the lower fan's rim
                p = s["age"] / self.RIPPLE_T
                if p < 1.0:
                    front = p * math.pi                       # 0 -> pi
                    fade = (1.0 - p) ** 1.4
                    for a in (front, -front):
                        self.rim_wedge(frame, down, a % TWO_PI, 0.22, col,
                                       gain=1.7 * fade)
                    keep.append(s)
        self.strands = keep


class LavaLamp(ThemeOverlay):
    """The reversal: gooey blobs of the pink pool rise through the columns.
    A blob is a broad horizontal wash that sweeps across each fan's whole
    face (blades first, ring as halo) — you see it enter a fan at the bottom
    of the disc and leave at the top. Melting is a slow color-bleed into the
    fan's own palette, never a flash. Some blobs stall and sink back."""

    SPAWN = 0.30
    SPEED = 0.052         # case-units/s terminal speed (~3s per fan)
    SIGMA_Y = 0.055       # vertical thickness of the goo wash
    MELT_T = 2.2

    # convection: warm pink rises up the side QX column; cool blue sinks
    # down the front LX column; rear exhaust holds the plain theme.
    FLOWS = {"side": -1, "front": +1}      # -1 rises, +1 sinks

    def __init__(self):
        super().__init__()
        self.blobs = []

    def _spawn(self):
        col_name = random.choice(tuple(self.FLOWS))
        d = self.FLOWS[col_name]
        chans = COLUMNS[col_name]
        top_y, bot_y = FANS[chans[0]][3], FANS[chans[-1]][3]
        return {
            "x": FANS[chans[0]][2], "dir": d,
            "y": (bot_y + 0.10) if d < 0 else (top_y - 0.10),
            "end_y": top_y if d < 0 else bot_y,
            "home": 0.94 if d < 0 else 0.03,
            "vy": 0.0, "age": 0.0, "wob": random.uniform(0, TWO_PI),
            "stall": random.random() < 0.3, "reversed": False,
            "melt": None, "seed": random.random(),
        }

    def _goo_color(self, b):
        """Rising goo is pool-pink cooling as it climbs; sinking goo is
        crown-blue warming as it falls — blended around the hue wheel so the
        goo stays candy-saturated the whole trip."""
        goo = palette(0.94) if b["dir"] < 0 else palette(0.03)
        local = palette(max(0.0, min(1.0, b["y"])))
        travel = b["y"] if b["dir"] < 0 else (1.0 - b["y"])
        mix = 0.50 + 0.50 * max(0.0, min(1.0, travel))
        return hue_lerp(local, goo, mix)

    def overlay(self, frame, t, dt):
        if random.random() < self.SPAWN * dt and len(self.blobs) < 4:
            self.blobs.append(self._spawn())

        keep = []
        for b in self.blobs:
            b["age"] += dt
            wobble = 0.014 * math.sin(t * 0.9 + b["wob"])

            # -- movement & state transitions (before any painting, so a
            #    transition never leaves a one-frame gap) ------------------
            if b["melt"] is None:
                if b["stall"] and not b["reversed"] and abs(b["y"] - 0.5) < 0.03:
                    b["reversed"] = True
                    b["vy"] *= 0.4                     # soft brake, no snap
                d = -b["dir"] if b["reversed"] else b["dir"]
                b["vy"] += (d * self.SPEED - b["vy"]) * min(1.0, 1.2 * dt)
                b["y"] += b["vy"] * dt
                if b["reversed"]:
                    if (b["y"] - b["home"]) * d > -0.005:
                        continue                       # home (or past it after a slow frame)
                elif (b["y"] <= b["end_y"]) if d < 0 else (b["y"] >= b["end_y"]):
                    b["melt"] = 0.0
                    b["melt_col"] = self._goo_color(b)  # melt from arrival hue

            # -- render ----------------------------------------------------
            if b["melt"] is not None:
                # melting into the destination fan: bleed, widen, fade
                b["melt"] += dt
                p = b["melt"] / self.MELT_T
                if p >= 1.0:
                    continue
                fan_col = palette(theme_t_for_y(b["x"], b["end_y"]))
                col = hue_lerp(b["melt_col"], fan_col, smoothstep(p))
                sig = self.SIGMA_Y * (1.0 + 1.6 * p)
                self.glow_point(frame, b["x"], b["end_y"], sig, col,
                                gain=1.35 * (1 - p) ** 1.3, only_x=b["x"],
                                occlude=0.7 * (1 - p))
                if 0.25 < p < 0.5 and random.random() < 2.5 * dt:
                    near = nearest_fan(b["x"], b["end_y"])
                    self.twinkles.burst(
                        FAN_INNER[near],
                        palette(0.9 if b["dir"] < 0 else 0.06), n=2,
                        max_delay=0.1)
                keep.append(b)
                continue

            env = smoothstep(b["age"] / 0.9)           # gentle birth
            if b["reversed"]:
                env *= smoothstep(abs(b["y"] - b["home"]) / 0.10)
            keep.append(b)

            col = self._goo_color(b)
            sig = self.SIGMA_Y * (1.0 + 0.12 * math.sin(t * 1.7 + b["seed"] * 9))
            self.glow_point(frame, b["x"] + wobble, b["y"], sig, col,
                            gain=1.35 * env, only_x=b["x"], body=1.5,
                            occlude=0.7 * env)
        self.blobs = keep


class Beads(ThemeOverlay):
    """The standing look. LX front column: pure theme (breathing). Side QX
    column: full drip cycle: a bead FORMS at the bottom rim (swell,
    tremble, surface-tension snap), FALLS through the fan gap as a real
    accelerating case-space glow with a stretch tail, SPLASHES on the next
    fan's top rim (widening crown + disc absorb), then splits into twin
    rivulets that RUN down both sides and merge into the next forming bead.
    Every phase hands its brightness to the next — no dead time.
    Rear exhaust: full theme compressed on the fan, with a 360-degree
    cyclone on the outer rings — the whole palette as a spinning wheel,
    teal and pink poles opposite, a bright crest at the teal pole
    (cyclone()), showcasing the exhaust airflow.

    Cold-intake row = THE AURORA: one cold cyan ribbon snaking through all
    three fans as a single object over the bright deep-palette base, with
    a violet under-fold. Stateless by design — two incommensurate
    traveling sines, so it never loops and can't pop; it touches nothing
    else and nothing else touches it.
    Floor LX-Rs = NEWTON'S CRADLE: one bead of light swings down the front
    fan's outward rim, the momentum crosses, and the bead ejects up the far
    side of the PSU fan, pauses at apex, falls back. Impacts pulse the disc.

    Drawn on top of the look above (each its own method and constants, with
    a switch below): the side column drips on the
    desk's 3.6 s clock, its last splash landing as the mouse's bead starts to
    swell (DRIP_CLOCK); its bead keeps a candy colour of its own, quivers and
    glints as it lets go (DRIP_CANDY); each impact flicks glossy droplets round
    the rim (SPRAY, and two small ones at the cradle's, CRADLE_FLICKS); a drop
    of a pink slot runs out along the aurora (SURGE); now and then a pink
    bead whips round the exhaust (GUST); the deck keys are candy tiles the
    desk's drip comes down (CANDY_KEYS); and the mouse and rings have no
    small pops (POLISH)."""

    SPAWN = 0.22
    FORM_T = 1.1                  # bead swells at the bottom rim
    FALL_T = 0.28                 # gravity drop through the fan gap
    SPLASH_T = 0.18               # impact crown on the next fan's top
    RUN_T = 0.75                  # twin rivulets race down both sides

    # The parts drawn on top: set one False and that part is gone, the rest
    # as it is; all False is the look without them, light for light.
    DRIP_CLOCK = True             # the side column drips on the desk's clock
    DRIP_CANDY = True             # its bead: own colour, quiver, glint at the snap
    SPRAY = True                  # droplets flick round the rim from each impact
    CRADLE_FLICKS = True          # two small flicks at each of the cradle's impacts
    SURGE = True                  # a pink slot's drop runs out along the aurora
    GUST = True                   # a pink bead whipped round the exhaust
    CANDY_KEYS = True             # the deck keys: candy tiles the drip comes down
    POLISH = True                 # no small pops on the mouse and the rings

    ROW_CHS = (2, 4, 6)           # the aurora spans the cold-intake row
    AUR_Y = 0.96                  # ribbon rest height (row centerline)
    AUR_SIG = 0.030               # ribbon thickness

    CRADLE_T = {5: 0.80, 3: 0.91}           # floor fans' palette hues
    # (phase, channel, duration): swing down / eject up / apex hold, mirrored
    CRADLE = [("down", 5, 0.85), ("up", 3, 0.85), ("hold", 3, 0.35),
              ("down", 3, 0.85), ("up", 5, 0.85), ("hold", 5, 0.35)]

    def __init__(self):
        super().__init__()
        self.drops = []
        self.pulses = []            # [channel, color, age]
        self.row_leds = [l for ch in self.ROW_CHS for l in FAN_LEDS[ch]]
        # per LED, what _aurora needs that never changes: (index, 9x, 15x, y, outer)
        self.aur_leds = [(l.i, 9.0 * l.x, 15.0 * l.x, l.y, l.outer) for l in self.row_leds]
        self.aur_main = palette(0.16)   # the aurora is cold light
        self.aur_echo = palette(0.55)   # violet under-fold
        self.cr_i = 0
        self.cr_age = 0.0
        self.cr_rem = None          # [ch, color, age] decaying impact remnant
        # the stand: per band LED (index, angle in turns, 4 pi x angle, turns
        # from the back either way round, s into RUN when a rivulet gets there)
        self.stand_leds = []
        for led in st100.BAND:
            a = st100.ANGLE[led]
            d = min(a, 1.0 - a)
            self.stand_leds.append((led, a, 2 * TWO_PI * a, d,
                                    self.RUN_T * math.acos(1.0 - 4.0 * d) / math.pi))
        self.stand_rng = random.Random()    # own stream: the fans' draws stay as they were
        self.stand_glints = []              # [LED, delay, life, age, color]
        self.stand_met = None               # the drip whose crown last glittered
        # the parts drawn on top (their streams last, so every stream before
        # them, and the fans' module-level draws, stay as they are)
        side = COLUMNS["side"]              # the drop's colour on each side fan
        self.drip_local = {ch: (palette(theme_t_for_y(FANS[ch][2], FANS[ch][3])),
                                palette(max(0.0, theme_t_for_y(FANS[ch][2], FANS[ch][3])
                                            - self.CANDY_LEAD))) for ch in side}
        self.next_drip = None               # t of the next slot on the desk's clock
        self.drip_rested = False            # the last slot rested
        self.sprays = []                    # [fan, from, v0, age, color, level, life, gain]
        self.surges = []                    # [age, color]
        self.gust = None                    # t the gust blowing now set off
        self.next_gust = None
        self.candy = self.Candy()
        self.keys = KeyPainter()
        self.deck_n = None                  # the drip the deck keys show
        self.deck_col = 1
        self.ring_press = [None, None]      # each knob: s since its press, as last seen
        self.ring_bead = [None, None]       # and the bead colour it pressed into
        self.drip_rng = random.Random()
        self.spray_rng = random.Random()
        self.gust_rng = random.Random()
        self.deck_rng = random.Random()
        self.flick_rng = random.Random()

    # -- side-column drip ------------------------------------------------
    def _spawn_down(self):
        chain = COLUMNS["side"]
        return {"chain": chain, "i": 0, "phase": "form", "age": 0.0,
                "color": palette(theme_t_for_y(FANS[chain[0]][2],
                                               FANS[chain[0]][3] - 0.11)),
                "born": True}

    def _bead(self, frame, ch, theta, color, gain, sigma=0.26, wmul=1.0):
        theta %= TWO_PI
        for led in FAN_OUTER[ch]:
            d = ang_dist(led.angle, theta)
            w = math.exp(-d * d / (2 * sigma ** 2))
            self.paint(frame, led, w * wmul, color, gain=gain, occlude=0.75)

    def _disc_pulse(self, frame, ch, color, age):
        env = math.exp(-age / 0.28) * 0.5 * min(1.0, age / 0.06 + 0.2)
        if env < 0.02:
            return False
        for led in FAN_INNER[ch]:
            self.paint(frame, led, env, color, gain=1.0, occlude=0.5)
        return True

    # -- side column: one drip clock with the desk (DRIP_CLOCK) ----------------
    # A bead is born on the top side fan so that its splash on the bottom one
    # lands on a slot of the desk's clock (MOUSE_DRIP), just as the mouse's bead
    # and the deck's start to swell: the drip carries on from the case to the
    # desk, and the column always has a drop forming, falling or splashing.
    # Its own stream rests about one slot in five, never two running, so the
    # case is no metronome; the desk drips on. The drop itself is unchanged.
    DRIP_LEAD = 2 * FORM_T + 2 * FALL_T + SPLASH_T + RUN_T     # 3.69 s: born -> last splash
    DRIP_REST = 0.25              # a slot rests after one that dripped (1 in 5 overall)

    def _drip_clock(self, t, dt):
        period, lead = self.MOUSE_DRIP, self.DRIP_LEAD
        if self.next_drip is None:
            self.next_drip = math.ceil((t + lead) / period) * period - lead
        if t < self.next_drip:
            return
        rest = not self.drip_rested and self.drip_rng.random() < self.DRIP_REST
        self.drip_rested = rest
        if not rest and len(self.drops) < 2:
            d = self._spawn_down()
            d["age"] = t - self.next_drip - dt      # on the clock, not on the frame
            self.drops.append(d)
        self.next_drip += period
        if t >= self.next_drip:                     # a stall: back on the clock, no burst
            self.next_drip = math.ceil((t + lead) / period) * period - lead

    # -- side column: a candy bead that quivers and glints (DRIP_CANDY) ---------
    # The drop relaxes toward a colour CANDY_LEAD further up the fade than its
    # fan's middle (colour still follows height), so on the blue and pink fans
    # it does not melt into the fan. Before it lets go it quivers along the
    # rim at 9 Hz, growing from p 0.75 and back to rest at the snap (the
    # stand's and mouse's quiver; on a fan the bead is at the 255 limit, so it
    # shows by moving, not by brightness), and glints toward white from p 0.86;
    # the glint leaves with the bead the fall hands over.
    CANDY_LEAD = 0.10             # palette positions up the fade
    CANDY_QUIVER = 0.18           # rad at its widest, a third of the LED spacing (0.1 hardly shows)
    CANDY_GLINT = 0.28            # toward white at the snap (never over 0.3)

    def _candy_form(self, p, age, color):
        """The forming bead's offset along the rim (rad) and its colour."""
        quiver = 0.0
        if p > 0.75:
            quiver = self.CANDY_QUIVER * 4.0 * (p - 0.75) * math.sin(TWO_PI * 9.0 * (age - self.FORM_T))
        if p > 0.86:
            color = toward(color, (255.0, 255.0, 255.0), self.CANDY_GLINT * smoothstep((p - 0.86) / 0.14))
        return quiver, color

    # -- side column: splash spray (SPRAY, CRADLE_FLICKS) -----------------------
    # Each impact on the middle and bottom side fans flicks three glossy
    # droplets out of the crown round the rim, both ways, slowed by drag and
    # gone within SPRAY_LIFE. ring_comet blurs each by its own speed, so at
    # 36 fps it smears instead of skipping LEDs. At each of the cradle's
    # impacts two smaller ones flick up both sides of the floor fan.
    SPRAY_V = (13.0, 19.0)        # rad/s off the impact: 1.3-1.9 rad out at the end
    SPRAY_DRAG = 0.10             # s
    SPRAY_LIFE = 0.24             # s
    SPRAY_GLOSS = 0.22            # toward white (never over 0.25)
    SPRAY_GAIN = 1.8              # (never over 2)
    SPRAY_WIDTH = 0.22            # rad (under 0.2 it flickers between LEDs)
    SPRAY_TAIL = 0.25             # rad
    FLICK_V = (9.0, 12.0)         # the cradle's: rad/s
    FLICK_LIFE = 0.20
    FLICK_GAIN = 1.4

    def _spray(self, ch, color):
        rng, gloss = self.spray_rng, toward(color, (255.0, 255.0, 255.0), self.SPRAY_GLOSS)
        for s in (-1.0, 1.0, rng.choice((-1.0, 1.0))):
            self.sprays.append([ch, 0.0, s * rng.uniform(*self.SPRAY_V), 0.0, gloss,
                                rng.uniform(0.85, 1.0), self.SPRAY_LIFE, self.SPRAY_GAIN])

    def _flick(self, ch, color):
        rng, gloss = self.flick_rng, toward(color, (255.0, 255.0, 255.0), 0.18)
        for s in (-1.0, 1.0):
            self.sprays.append([ch, math.pi, s * rng.uniform(*self.FLICK_V), 0.0, gloss,
                                rng.uniform(0.7, 0.85), self.FLICK_LIFE, self.FLICK_GAIN])

    def _sprays(self, frame, dt):
        keep, exp, drag = [], math.exp, self.SPRAY_DRAG
        for sp in self.sprays:
            sp[3] += dt
            ch, start, v0, age, color, level, life, gain = sp
            if age >= life:
                continue
            keep.append(sp)
            slow = exp(-age / drag)
            env = smoothstep(age / 0.03) * (1.0 - age / life) ** 1.5 * level
            ring_comet(self, frame, ch, start + v0 * drag * (1.0 - slow), color, gain=gain,
                       width=self.SPRAY_WIDTH, tail=self.SPRAY_TAIL, speed=v0 * slow, dt=dt,
                       occlude=0.7, wmul=env)
        self.sprays = keep

    # -- rear exhaust: a gust (GUST) ---------------------------------------------
    # Every GUST_GAP s at random a glossy pink bead leaves the cyclone's teal
    # crest, whips once right round the wheel ahead of it (up to three times
    # the cyclone's speed, its tail stretching as it speeds up) and catches the
    # crest up from behind, slowing, and melts back in. cyclone() is untouched:
    # the bead is painted over it. It mixes by hue (Candy), so pink over teal
    # goes through the fade's blue and violet, never through lavender or white.
    GUST_GAP = (8.0, 16.0)        # s from one gust to the next, at random
    GUST_T = 1.5                  # s from leaving the crest to melting back in
    GUST_BEAD = toward(palette(1.0), (255.0, 255.0, 255.0), 0.12)     # never teal: the crest is
    GUST_GAIN = 1.3
    GUST_WIDTH = 0.36             # rad (at 36 fps it moves 0.26 rad a frame at its fastest)
    GUST_TAIL = (0.15, 0.60)      # rad: its tail at the crest and at full speed

    def _gust(self, frame, t, dt):
        if self.next_gust is None:
            self.next_gust = t + self.gust_rng.uniform(*self.GUST_GAP)
        if self.gust is None:
            if t < self.next_gust:
                return
            self.gust = self.next_gust
            self.next_gust += self.gust_rng.uniform(*self.GUST_GAP)
        q = (t - self.gust) / self.GUST_T
        if q >= 1.0:
            self.gust = None
            return
        ahead = 6.0 * q * (1.0 - q)                 # smoothstep's slope: 0 at both ends, 1.5 midway
        crest = t * CYCLONE_RPS * TWO_PI            # cyclone()'s head
        lo, hi = self.GUST_TAIL
        ring_comet(self.candy, frame, 1, crest + TWO_PI * smoothstep(q), self.GUST_BEAD,
                   gain=self.GUST_GAIN, width=self.GUST_WIDTH, tail=lo + (hi - lo) * ahead / 1.5,
                   speed=TWO_PI * (CYCLONE_RPS + ahead / self.GUST_T), dt=dt, occlude=1.0,
                   wmul=smoothstep(q / 0.12) * smoothstep((1.0 - q) / 0.2))

    class Candy:
        """paint() for a bead far round the fade from what it covers: it mixes by
        hue straight along the fade (teal 0.41, cyan, royal, violet, pink 0.90),
        never round the wheel's short way through orange, and keeps the
        saturation, so a pink bead fading in over teal is blue then violet, not
        Painter.paint's lavender (teal plus pink). Where it covers fully it is
        all bead: occlusion 1. A mix by hue moves the colour more for a little
        weight than an add does, so it starts from 0.001, not paint's 0.02."""

        def paint(self, frame, led, w, color, gain=1.0, occlude=1.0):
            if w < 0.001:
                return
            x = w if w < 1.0 else 1.0
            r, g, b = frame.buf[led.i]
            h1, s1, v1 = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            h2, s2, v2 = colorsys.rgb_to_hsv(color[0] * gain / 255.0, color[1] * gain / 255.0,
                                             color[2] * gain / 255.0)
            if h1 < 0.25:               # reds past the pink end stay past it
                h1 += 1.0
            if h2 < 0.25:
                h2 += 1.0
            r, g, b = colorsys.hsv_to_rgb((h1 + (h2 - h1) * x) % 1.0, s1 + (s2 - s1) * x,
                                          v1 + (v2 - v1) * x)
            frame.buf[led.i] = (r * 255.0, g * 255.0, b * 255.0)

    # -- cold-intake row: the aurora ------------------------------------------
    # One cold ribbon of light snaking through all three fans, over the
    # bright deep-palette base. Stateless: the centerline is two traveling
    # sines with incommensurate frequencies (never loops, never phase-locks)
    # and every frame is a pure function of (x, y, t) — per-frame change is
    # bounded by the time derivative, so pops are impossible by construction.

    def _aurora(self, frame, t):
        # The two paints are Painter.paint written out (same arithmetic, same
        # order, so the same colors): ~100 LEDs x 2 calls a frame.
        buf, sin, exp = frame.buf, math.sin, math.exp
        wx, wy = 0.9 * t, 0.6 * t
        y0, d_main, d_echo = self.AUR_Y, 2 * self.AUR_SIG ** 2, 2 * 0.02 ** 2
        mr, mg, mb = self.aur_main
        er, eg, eb = self.aur_echo
        for i, x9, x15, y, outer in self.aur_leds:
            yr = y0 + 0.045 * sin(x9 - wx) + 0.025 * sin(x15 + wy)
            w = exp(-(y - yr) ** 2 / d_main)
            if not outer:
                w = min(1.0, w * 1.35)
            if not w < 0.02:                         # paint(main, gain=1.5, occlude=0.6)
                r, g, b = buf[i]
                k = 1.0 - 0.6 * (w if w < 1.0 else 1.0)
                ar, ag, ab = mr * w * 1.5, mg * w * 1.5, mb * w * 1.5
                m = ar if ar > ag else ag
                if ab > m:
                    m = ab
                if m > 255.0:
                    ar = ar * 255.0 / m
                    ag = ag * 255.0 / m
                    ab = ab * 255.0 / m
                buf[i] = (r * k + ar, g * k + ag, b * k + ab)
            w2 = exp(-(y - yr + 0.035) ** 2 / d_echo) * 0.6
            if not w2 < 0.02:                        # paint(echo, gain=1.2, occlude=0.3)
                r, g, b = buf[i]
                k = 1.0 - 0.3 * (w2 if w2 < 1.0 else 1.0)
                ar, ag, ab = er * w2 * 1.2, eg * w2 * 1.2, eb * w2 * 1.2
                m = ar if ar > ag else ag
                if ab > m:
                    m = ab
                if m > 255.0:
                    ar = ar * 255.0 / m
                    ag = ag * 255.0 / m
                    ab = ab * 255.0 / m
                buf[i] = (r * k + ar, g * k + ag, b * k + ab)

    # -- cold-intake row: a pink drop runs out along the aurora (SURGE) ---------
    # As a drop soaks into the bottom side fan on a slot whose desk bead is
    # pink (every other one), a bead of its colour runs out along the ribbon
    # both ways, toward the front and the rear cold fans, and dissolves within
    # SURGE_LIFE. The drop is royal blue by then, close to the ribbon's cyan,
    # so as it runs it turns along the fade (violet, not grey) to the desk's
    # pink, the bead the mouse is swelling into. It rides the ribbon's own
    # line, a little fuller than it, painted over it: _aurora is untouched.
    SURGE_X = FANS[13][2]         # the side column, where the drop lands
    SURGE_V = 0.9                 # case units a second, each way
    SURGE_SIG = 0.05              # case units along the row
    SURGE_THICK = 0.04            # case units across (the ribbon is AUR_SIG)
    SURGE_LIFE = 0.7              # s
    SURGE_PINK = 1.0              # how far it turns to the desk's pink (0: the drop's colour)
    SURGE_TURN = 0.4              # s to turn
    SURGE_GLOSS = 0.15            # toward white
    SURGE_GAIN = 2.0

    def _surge(self, t, color):
        if int(t // self.MOUSE_DRIP) % 2 == 1:     # MOUSE_BEADS[1]: pink
            self.surges.append([0.0, color])

    def _surges(self, frame, t, dt):
        sin, exp = math.sin, math.exp
        wx, wy = 0.9 * t, 0.6 * t                   # _aurora's ribbon
        y0, d_main = self.AUR_Y, 2 * self.SURGE_THICK ** 2
        spread = math.hypot(self.SURGE_SIG, 0.29 * self.SURGE_V * dt)   # blurred by its motion,
        peak, s2 = self.SURGE_SIG / spread, 2 * spread * spread          # keeping its light
        keep = []
        for sg in self.surges:
            sg[0] += dt
            age, drop = sg
            if age >= self.SURGE_LIFE:
                continue
            keep.append(sg)
            color = hue_lerp(drop, self.MOUSE_BEADS[1], self.SURGE_PINK * smoothstep(age / self.SURGE_TURN))
            color = toward(color, (255.0, 255.0, 255.0), self.SURGE_GLOSS)
            env = smoothstep(age / 0.08) * (1.0 - age / self.SURGE_LIFE) ** 1.3 * peak
            xa, xb = self.SURGE_X - self.SURGE_V * age, self.SURGE_X + self.SURGE_V * age
            for led in self.row_leds:
                x, y = led.x, led.y
                along = max(exp(-(x - xa) ** 2 / s2), exp(-(x - xb) ** 2 / s2))
                if along < 0.01:
                    continue
                yr = y0 + 0.045 * sin(9.0 * x - wx) + 0.025 * sin(15.0 * x + wy)
                w = exp(-(y - yr) ** 2 / d_main)
                if not led.outer:
                    w = min(1.0, w * 1.35)
                self.paint(frame, led, w * along * env, color, gain=self.SURGE_GAIN, occlude=0.85)
        self.surges = keep

    # -- floor LX-Rs: newton's cradle -----------------------------------------
    def _cradle(self, frame, dt):
        self.cr_age += dt
        name, ch, dur = self.CRADLE[self.cr_i]
        if self.cr_age >= dur:
            if name == "down":                 # impact at the bottom rim
                col = palette(self.CRADLE_T[ch])
                self.pulses.append([ch, col, 0.0])
                self.cr_rem = [ch, col, 0.0]   # ball stops; light lingers
                if self.CRADLE_FLICKS:
                    self._flick(ch, col)
            self.cr_age -= dur
            self.cr_i = (self.cr_i + 1) % len(self.CRADLE)
            name, ch, dur = self.CRADLE[self.cr_i]

        if self.cr_rem is not None:
            self.cr_rem[2] += dt
            rp = self.cr_rem[2] / 0.18
            if rp >= 1.0:
                self.cr_rem = None
            else:                              # fade footprint WITH the glow,
                self._bead(frame, self.cr_rem[0], math.pi, self.cr_rem[1],
                           gain=2.2, sigma=0.30,
                           wmul=(1.0 - rp) ** 1.6)   # or the base pops back

        p = min(1.0, self.cr_age / dur)
        col = palette(self.CRADLE_T[ch])
        side = -1 if ch == 5 else 1            # ch5 rides the front half-rim
        wmul = 1.0
        if name == "down":                     # pendulum accelerating
            e = 1.0 - math.cos(p * math.pi / 2)
            theta = side * e * math.pi
            gain = 1.5 + 0.7 * min(1.0, self.cr_age / 0.15)
        elif name == "up":                     # ejected, decelerating
            e = math.sin(p * math.pi / 2)
            theta = side * (1.0 - e) * math.pi
            gain = 2.2
            wmul = min(1.0, self.cr_age / 0.20)   # materialize, don't pop
        else:                                  # apex hold: parked at the top
            theta = 0.0
            gain = 2.2 - 0.7 * min(1.0, self.cr_age / 0.15)
        self._bead(frame, ch, theta, col, gain=gain, sigma=0.30, wmul=wmul)

    # -- lifecycle -----------------------------------------------------------
    def overlay(self, frame, t, dt):
        cyclone(self, frame, t)
        if self.GUST:
            self._gust(frame, t, dt)
        self._aurora(frame, t)
        self._cradle(frame, dt)

        if self.DRIP_CLOCK:
            self._drip_clock(t, dt)
        elif random.random() < self.SPAWN * dt and len(self.drops) < 2:
            self.drops.append(self._spawn_down())

        keep = []
        for d in self.drops:
            d["age"] += dt
            ch = d["chain"][d["i"]]
            last = d["i"] >= len(d["chain"]) - 1
            local = self.drip_local[ch][1 if self.DRIP_CANDY else 0]
            # hue relaxes toward the local fan color (~0.4s time constant) —
            # snapping it at fan handoff reads as a one-frame color pop
            d["color"] = hue_lerp(d["color"], local, min(0.5, dt * 2.5))
            col = d["color"]

            if d["phase"] == "form":
                # bead swells at the bottom rim, trembles, pinches off.
                # base gain 1.4 = what the merged rivulets hand over.
                p = min(1.0, d["age"] / self.FORM_T)
                swell = smoothstep(p)
                tremble = 0.018 * math.sin(t * 23) * p
                bead = col
                if self.DRIP_CANDY:
                    tremble, bead = self._candy_form(p, d["age"], col)
                gain = 1.4 + 1.4 * swell
                if p > 0.86:                    # surface-tension snap
                    gain += 2.5 * (p - 0.86)
                wm = 1.0                        # birth: footprint AND glow
                if d.get("born"):               # grow together, else the
                    wm = min(1.0, d["age"] / 0.35)   # occlusion pops a hole
                else:                           # merge: the two rivulets
                    cf = smoothstep(d["age"] / 0.12)   # fade into the bead,
                    wm = cf                            # they don't switch
                    if cf < 1.0:
                        for s in (-1, 1):
                            self._bead(frame, ch, s * math.pi, col, gain=0.7,
                                       sigma=0.24, wmul=1.0 - cf)
                self._bead(frame, ch, math.pi + tremble, bead,
                           gain=gain, sigma=0.34 - 0.10 * swell, wmul=wm)
                if d["age"] >= self.FORM_T:
                    d.update(phase="fall", age=0.0, born=False)
                keep.append(d)

            elif d["phase"] == "fall":
                # real gravity through the gap: accelerating case-space glow
                # with a stretch tail; rim LEDs hand it off naturally.
                p = min(1.0, d["age"] / self.FALL_T)
                q = p * p
                nxt = d["chain"][d["i"] + 1]
                x = FANS[ch][2]
                y0 = FANS[ch][3] + 0.11
                y1 = FANS[nxt][3] - 0.11
                y = y0 + (y1 - y0) * q
                # angular bead -> spatial glow is a primitive handoff: the
                # glow reaches rim LEDs the bead never covered, so crossfade
                # (the neck clinging to the rim) instead of switching.
                cf = smoothstep(d["age"] / 0.12)
                self.glow_point(frame, x, y, 0.035, col, gain=2.4, only_x=x,
                                wmul=cf)
                q_tail = min(1.0, max(0.0, (p - 0.14) / 0.86)) ** 2
                self.glow_point(frame, x, y0 + (y1 - y0) * q_tail, 0.035,
                                col, gain=1.1, only_x=x, wmul=cf)
                if cf < 1.0:                    # hand over what form ended on
                    bead = col
                    if self.DRIP_CANDY:         # its glint leaving with it
                        bead = toward(col, (255.0, 255.0, 255.0), self.CANDY_GLINT * (1.0 - cf))
                    self._bead(frame, ch, math.pi, bead, gain=3.15,
                               sigma=0.24, wmul=1.0 - cf)
                if d["age"] >= self.FALL_T:
                    d["i"] += 1
                    d.update(phase="splash", age=0.0)
                    self.pulses.append([nxt, col, 0.0])
                    if self.SPRAY:
                        self._spray(nxt, col)
                keep.append(d)

            elif d["phase"] == "splash":
                # impact crown at the top rim: bright, widening, decaying;
                # the arrival glow soaks away instead of vanishing
                p = min(1.0, d["age"] / self.SPLASH_T)
                fade = 1.0 - p
                # the fall arrives as head + tail — two paints, and the
                # hue-preserving cap is per paint — so the crown has to soak
                # away in the SAME two pieces, not as one gain-3.5 glow
                for g in (2.4, 1.1):
                    self.glow_point(frame, FANS[ch][2], FANS[ch][3] - 0.11,
                                    0.035, col, gain=g * fade,
                                    only_x=FANS[ch][2], wmul=fade)
                self._bead(frame, ch, 0.0, col,
                           gain=3.0 * (1 - 0.5 * p), sigma=0.28 + 0.30 * p)
                if d["age"] >= self.SPLASH_T:
                    if last:
                        self.twinkles.burst(FAN_INNER[ch], col, n=3,
                                            max_delay=0.2)
                        if self.SURGE:
                            self._surge(t, col)
                    d.update(phase="run_out" if last else "run", age=0.0)
                keep.append(d)

            elif d["phase"] == "run":
                # the drop splits: twin rivulets race down both sides
                # (slow-fast-slow = max speed at the equator) and merge at
                # the bottom into the next forming bead.
                p = min(1.0, d["age"] / self.RUN_T)
                e = 0.5 - 0.5 * math.cos(math.pi * p)
                theta = e * math.pi
                cf = smoothstep(d["age"] / 0.12)
                for s in (-1, 1):
                    self._bead(frame, ch, s * theta, col,
                               gain=1.5 - 0.8 * e, sigma=0.24, wmul=cf)
                if cf < 1.0:                    # the crown was 0.58 wide;
                    self._bead(frame, ch, 0.0, col, gain=1.5,   # let it
                               sigma=0.58, wmul=1.0 - cf)       # narrow in
                if d["age"] >= self.RUN_T:
                    d.update(phase="form", age=0.0)
                keep.append(d)

            else:  # run_out: on the last fan the rivulets soak into the disc
                p = min(1.0, d["age"] / self.RUN_T)
                e = 0.5 - 0.5 * math.cos(math.pi * p)
                theta = e * 0.8 * math.pi
                fade = (1.0 - p) ** 1.2
                for s in (-1, 1):
                    self._bead(frame, ch, s * theta, col,
                               gain=1.5 * fade, sigma=0.24, wmul=fade)
                if d["age"] >= self.RUN_T:
                    continue
                keep.append(d)
        self.drops = keep
        if self.sprays:
            self._sprays(frame, dt)
        if self.surges:
            self._surges(frame, t, dt)

        alive = []
        for pl in self.pulses:
            pl[2] += dt
            if self._disc_pulse(frame, pl[0], pl[1], pl[2]):
                alive.append(pl)
        self.pulses = alive

    # -- the mouse: one bead at a time ---------------------------------------
    # The theme fade from the front of the mouse (cyan) to the back (pink),
    # breathing like the LX front column. A bead swells on the wheel with the
    # side column's timing and surface-tension tremble, drops through the
    # logo with a stretch tail, splashes on the back and soaks in. Beads
    # alternate between the two ends of the scheme, like the cyclone's comets.
    MOUSE_T = (0.10, 0.30, 0.62, 0.93)      # palette positions, front -> back
    MOUSE_DRIP = 3.6                        # s from one bead to the next
    MOUSE_BEADS = (palette(0.06), palette(1.0))     # teal, pink

    def render_mouse(self, frame, t, dt):
        m = frame.mouse
        breath = 0.80 + 0.20 * math.sin(TWO_PI * t / 6.5)
        for i, pos in enumerate(self.MOUSE_T):
            r, g, b = palette(pos + 0.04 * math.sin(0.6 * t + 1.3 * i))
            m[i] = (r * breath, g * breath, b * breath)
        n, a = divmod(t, self.MOUSE_DRIP)
        bead = self.MOUSE_BEADS[int(n) % 2]
        gloss = toward(bead, (255, 255, 255), 0.18)
        fell = self.FORM_T + self.FALL_T
        if a < self.FORM_T:                         # swells on the wheel, trembles, lets go
            p = a / self.FORM_T
            if self.POLISH:                         # the stand's quiver, still at the snap,
                w = smoothstep(p) * (0.9 + 0.1 * smoothstep((p - 0.86) / 0.14))   # and full as
                if p > 0.75:                                                     # the fall starts
                    w *= 1.0 + 0.5 * (p - 0.75) * math.sin(TWO_PI * 9.0 * (a - self.FORM_T))
                m[SCROLL] = toward(m[SCROLL], gloss, w)
            else:
                w = smoothstep(p) * (1.0 + (0.12 * math.sin(TWO_PI * 9.0 * a) if p > 0.75 else 0.0))
                m[SCROLL] = toward(m[SCROLL], gloss, 0.9 * w)
        elif a < fell:                              # falls wheel -> logo -> back, accelerating
            p = (a - self.FORM_T) / self.FALL_T
            x = SCROLL + (REAR - SCROLL) * p * p
            for i in (SCROLL, LOGO, REAR):
                head = 1.0 - abs(i - x)
                tail = 0.55 * (1.0 - abs(i - x + 0.8)) if i < x else 0.0
                m[i] = toward(m[i], gloss, max(head, tail))
        elif a < fell + self.SPLASH_T:              # the crown on the back, a little spray
            p = (a - fell) / self.SPLASH_T
            if self.POLISH:                         # from the falling bead's gloss, not a step
                m[REAR] = toward(bead, (255, 255, 255), 0.18 * (1.0 - p) + 0.17 * math.sin(math.pi * p))
            else:
                m[REAR] = toward(bead, (255, 255, 255), 0.35 * (1.0 - p))
            m[LOGO] = toward(m[LOGO], bead, 0.35 * (1.0 - p))
        elif a < fell + self.SPLASH_T + self.RUN_T:     # soaks into the back
            p = (a - fell - self.SPLASH_T) / self.RUN_T
            m[REAR] = toward(m[REAR], bead, (1.0 - p) ** 1.2)

    # -- the headset stand: the drip machine in miniature ---------------------
    # The band round the foot is the exhaust's cyclone slowed right down: the
    # theme fade wrapped round it, a soft crest at its cyan end, turning once
    # every 14 s under a faint ripple running the other way. Half a drip after
    # each mouse bead, a bead of the same colour swells on the logo with the
    # side column's timing and tremble, lets go, runs down the post and
    # splashes on the back of the band; twin rivulets race round both sides
    # (slow-fast-slow, like the side column's RUN) leaving a wet trail, meet
    # at the front in a glittering crown and soak in. The logo holds the next
    # bead's syrup: the drop drains it to the deep blue middle of the fade and
    # it refills with the other colour.
    STAND_TURN = 0.07                       # band turns a second
    STAND_LAG = MOUSE_DRIP / 2              # the stand answers the mouse
    STAND_POS = (0.06, 1.0)                 # MOUSE_BEADS' palette positions
    STAND_SIGMA = 0.055                     # rivulet width, turns (LEDs 0.125 apart)
    STAND_WAKE = 0.28                       # s: the wet trail soaks back in
    STAND_SPRAY = (st100.LEFT, st100.FRONT_LEFT, st100.FRONT, st100.FRONT_RIGHT, st100.RIGHT)

    def render_stand(self, frame, t, dt):
        st, cos, white = frame.stand, math.cos, (255.0, 255.0, 255.0)
        head, ripple = self.STAND_TURN * t, 1.3 * t
        for led, ang, ang4, _, _ in self.stand_leds:        # the slow cyclone
            rel = (ang - head) % 1.0
            r, g, b = palette(0.18 + 0.72 * (1.0 - abs(2.0 * rel - 1.0)))
            k = 0.72 + 0.20 * cos(TWO_PI * rel) + 0.075 * cos(ang4 + ripple)   # peaks under 1
            st[led] = (r * k, g * k, b * k)
        n, a = divmod(t - self.STAND_LAG, self.MOUSE_DRIP)
        n = int(n)
        bead = self.MOUSE_BEADS[n % 2]
        form, fell = self.FORM_T, self.FORM_T + self.FALL_T
        pos = self.STAND_POS[n % 2]                 # the logo: this bead's syrup,
        if a < form:
            e = 0.0
        elif a < fell:                              # drained by the drop,
            e = smoothstep((a - form) / self.FALL_T)
        else:                                       # refilling with the next one's
            e = 1.0 - smoothstep((a - fell) / 1.1)
            pos = self.STAND_POS[1 - n % 2]
        r, g, b = palette(pos + (0.5 - pos) * e)
        k = (0.74 - 0.16 * e) * (0.90 + 0.10 * math.sin(TWO_PI * t / 6.5))
        logo = (r * k, g * k, b * k)
        if a < form:                                # swells, trembles, snaps
            p = a / form
            w = smoothstep(p)
            if p > 0.75:
                w *= 1.0 + 0.5 * (p - 0.75) * math.sin(TWO_PI * 9.0 * (a - form))
            logo = toward(logo, toward(bead, white, 0.18 + 0.6 * max(0.0, p - 0.86)), 0.92 * w)
        elif a < fell:                              # lets go; its light runs down the post
            x = (a - form) / self.FALL_T
            x *= x
            drop = toward(bead, white, 0.264)
            logo = toward(logo, drop, 0.92 * (1.0 - x) ** 1.5)
            st[st100.BACK] = toward(st[st100.BACK], drop, smoothstep((x - 0.35) / 0.65))
        else:
            self._stand_drip(st, a - fell, bead)
        st[st100.LOGO] = logo

        met = fell + self.SPLASH_T + self.RUN_T     # the rivulets meet: the crown glitters
        if met <= a < met + self.SPLASH_T and self.stand_met != n:
            self.stand_met, rng = n, self.stand_rng
            tint = toward(bead, white, 0.3)
            for led in rng.sample(self.STAND_SPRAY, 3):
                self.stand_glints.append([led, rng.uniform(0.05, 0.4), rng.uniform(0.22, 0.5), 0.0, tint])
        if self.stand_glints:
            keep = []
            for gl in self.stand_glints:
                gl[3] += dt
                q = (gl[3] - gl[1]) / gl[2]
                if q < 1.0:
                    keep.append(gl)
                    if q > 0.0:
                        w = math.sin(math.pi * q)
                        st[gl[0]] = toward(st[gl[0]], gl[4], 0.75 * w * w)
            self.stand_glints = keep

    def _stand_drip(self, st, a, bead):
        """The band, a s after the bead hits the back: the crown, the twin
        rivulets and their wet trail, the crown where they meet, the soak."""
        exp, white = math.exp, (255.0, 255.0, 255.0)
        splash, run, wake = self.SPLASH_T, self.RUN_T, self.STAND_WAKE
        tau = a - splash                            # s into the run
        if a < splash:                              # (centre, width, gloss, weight)
            p = a / splash
            blobs = ((0.0, 0.05 + 0.07 * p, 0.35 - 0.17 * p, 1.0),)
        elif tau < run:
            cf = smoothstep(tau / 0.12)             # the crown narrows into two
            blobs = ((0.0, 0.12, 0.18, 1.0 - cf),
                     (0.25 - 0.25 * math.cos(math.pi * tau / run), self.STAND_SIGMA, 0.18, 1.0))
        elif tau < run + splash:
            p = (tau - run) / splash
            blobs = ((0.5, 0.055 + 0.065 * p, 0.18 + (0.22 - 0.30 * p) * smoothstep(6.0 * p), 1.0),)
        elif tau < 2 * run + splash:
            p = (tau - run - splash) / run
            blobs = ((0.5, 0.12, 0.10 * (1.0 - p), (1.0 - p) ** 1.2),)
        else:
            blobs = ()
        blobs = [(mid, 2.0 * s * s, toward(bead, white, gloss), w)
                 for mid, s, gloss, w in blobs if w > 0.0]
        for led, _, _, d, reach in self.stand_leds:
            c = st[led]
            if reach < tau < reach + 5.0 * wake:    # the wet trail
                c = toward(c, bead, 0.7 * exp((reach - tau) / wake))
            for mid, s2, color, w in blobs:
                c = toward(c, color, w * exp(-(d - mid) ** 2 / s2))
            st[led] = c

    # -- the mousepad: the pool the drips land in -----------------------------
    # The rim round the desk is the pool: the deep blue middle of the fade,
    # breathing with the mouse and turning slowly toward violet, the right end
    # a little further along the fade than the long edge. When the mouse's
    # bead splashes on its back, the logo beside it rings in the bead's
    # colour, the colour runs down the right end and washes round the whole
    # rim, leaving a stain that ebbs away; when the stand's bead of the same
    # colour lands half a drip later, a softer echo sloshes back from the far
    # edge. Teal and pink take turns, like the beads.
    PAD_TURN = TWO_PI / 23.0                # rad/s: the pool's slow turn
    PAD_POOL = ((mm700.EDGE, 0.44, 0.08, 0.0, 1.0),     # (light, palette position, swing,
                (mm700.RIGHT, 0.64, 0.08, 1.9, 1.0),    #  turn phase, level)
                (mm700.LOGO, 0.80, 0.07, 3.6, 0.62))
    # s into the mouse's drip: (start, light, rise, length, weight, glossy); the
    # mouse's bead lands at FORM_T + FALL_T, the stand's STAND_LAG later
    PAD_WAVES = ((1.34, mm700.LOGO, 0.20, 0.85, 0.92, True),
                 (1.58, mm700.RIGHT, 0.24, 1.15, 0.85, False),
                 (1.82, mm700.EDGE, 0.42, 2.00, 0.66, False),
                 (3.34, mm700.EDGE, 0.40, 1.50, 0.30, False),
                 (3.62, mm700.RIGHT, 0.30, 1.05, 0.26, False))
    PAD_GLOSS = tuple(toward(bead, (255, 255, 255), 0.18) for bead in MOUSE_BEADS)

    def render_pad(self, frame, t, dt):
        pad, sin = frame.pad, math.sin
        breath = 0.80 + 0.20 * sin(TWO_PI * t / 6.5)         # the mouse's breath
        turn, lap = self.PAD_TURN * t, 1.7 * t
        for led, pos, swing, phase, level in self.PAD_POOL:
            r, g, b = palette(pos + swing * sin(turn + phase))
            k = breath * level * (0.94 + 0.06 * sin(lap + 2.0 * phase))   # the surface lapping
            pad[led] = (r * k, g * k, b * k)
        n, a = divmod(t, self.MOUSE_DRIP)
        n = int(n)
        for back in (1, 0):                         # the last drip's waves under this one's
            k = (n - back) % 2
            bead, gloss = self.MOUSE_BEADS[k], self.PAD_GLOSS[k]
            x = a + back * self.MOUSE_DRIP
            for start, led, rise, length, weight, glossy in self.PAD_WAVES:
                tau = x - start
                if 0.0 < tau < length:
                    pad[led] = toward(pad[led], gloss if glossy else bead, weight * swell(tau, rise, length))

    # -- the dial rings: candy round the knobs ---------------------------------
    # Each knob's ring is the theme fade wrapped round it, like the stand's
    # cyclone: the left one turning slowly anticlockwise with its crest at the
    # cyan end, the right one clockwise as fast as the fans are set to blow,
    # its crest at the pink end; both breathe with the mouse. Turning a knob
    # rolls a glossy bead round under the finger, the colour of the mouse's
    # bead of the moment, with a syrup tail stretching out behind it the
    # faster it goes. A press splashes it: a crown under the finger splits
    # into twin rivulets that race round both sides (slow-fast-slow, like the
    # side column's) to meet opposite in a glint, and soak in.
    RING_FADE = ((0.06, 0.62), (1.0, 0.45))     # per ring: palette at the crest, at the far side
    RING_FLOW = 0.3                             # turns of the right ring per turn of the fans' whirl

    def render_rings(self, frame, t, dt, dials):
        rings, cos, exp = frame.rings, math.cos, math.exp
        breath = 0.84 + 0.16 * math.sin(TWO_PI * t / 6.5)       # the mouse's breath
        if self.POLISH:
            bead = self._ring_bead(t)
        else:
            bead = self.MOUSE_BEADS[int(t // self.MOUSE_DRIP) % 2]
        gloss = toward(bead, (255.0, 255.0, 255.0), 0.18)
        for e, dial in enumerate(dials):
            crest = -self.STAND_TURN * t if e == 0 else self.RING_FLOW * dial.whirl
            top, far = self.RING_FADE[e]
            if self.POLISH:                         # a press splashes in the bead it pressed into
                last, self.ring_press[e] = self.ring_press[e], dial.pressed
                if dial.pressed is not None and (last is None or dial.pressed < last):
                    self.ring_bead[e] = bead
                splash = self._ring_splash(dial, self.ring_bead[e] or bead)
            else:
                splash = self._ring_splash(dial, bead)
            for j, a in enumerate(RING_ANGLE):
                q = 0.5 + 0.5 * cos(TWO_PI * (a - crest))         # 1 at the crest
                r, g, b = palette(far + (top - far) * q)
                k = breath * (0.74 + 0.22 * q)
                color = (r * k, g * k, b * k)
                head, trail = dial.ride(a)
                if trail > 0.0:
                    color = toward(color, bead, 0.85 * trail)
                if head > 0.0:
                    color = toward(color, gloss, head)
                for mid, s2, tint, w in splash:
                    d = (a - mid + 0.5) % 1.0 - 0.5
                    color = toward(color, tint, w * exp(-d * d / s2))
                rings[4 * e + j] = color

    def _ring_splash(self, dial, bead):
        """A press's splash round a ring: (centre, 2 sigma squared, colour,
        weight) blobs, in turns from the top, for the time since the press."""
        tau = dial.pressed
        if tau is None:
            return ()
        splash, run = self.SPLASH_T, self.RUN_T
        if tau < splash:                                # the crown
            p = tau / splash
            blobs = ((0.0, 0.08 + 0.06 * p, 0.4 - 0.2 * p, 1.0),)
        elif tau < splash + run:                        # twin rivulets round both sides
            x = 0.25 - 0.25 * math.cos(math.pi * (tau - splash) / run)
            blobs = ((x, 0.07, 0.18, 1.0), (-x, 0.07, 0.18, 1.0))
        elif tau < 2 * splash + run:                    # they meet opposite: a glint
            p = (tau - splash - run) / splash
            blobs = ((0.5, 0.08 + 0.05 * p, 0.45 * (1.0 - p), 1.0),)
        elif tau < 2 * splash + 2 * run:                # and soak in
            p = (tau - 2 * splash - run) / run
            blobs = ((0.5, 0.14, 0.1, (1.0 - p) ** 1.2),)
        else:
            return ()
        white = (255.0, 255.0, 255.0)
        return [(dial.angle + mid, 2.0 * s * s, toward(bead, white, gl), w) for mid, s, gl, w in blobs]

    RING_TURNOVER = 0.3           # s: the rings' bead turns from one colour to the next

    def _ring_bead(self, t):
        """The mouse's bead colour of the moment for the rings (POLISH): at each
        new drip it turns over RING_TURNOVER s along the fade, through blue and
        violet, so a ring still glowing from a turn never flips in one frame."""
        n, a = divmod(t, self.MOUSE_DRIP)
        n = int(n)
        now = self.MOUSE_BEADS[n % 2]
        if a >= self.RING_TURNOVER:
            return now
        return hue_lerp(self.MOUSE_BEADS[(n - 1) % 2], now, smoothstep(a / self.RING_TURNOVER))

    # -- the deck keys: candy tiles the drip comes down (CANDY_KEYS) -----------
    # The six free keys as candy tiles in the fade: the row under the LCD
    # cyan to royal, the row above the theme key's violet, swaying with the
    # wash's shimmer and breathing a little with the mouse. On the mouse's
    # clock, as its bead swells on the wheel, one key of the top row swells
    # into a glossy bead of the same colour (teal and pink taking turns): it
    # quivers, snaps with a glint, drains as the bead falls behind the
    # shortcut row, splashes on the key straight below, and the rivulets run
    # out to that key's neighbours, which soak them in. A new column each drip
    # (its own stream). A key is one flat colour, so where it changes slowly
    # (the swell, the soak, the rivulets) the bead mixes into it by hue along
    # the fade (hue_lerp): teal into a violet key goes through blue, not a
    # greyish lavender, and the top key drains the same way; the key below
    # fills plainly in the fall's last 0.2 s (by hue, each channel swings in a
    # narrower stretch and steps harder). Painted through a
    # KeyPainter: two keys a frame and 60 a second at most; the drip ends
    # 2.6 s into its 3.6 s.
    KEYS_POS = {0: 0.30, 1: 0.34, 2: 0.38, 6: 0.62, 7: 0.66, 8: 0.70}
    KEYS_SWAY = 0.04              # palette positions, at the wash's 0.6 rad/s
    KEYS_BREATH = 0.06            # in step with the mouse's breath
    KEYS_RIVULET = 0.7            # how far the neighbours turn to the bead
    KEYS_RIVULET_RISE = 0.25      # s for the rivulets to reach them (three keys share the budget then)
    KEYS_ARRIVE = 0.15            # the key below fills from this far down the fall (x = p^2):
                                  # the bead stretches down behind the shortcut row

    def render_deck(self, frame, t, dt):
        keys = frame.deck_keys
        if not self.CANDY_KEYS:                     # the wash the engine paints otherwise
            for k in range(len(keys)):              # (engine.default_deck)
                row, col = divmod(k, 3)
                keys[k] = palette(0.35 + 0.16 * row + 0.05 * math.sin(t * 0.6 + col * 0.9))
            return
        sin, white = math.sin, (255.0, 255.0, 255.0)
        breath = 1.0 - self.KEYS_BREATH + self.KEYS_BREATH * sin(TWO_PI * t / 6.5)
        want = {}
        for k, pos in self.KEYS_POS.items():
            r, g, b = palette(pos + self.KEYS_SWAY * sin(0.6 * t + 0.9 * (k % 3)))
            want[k] = (r * breath, g * breath, b * breath)
        n, a = divmod(t, self.MOUSE_DRIP)
        n = int(n)
        if n != self.deck_n:                        # a new drip: another column
            self.deck_n = n
            self.deck_col = (self.deck_col + self.deck_rng.choice((1, 2))) % 3
        top, low = self.deck_col, self.deck_col + 6
        bead = self.MOUSE_BEADS[n % 2]
        form, fell = self.FORM_T, self.FORM_T + self.FALL_T
        if a < form:                                # swells, quivers, snaps (the stand's logo)
            p = a / form
            w = smoothstep(p)
            if p > 0.75:
                w *= 1.0 + 0.5 * (p - 0.75) * sin(TWO_PI * 9.0 * (a - form))
            want[top] = hue_lerp(want[top], toward(bead, white, 0.18 + 0.6 * max(0.0, p - 0.86)), 0.92 * w)
        elif a < fell:                              # drains; the bead falls behind the shortcuts
            x = (a - form) / self.FALL_T
            x *= x
            want[top] = hue_lerp(want[top], toward(bead, white, 0.264), 0.92 * (1.0 - x) ** 1.5)
            want[low] = toward(want[low], toward(bead, white, 0.18),
                               smoothstep((x - self.KEYS_ARRIVE) / (1.0 - self.KEYS_ARRIVE)))
        elif a < fell + self.SPLASH_T:              # splashes on the key below: from the
            p = (a - fell) / self.SPLASH_T          # falling bead's gloss to the bead
            want[low] = toward(bead, white, 0.18 * (1.0 - p) + 0.17 * sin(math.pi * p))
        else:                                       # soaks in; rivulets run to its neighbours
            tau = a - fell - self.SPLASH_T
            if tau < self.RUN_T:
                want[low] = hue_lerp(want[low], bead, (1.0 - tau / self.RUN_T) ** 1.2)
            if 0.05 < tau < self.RUN_T + 0.25:
                w = self.KEYS_RIVULET * swell(tau - 0.05, self.KEYS_RIVULET_RISE, self.RUN_T + 0.2)
                for k in deck_neighbours(low):
                    if k != top:
                        want[k] = hue_lerp(want[k], bead, w)
        self.keys.show(frame, want, dt)


class Cycle:
    """Rotates through the three candy variations, announcing via stdout."""

    PERIOD = 45.0

    def __init__(self):
        self.scenes = [("candydrip", CandyDrip()), ("syrup", Syrup()),
                       ("lavalamp", LavaLamp())]
        self.current = -1

    def render(self, frame, t, dt):
        i = int(t // self.PERIOD) % len(self.scenes)
        if i != self.current:
            self.current = i
            print(f"[cycle] now showing: {self.scenes[i][0]}", flush=True)
        self.scenes[i][1].render(frame, t, dt)


class Vortex:
    """Per-fan spinning comet in theme colors — pure showoff."""
    def render(self, frame, t, dt):
        buf = frame.buf
        for led in LEDS:
            spin = t * 2.4 * (1 if led.outer else -1.6)
            d = (led.angle - spin) % (2 * math.pi)
            w = math.exp(-d * d / 0.5)
            r, g, b = Y_COLOR[led.i]
            buf[led.i] = (w * r + 0.06 * r, w * g + 0.06 * g, w * b + 0.06 * b)


class Timewarp(ThemeOverlay):
    """Frozen-blade experiment: a different method per fan.
    ch15 strobe locked to live tach (1 flash/rev) | ch18 strobe at rev/2
    ch13 strobe offset +0.4Hz (wagon-wheel drift) | ch16 fan stopped (literal)
    ch14 alternates two colors every engine frame | ch17 steady baseline
    ch1 keeps the cyclone. (Colors stay position-true: top teal, middle
    violet, bottom pink.)"""

    FLASH = {15: (0, 224, 255), 18: (138, 34, 224), 13: (255, 20, 147)}
    DIV = {15: 1.0, 18: 2.0}          # flashes per this many revolutions
    OFFSET = {13: 0.4}                 # Hz added -> deliberate slow drift

    def __init__(self):
        super().__init__()
        self.rpm = {13: 400.0, 18: 400.0, 15: 400.0}
        self.phase = {13: 0.0, 18: 0.0, 15: 0.0}
        self.frame_no = 0

    def _fan_fill(self, frame, ch, color, gain):
        for led in FAN_LEDS[ch]:
            self.paint(frame, led, 1.0, color, gain=gain, occlude=1.0)

    def overlay(self, frame, t, dt):
        self.frame_no += 1
        # strobe fans: dim base hard, flash on rotor-phase wrap
        for ch in (13, 18, 15):
            f_rot = (self.rpm[ch] / 60.0 / self.DIV.get(ch, 1.0)
                     + self.OFFSET.get(ch, 0.0))
            self.phase[ch] += f_rot * dt
            if self.phase[ch] >= 1.0:
                self.phase[ch] %= 1.0
                self._fan_fill(frame, ch, self.FLASH[ch], gain=1.15)
            else:
                self._fan_fill(frame, ch, (0, 0, 0), gain=0.0)  # occlude to ~black
        # ch14: frame-parity colors
        cam = palette(0.40) if self.frame_no % 2 == 0 else palette(0.60)
        self._fan_fill(frame, 14, cam, gain=1.0)
        # ch16 (stopped) + ch17 (baseline): plain theme already rendered
        cyclone(self, frame, t)


# ---------------------------------------------------------------------------
# The other two themes, beside beads on the deck's theme page. Each is drawn
# from scratch (no standing-theme base) and carries its
# own palette — the deck, keyboard and case-strip washes follow it — and its
# own RAM colors (near, far) for ram.py. Their palettes (EMBER_PALETTE,
# spark_color, FIREFLY_PALETTE, NIGHT_FIELD) are in looks.py.
# ---------------------------------------------------------------------------

# -- ember's moments ----------------------------------------------------------
# A roar is a breath of air that comes in at the front intakes and blows through
# the fire to the rear exhaust at EMBER_ROAR_MPS; its heat spreads out over the
# desk at the same speed from the nearest fan it has reached, so each desk light
# catches it in turn: the stand (in front of the case), the pad's corner, the
# mouse, the deck's keys and its dials, the pad's far rim last.
EMBER_ROAR_MPS = 1.2
EMBER_MM_PER_X = 617.0          # case mm per case unit from front to rear, across a coal fan
# s after a roar starts that its breath reaches each fan (front intakes first)
EMBER_AIR = {ch: max(0.0, FAN_MM[14][0] - FAN_MM[ch][0]) / 1000.0 / EMBER_ROAR_MPS for ch in FAN_MM}
# s after a roar starts that it reaches each desk place, from the nearest fan it has reached
EMBER_ROAR_AT = {place: min(EMBER_AIR[ch] + travel(ch, place) / EMBER_ROAR_MPS for ch in FAN_MM)
                 for place in PLACES}


class Ember(Painter):
    """The case as a wood fire. Cold-intake row + floor fans = the coal bed:
    every coal breathes on its own slow clock under a drifting heat wave,
    and now and then one pops. Front and side columns = the flames: tongues
    of heat rising through all three fans (three upward-travelling waves at
    incommensurate rates, so it never loops and can't pop), orange at the
    bottom, banked to deep red at the top. Sparks leave the bottom fans,
    rise, slow and cool gold -> red until they wink out; the lucky ones make
    the top fan. Rear exhaust = the flue: two arms of hot draft spinning
    out. Over it all, the bellows: an irregular slow breath that swells the
    fire and throws more sparks.

    On top of that (each in its own method with its own constants):
    - the roar (_roar): every 70-140 s one breath really blows, and the fire
      catches CATCH_S after the theme is chosen. The tongues race up, the
      tops lift to red-orange (never gold), sparks shower, the coal bed swells
      front to rear, the flue whirls up, and the desk catches it in turn
      (EMBER_ROAR_AT), each light in its own way;
    - sparks that fly (_sparks): they dart up through the bottom fan, slow in
      the middle and hang cooling in the dark top fan, often two together,
      drawn as streaks so they read at 36 fps too;
    - crackle (_crackle) in the coal bed and a gust (_gust) that rolls across
      it with each breath;
    - the knobs work the fire (_knobs): the flue turns as fast as the fans are
      set to blow, in step with the right ring's draft, a hard turn stokes the
      flames and throws sparks, a press pokes the coals;
    - escaping embers (_escape, _escapes): now and then a spark at the top of
      the side column is drawn into the flue, whips once round it and lands on
      the mousepad (and sometimes rolls on under the mouse);
    - the six free deck keys are a window onto the fire (render_deck)."""

    palette = staticmethod(EMBER_PALETTE)
    RAM = ((0xFF, 0x28, 0x00), (0xFF, 0x8C, 0x00))        # flame, amber

    # (cycles per case unit, cycles per second, weight): crests rise at
    # ~0.17-0.2 case units/s — about 4 s from the bottom fan to the top one
    TONGUES = ((2.4, 0.42, 0.55), (4.1, 0.78, 0.30), (7.3, 1.45, 0.15))
    TONGUE_AMP = 0.24
    POP_RATE = 1.2                # coal pops per second
    POP_T = 0.7

    # -- sparks that fly: launched at SPARK_V, they dart through the bottom fan,
    # lose their lift over SPARK_DRAG and hang cooling in the top fan
    SPARK_RATE = 0.54             # launches a second at rest (with pairs and cracks: ~1.1 sparks a second)
    SPARK_PAIR = 0.35             # share of launches with a second spark just behind
    SPARK_V = (1.25, 1.9)         # case units a second at launch
    SPARK_DRAG = 0.45             # s
    SPARK_LIFE = (0.75, 1.35)     # s
    SPARK_RISE = 0.03             # s: born over this long
    SPARK_SIZE = 0.028            # case units (sigma), widened by the way it goes in a frame
    SPARK_BLUR = 1.0              # (keeping its light), so it arrives at an LED over a frame or two at 36 fps
    SPARK_MAX = 10                # alive at once

    # -- the roar: a breath that really blows
    ROAR_EVERY = (70.0, 140.0)    # s from one roar to the first breath that may roar again
    ROAR_ON, ROAR_RESET = 0.3, 0.05     # it grows out of a breath rising through ROAR_ON
    ROAR_SHAPE = (0.5, 1.2, 3.2)  # s: rise, hold, fall (smooth at both ends)
    CATCH_S = 1.2                 # s after the theme is chosen: the fire catches (the fans fade in 0.4-1.9 s)
    ROAR_PACE = 1.4               # the tongues climb this much faster at the height of a roar,
    ROAR_LICK = 0.6               # and lick this much higher
    ROAR_CAP = 0.92               # no roar or stoke lifts a fan's heat past this (tops red-orange)
    COAL_ROAR = 0.22              # heat the roar adds to the coal bed
    ROAR_SPARKS = 4.5             # sparks a second more at its height
    ROAR_DESK = 0.8               # what it adds to the bellows on the mouse, the stand and the rings
    PAD_ROAR = (0.25, 0.30, 0.35)   # heat it adds to the pad's edge, right end and logo,
    PAD_ROAR_CAP = (0.80, 0.95, 1.15)   # never past these (the rim stays orange)
    ROAR_ESCAPES = (2, 3)         # embers a roar throws into the flue

    # -- the flue turns with the fans' draft (the right ring's: FLUE_DRAFT turns per whirl)
    FLUE_DRAFT = 0.6
    FLUE_BREATH = 2.0             # rad/s more at a full breath,
    FLUE_ROAR = 6.0               # at the height of a roar,
    FLUE_STOKE = 6.0              # for a knob turned hard

    # -- crackle in the coal bed, and a gust across it with each breath
    CRACKLE_RATE = 0.5            # bursts a second when calm (x (1 + 2 b): 1.5 at a full breath)
    CRACKLE_GLINTS = (1, 3)       # glints a burst, on a coal and the ones beside it
    CRACKLE_GAP = (0.03, 0.12)    # s between them
    CRACKLE_FLICK = (0.02, 0.09)  # s: a glint's rise and length
    CRACKLE_HEAT = 1.2            # its colour (spark_color)
    CRACKLE_THROW = 0.2           # share of bursts that throw a spark up the column
    GUST = 0.10                   # heat at the gust's crest at a full breath
    GUST_PACE = (5.5, 9.0)        # rad/s of its phase per unit of bellows and of roar
    GUST_K = TWO_PI * 2.2         # rad per case unit across the coal bed

    # -- the knobs work the fire
    STOKE_LIFT = 0.18             # heat a knob turned hard adds to the flames
    STOKE_SPARKS = 5.0            # sparks a second it throws
    POKE_SPARKS = (2, 3)          # sparks a press throws up the column, POKE_GAP s apart
    POKE_GAP = 0.05

    # -- escaping embers
    ESCAPE_EVERY = (15.0, 40.0)   # s between two
    ESCAPE_Y = 0.30               # a spark this high (the top fan) can be drawn in
    ESCAPE_DRAW = 0.18            # s: it leaves the column
    ESCAPE_WHIP = 0.4             # s: once round the rear fan
    ESCAPE_ENTRY = 1.5 * math.pi  # rad: it comes into the rear fan on the side column's side
    ESCAPE_FLY = travel(1, 'pad-right') / 2.0   # s from the exhaust to the pad's corner, at 2 m/s
    ESCAPE_ROLL = 0.2             # s on, under the mouse
    ESCAPE_MOUSE = 0.3            # share that roll under it

    def __init__(self):
        self.flame = []           # (i, phase per tongue, base heat, bellows lift)
        for k, col in enumerate(("front", "side")):
            for ch in COLUMNS[col]:
                for led in FAN_LEDS[ch]:
                    u = max(0.0, min(1.0, (led.y - 0.07) / 0.86))   # 0 top, 1 bottom
                    dx = led.x - FANS[ch][2]                # tilts the crests
                    ph = [TWO_PI * fy * led.y + 2.1 * k + 31.0 * dx * (j + 1)
                          for j, (fy, _, _) in enumerate(self.TONGUES)]
                    base = 0.08 + 0.62 * u ** 1.3 + (0.0 if led.outer else 0.06)
                    self.flame.append((led.i, ph, base, 0.05 + 0.12 * u))
        self.coals = []           # (i, x phase, breath rate, breath phase, core)
        for ch in ROWS["cold"] + ROWS["floor"]:
            for led in FAN_LEDS[ch]:
                self.coals.append((led.i, TWO_PI * 1.3 * led.x,
                                   TWO_PI * random.uniform(0.07, 0.22),
                                   random.uniform(0.0, TWO_PI),
                                   0.0 if led.outer else 0.09))
        self.pops = {}            # coal LED index -> age
        self.sparks = []
        self.mouse_rng = random.Random()    # own stream: the fans' draws stay as they were
        self.mouse_pop = None
        self.mouse_sparks = []    # [age, life]
        self.stand_rng = rng = random.Random()  # own stream too: the fans' and mouse's stay
        self.stand_coals = []     # (LED, draft phase, two breaths' rates and phases, tongue phases)
        for led in st100.BAND:
            a = st100.ANGLE[led]
            d = abs(a - 0.5)                    # 0 at the front, 0.5 at the back (the post)
            self.stand_coals.append((led, TWO_PI * d + (0.5 if a < 0.5 else 0.0),  # right side lags
                                     TWO_PI * rng.uniform(0.07, 0.22), rng.uniform(0.0, TWO_PI),
                                     TWO_PI * rng.uniform(0.25, 0.5), rng.uniform(0.0, TWO_PI),
                                     tuple(TWO_PI * a * (j + 1) + 2.3 * j for j in range(3))))
        # the logo licks with the back coal's tongues, STAND_LICK s later
        self.stand_flame = tuple(2.3 * j - TWO_PI * f * self.STAND_LICK
                                 for j, (_, f, _) in enumerate(self.TONGUES))
        self.stand_draft = 0.0    # the heat wave's phase (radians), creeping toward the post
        self.stand_pops = {}      # band LED -> age
        self.stand_sparks = []    # [age, band LED]
        self.pad_rng = random.Random()      # the pad's own stream: everyone else's draws stay
        self.pad_draft = 0.0      # its heat wave's phase (radians), rolling round the rim
        self.pad_glows = []       # [s since it started (negative: still on its way), light, rise, length, weight, color]
        self.pad_heard = None     # the mouse's pop as last seen
        self.pad_seen = []        # the mouse's sparks already seen
        self.ring_rng = rng = random.Random()   # the rings' own stream: everyone else's draws stay
        self.ring_coals = [(TWO_PI * rng.uniform(0.07, 0.22), rng.uniform(0.0, TWO_PI),
                            TWO_PI * rng.uniform(0.25, 0.5), rng.uniform(0.0, TWO_PI))
                           for _ in RING_ANGLE]  # the grate's four coals: two breaths each
        self.ring_sparks = []     # [age, ring, LED]

        # -- ember's moments -------------------------------------------------------
        self.t0 = None            # t of the first frame drawn
        self.tph = [0.0, 0.0, 0.0]  # the tongues' phases (rad): every light licks with these
        self.R = 0.0              # the roar at the front intakes, this frame
        self.roar_t0 = None       # when the last roar began
        self.roar_due = math.inf  # no roar from a breath before this
        self.roar_breath = Trigger(self.ROAR_ON, self.ROAR_RESET)
        # each flame LED's lift in a roar: most at the top, so the tops go red-orange
        self.flame_roar = [0.06 + 0.22 * (1.0 - (lift - 0.05) / 0.12) for _, _, _, lift in self.flame]
        self.coal_x = [LEDS[c[0]].x for c in self.coals]
        self.coal_lag = [max(0.0, EMBER_AIR[LEDS[c[0]].ch] + EMBER_MM_PER_X / 1000.0 / EMBER_ROAR_MPS
                             * (LEDS[c[0]].x - FANS[LEDS[c[0]].ch][2])) for c in self.coals]
        self.coal_nb = {}         # coal LED -> the two beside it on its ring
        for ch in ROWS["cold"] + ROWS["floor"]:
            rings = {}                          # a QX's two faces and two inner rings, an LX's two
            for led in FAN_LEDS[ch]:
                ring = led.idx // 12 if led.outer else led.idx >= 30
                rings.setdefault((led.outer, ring), []).append(led)
            for ring in rings.values():
                for j, led in enumerate(ring):
                    self.coal_nb[led.i] = (ring[j - 1].i, ring[(j + 1) % len(ring)].i)
        self.gust = 0.0           # the gust's phase (rad), rolling front to rear
        self.crackles = []        # [s since it began (negative: still to come), coal LED]
        self.bursts = []          # t each crackle burst began (the deck's coal key)
        self.whirl = 0.0          # the fans' draft in turns (Dial.whirl) when no knobs ride on the frame
        self.flue = 0.0           # rad the flue has turned beyond the fans' draft
        self.flue_spin = 0.0      # its arms' angle (rad) this frame
        self.stoke = self.stoke_spin = 0.0
        self.knobs_pressed = None   # the knobs' last presses as last seen
        self.escapes = []         # {'n', 't0'}: sparks drawn into the flue
        self.escape_n = 0
        self.escape_due = math.inf
        self.escape_quota, self.escape_from, self.escape_until = 0, math.inf, -math.inf
        self.escape_last = -math.inf
        self.pad_landed = 0       # the pad: the last escape it has caught
        self.key_painter = KeyPainter()
        # own streams, made last so every stream above keeps its seed. render()'s
        # are then seeded from the fans' stream (the module's random), so the
        # fans still follow random.seed() alone, as they always have
        self.roar_rng = random.Random()
        self.crackle_rng = random.Random()
        self.flue_rng = random.Random()
        for rng in (self.roar_rng, self.crackle_rng, self.flue_rng):
            rng.seed(random.getrandbits(64))
        self.deck_rng = rng = random.Random()
        self.deck_coals = {k: (TWO_PI * rng.uniform(0.07, 0.22), rng.uniform(0.0, TWO_PI),
                               TWO_PI * rng.uniform(0.25, 0.5), rng.uniform(0.0, TWO_PI))
                           for k in DECK_KEYS}

    @staticmethod
    def bellows(t):
        """0..1: two incommensurate slow swells, so the breath is irregular."""
        s = 0.6 * math.sin(TWO_PI * t / 8.5) + 0.4 * math.sin(TWO_PI * t / 5.3 + 1.0)
        return max(0.0, s) ** 1.5

    def render(self, frame, t, dt):
        buf, pal, sin = frame.buf, EMBER_PALETTE, math.sin
        b = self.bellows(t)
        if self.t0 is None:
            self._first(t, dt)
        pokes = self._knobs(frame, dt)
        self._roar(t, b)
        R = self.R = self.roar_at(t)
        self._tongues(dt, R)
        self._flames(buf, b, R)
        self._coals(buf, t, dt, b, R)
        if random.random() < self.POP_RATE * dt:
            self.pops.setdefault(random.choice(self.coals)[0], 0.0)
        for i in list(self.pops):
            age = self.pops[i] = self.pops[i] + dt
            if age >= self.POP_T:
                del self.pops[i]
                continue
            e = 0.85 * sin(math.pi * age / self.POP_T) ** 2
            r, g, bb = buf[i]
            buf[i] = (r + (WHITE_HOT[0] - r) * e, g + (WHITE_HOT[1] - g) * e,
                      bb + (WHITE_HOT[2] - bb) * e)
        self._crackle(buf, t, dt, b, R, pokes)
        self._flue(buf, t, dt, b)
        self._sparks(frame, t, dt, b, R)
        self._escapes(frame, t, dt)

    def _first(self, t, dt):
        """The first frame: the tongues and the draft take up where t has them
        (2 pi f t at rest; this frame steps them on by dt),
        and the fire catches."""
        self.t0 = t
        self.tph = [TWO_PI * f * (t - dt) % TWO_PI for _, f, _ in self.TONGUES]
        self.whirl = 0.5 * (t - dt)
        self.escape_due = t + self.flue_rng.uniform(*self.ESCAPE_EVERY)
        self.roar_due = t + self.roar_rng.uniform(*self.ROAR_EVERY)
        self._roar_begins(t + self.CATCH_S)         # the fire catches

    # -- the roar ----------------------------------------------------------------
    def _roar(self, t, b):
        """A roar grows out of a breath rising through ROAR_ON, once ROAR_EVERY
        has gone by since the last one (or since the fire caught)."""
        if self.roar_breath(b) and t >= self.roar_due:
            self._roar_begins(t)
            self.roar_due = t + self.roar_rng.uniform(*self.ROAR_EVERY)

    def _roar_begins(self, t0):
        self.roar_t0 = t0
        self.escape_quota = self.flue_rng.randint(*self.ROAR_ESCAPES)
        self.escape_from, self.escape_until = t0, t0 + sum(self.ROAR_SHAPE)

    def roar_at(self, t, delay=0.0):
        """0..1: the roar where it arrives `delay` s after the front intakes
        (EMBER_AIR, EMBER_ROAR_AT): eases up over its rise, holds, eases away,
        flat at both ends."""
        if self.roar_t0 is None:
            return 0.0
        rise, hold, fall = self.ROAR_SHAPE
        tau = t - self.roar_t0 - delay
        if tau <= 0.0 or tau >= rise + hold + fall:
            return 0.0
        if tau < rise:
            return smoothstep(tau / rise)
        tau -= rise + hold
        return 1.0 if tau <= 0.0 else 1.0 - smoothstep(tau / fall)

    def _tongues(self, dt, R):
        """The tongues' phases, accumulated so a roar can speed them up without
        a jump; every light reads them."""
        pace = TWO_PI * (1.0 + self.ROAR_PACE * R) * dt
        self.tph = [(p + f * pace) % TWO_PI for p, (_, f, _) in zip(self.tph, self.TONGUES)]

    def _flames(self, buf, b, R):
        pal, sin = EMBER_PALETTE, math.sin
        (_, _, a0), (_, _, a1), (_, _, a2) = self.TONGUES
        w0, w1, w2 = self.tph
        amp = self.TONGUE_AMP * (1.0 + self.ROAR_LICK * R)
        a0, a1, a2 = a0 * amp, a1 * amp, a2 * amp
        stoke = self.STOKE_LIFT * self.stoke
        if R <= 0.0 and stoke <= 0.0:
            for i, (p0, p1, p2), base, lift in self.flame:
                n = a0 * sin(p0 + w0) + a1 * sin(p1 + w1) + a2 * sin(p2 + w2)
                buf[i] = pal(base + lift * b + n)
            return
        cap = self.ROAR_CAP
        for (i, (p0, p1, p2), base, lift), top in zip(self.flame, self.flame_roar):
            h = base + lift * b + a0 * sin(p0 + w0) + a1 * sin(p1 + w1) + a2 * sin(p2 + w2)
            x = h + R * top + stoke
            if x > cap:                         # lifts it to the cap at most
                x = h if h > cap else cap
            buf[i] = pal(x)

    def _coals(self, buf, t, dt, b, R):
        pal, sin = EMBER_PALETTE, math.sin
        drift = 0.35 * t                    # the heat wave creeps rearward
        gust = self._gust(dt, b, R)
        roar = self._coal_roar(t)
        if gust is None and roar is None:
            for i, xp, rate, ph, core in self.coals:
                buf[i] = pal(0.50 + core + 0.15 * b + 0.13 * sin(xp - drift)
                             + 0.14 * sin(rate * t + ph))
            return
        phase, amp = gust if gust is not None else (0.0, 0.0)
        k, cap = self.GUST_K, self.ROAR_CAP
        for n, (i, xp, rate, ph, core) in enumerate(self.coals):
            h = (0.50 + core + 0.15 * b + 0.13 * sin(xp - drift)
                 + 0.14 * sin(rate * t + ph))
            if amp:
                h += amp * sin(k * self.coal_x[n] - phase)
            if roar is not None:
                x = h + roar[n]
                h = x if x <= cap else h if h > cap else cap
            buf[i] = pal(h)

    def _gust(self, dt, b, R):
        """(phase, amplitude) of the gust rolling front to rear across the coal
        bed with each breath; None when calm."""
        self.gust = (self.gust + (self.GUST_PACE[0] * b + self.GUST_PACE[1] * R) * dt) % TWO_PI
        amp = self.GUST * (b + 0.5 * R)
        return (self.gust, amp) if amp > 0.0 else None

    def _coal_roar(self, t):
        """Heat the roar adds to each coal, reaching the front coals first;
        None when no roar is passing."""
        if self.roar_t0 is None or not 0.0 < t - self.roar_t0 < sum(self.ROAR_SHAPE) + 0.5:
            return None
        roar_at, k = self.roar_at, self.COAL_ROAR
        return [k * roar_at(t, lag) for lag in self.coal_lag]

    # -- crackle -------------------------------------------------------------------
    def _crackle(self, buf, t, dt, b, R, pokes):
        """Bursts of quick glints on a coal and the ones beside it; now and then
        a crack throws a spark up the column. A press of a knob pokes the fire."""
        rng = self.crackle_rng
        if rng.random() < self.CRACKLE_RATE * (1.0 + 2.0 * b + 6.0 * R) * dt:
            self._burst(rng, t, rng.randint(*self.CRACKLE_GLINTS), throw=True)
        for e in pokes:
            self._poke(rng, t, e)
        rise, length = self.CRACKLE_FLICK
        hot = spark_color(self.CRACKLE_HEAT)
        keep = []
        for c in self.crackles:
            age = c[0] = c[0] + dt
            if age < length + dt:
                keep.append(c)
                w = flash(age, rise, length, window=dt)
                if w > 0.0:
                    buf[c[1]] = toward(buf[c[1]], hot, 0.9 * w)
        self.crackles = keep
        self.bursts = [s for s in self.bursts if t - s < 1.0]

    def _burst(self, rng, t, glints, throw):
        i = rng.choice(self.coals)[0]
        leds = [i] + rng.sample(self.coal_nb[i], min(glints - 1, 2))
        when = 0.0
        for led in leds:
            self.crackles.append([-when, led])
            when += rng.uniform(*self.CRACKLE_GAP)
        self.bursts.append(t)
        if throw and rng.random() < self.CRACKLE_THROW:
            self._spark(rng, "side" if LEDS[i].x > 0.42 else "front", delay=0.06)

    def _poke(self, rng, t, e):
        """A press of knob e: two bursts of crackle, and a few sparks up the
        front column (left knob) or the side column (right)."""
        for _ in range(2):
            self._burst(rng, t, rng.randint(2, 3), throw=False)
        col = ("front", "side")[e]
        for j in range(rng.randint(*self.POKE_SPARKS)):
            self._spark(rng, col, delay=0.04 + self.POKE_GAP * j)

    # -- the knobs ---------------------------------------------------------------
    def _knobs(self, frame, dt):
        """The knobs on the frame (stepped before render): the right one's draft
        turns the flue, a hard turn of either stokes the fire (the left, the
        brightness, counts half), and returns the knobs pressed since the last
        frame (none on the first)."""
        dials = getattr(frame, 'dials', ())
        if len(dials) < 2:                      # a tool without knobs: the fans at half
            self.whirl += 0.5 * dt
            self.stoke = self.stoke_spin = 0.0
            return ()
        left, right = dials[0], dials[1]
        self.whirl = right.whirl
        self.stoke = max(0.5 * left.stir, right.stir)
        self.stoke_spin = max(0.5 * left.stir * min(1.0, abs(left.spin)),
                              right.stir * min(1.0, abs(right.spin)))
        now = (left.pressed, right.pressed)
        seen, self.knobs_pressed = self.knobs_pressed, now
        if seen is None:
            return ()
        return tuple(e for e in (0, 1) if now[e] is not None and (seen[e] is None or now[e] < seen[e]))

    # -- the flue ----------------------------------------------------------------
    def _flue(self, buf, t, dt, b):
        """Two arms of hot draft, turning as fast as the fans are set to blow
        (the right ring's draft), faster with each breath, a roar or a stoke."""
        pal, sin, cos = EMBER_PALETTE, math.sin, math.cos
        Rf = self.roar_at(t, EMBER_AIR[1])
        self.flue = (self.flue + (self.FLUE_BREATH * b + self.FLUE_ROAR * Rf
                                  + self.FLUE_STOKE * self.stoke) * dt) % TWO_PI
        # a fixed flue instead: spin = self.flue_spin = 1.9 * t
        spin = self.flue_spin = (TWO_PI * self.FLUE_DRAFT * self.whirl + self.flue) % TWO_PI
        for led in FAN_OUTER[1]:
            arms = (0.5 + 0.5 * cos(2 * (led.angle - spin))) ** 3
            buf[led.i] = pal(0.14 + 0.52 * arms + 0.12 * b + 0.25 * Rf)
        for led in FAN_INNER[1]:
            buf[led.i] = pal(0.34 + 0.07 * sin(3.1 * t + 2 * led.angle) + 0.12 * b + 0.2 * Rf)

    # -- sparks that fly -----------------------------------------------------------
    def _spark(self, rng, col, delay=0.0, boost=1.0):
        ch = COLUMNS[col][-1]
        self.sparks.append({"col": col, "x": FANS[ch][2], "y": FANS[ch][3] + rng.uniform(-0.02, 0.08),
                            "v": rng.uniform(*self.SPARK_V) * boost, "age": -delay,
                            "life": rng.uniform(*self.SPARK_LIFE), "wob": rng.uniform(0.0, TWO_PI),
                            "px": None, "py": None, "env": 0.0, "out": None})

    def _sparks(self, frame, t, dt, b, R):
        rate = (self.SPARK_RATE * (1 + 1.5 * b) + self.ROAR_SPARKS * R
                + self.STOKE_SPARKS * self.stoke_spin)
        if random.random() < rate * dt and len(self.sparks) < self.SPARK_MAX:
            col = random.choice(("front", "side"))
            self._spark(random, col, boost=1.0 + 0.2 * R)
            if random.random() < self.SPARK_PAIR:
                self._spark(random, col, delay=random.uniform(0.03, 0.08), boost=0.85)
        keep = []
        fade = math.exp(-dt / self.SPARK_DRAG)
        for s in self.sparks:
            age = s["age"] = s["age"] + dt
            if age <= 0.0:
                keep.append(s)
                continue
            p = age / s["life"]
            out = s["out"]
            if p >= 1.0 or (out is not None and age - out >= self.ESCAPE_DRAW):
                continue
            keep.append(s)
            s["v"] *= fade
            y = s["y"] = s["y"] - s["v"] * dt
            if (out is None and s["col"] == "side" and p >= 0.4 and y < self.ESCAPE_Y
                    and self._escape(t)):
                s["out"] = out = age
            # born gently, cools gold -> red as it slows, winks out late
            env = min(1.0, age / self.SPARK_RISE) * (1.0 - max(0.0, (p - 0.6) / 0.4)) ** 1.5
            x = s["x"] + 0.012 * math.sin(6.0 * age + s["wob"])
            if out is not None:                 # drawn out of the column toward the flue
                q = (age - out) / self.ESCAPE_DRAW
                x += 0.06 * q * q
                env *= 1.0 - smoothstep(q)
            s["env"] = env
            px, py = (x, y) if s["px"] is None else (s["px"], s["py"])
            size = self.SPARK_SIZE
            sigma = math.hypot(size, self.SPARK_BLUR * s["v"] * dt)
            streak(self, frame, x, y, px, py, spark_color(1.2 - 0.8 * p), gain=1.8, sigma=sigma,
                   only_x=s["x"], body=1.2, occlude=0.7, wmul=env * (size / sigma) ** 2)
            s["px"], s["py"] = x, y
        self.sparks = keep

    # drifting sparks, kept as another way: in render(),
    # call self._drifting_sparks(frame, dt, b) in place of self._sparks(...)
    DRIFT_SPARK_RATE = 0.7        # sparks per second at rest, both columns
    DRIFT_SPARK_DRAG = 2.2        # s: how long a spark keeps its lift

    def _drifting_sparks(self, frame, dt, b):
        if random.random() < self.DRIFT_SPARK_RATE * (1 + 1.5 * b) * dt and len(self.sparks) < 6:
            col = random.choice(("front", "side"))
            ch = COLUMNS[col][-1]
            self.sparks.append({"x": FANS[ch][2], "y": FANS[ch][3] + random.uniform(-0.02, 0.08),
                                "v": random.uniform(0.20, 0.38), "age": 0.0,
                                "life": random.uniform(1.6, 3.2),
                                "wob": random.uniform(0.0, TWO_PI), "col": col, "env": 0.0})
        keep = []
        for s in self.sparks:
            s["age"] += dt
            p = s["age"] / s["life"]
            if p >= 1.0:
                continue
            keep.append(s)
            s["v"] *= math.exp(-dt / self.DRIFT_SPARK_DRAG)
            s["y"] -= s["v"] * dt
            # born gently, cools 1.3 (white-hot) -> 0.3 (red), winks out late
            env = s["env"] = min(1.0, s["age"] / 0.15) * (1.0 - max(0.0, (p - 0.55) / 0.45)) ** 1.5
            x = s["x"] + 0.012 * math.sin(6.0 * s["age"] + s["wob"])
            self.glow_point(frame, x, s["y"], 0.03, spark_color(1.3 - p), gain=1.8,
                            only_x=s["x"], body=1.2, occlude=0.6, wmul=env)
        self.sparks = keep

    # -- escaping embers -----------------------------------------------------------
    def _escape(self, t):
        """A spark high in the side column may be drawn into the flue: one every
        ESCAPE_EVERY s, and up to ROAR_ESCAPES in a roar, never two within 0.6 s.
        True when this one is (it is then in self.escapes)."""
        if t - self.escape_last < 0.6:
            return False
        if self.escape_from <= t < self.escape_until:   # a roar: its own two or three
            if self.escape_quota <= 0:
                return False
            self.escape_quota -= 1
        elif t >= self.escape_due:
            self.escape_due = t + self.flue_rng.uniform(*self.ESCAPE_EVERY)
        else:
            return False
        self.escape_last = t
        self.escape_n += 1
        self.escapes.append({"n": self.escape_n, "t0": t})
        return True

    def _escapes(self, frame, t, dt):
        """Each escaping ember whips once round the rear fan (the flue's way)
        and flies out; the pad and the mouse catch it from self.escapes."""
        whip, keep = self.ESCAPE_WHIP, []
        speed = TWO_PI / whip
        for e in self.escapes:
            tau = t - e["t0"]
            if tau < whip + self.ESCAPE_FLY + self.ESCAPE_ROLL + 1.0:
                keep.append(e)
            if 0.0 < tau < whip:
                p = tau / whip
                env = smoothstep(tau / 0.1) * smoothstep((whip - tau) / 0.1)
                ring_comet(self, frame, 1, self.ESCAPE_ENTRY + TWO_PI * p, spark_color(1.15 - 0.4 * p),
                           gain=1.3, width=0.55, tail=0.6, speed=speed, dt=dt, occlude=0.7, wmul=env)
        self.escapes = keep

    # -- the mouse: a coal in the hand ---------------------------------------
    # The front licks with the columns' three rising flame waves, the wheel
    # is the hottest coal, the logo the coal bed and the back banked embers,
    # all swelling with the fire's bellows. Now and then the logo pops, and
    # when the bellows blow, sparks leave the logo and fly out past the
    # front, cooling white-hot -> red on the way. A roar reaches it after the
    # pad's corner and blows like a breath; an ember that lands on the pad
    # sometimes rolls on under it and its back glows.
    MOUSE_SPARK_RATE = 0.35       # sparks per second at rest
    MOUSE_POP_RATE = 0.12         # logo pops per second

    def render_mouse(self, frame, t, dt):
        m, pal, sin, rng = frame.mouse, EMBER_PALETTE, math.sin, self.mouse_rng
        b = self.bellows(t) + self.ROAR_DESK * self.roar_at(t, EMBER_ROAR_AT['mouse'])
        flame = sum(a * self.TONGUE_AMP * sin(self.tph[j] + 1.7 * j)
                    for j, (_, f, a) in enumerate(self.TONGUES))
        m[FRONT] = pal(0.58 + 0.14 * b + flame)
        m[SCROLL] = pal(0.80 + 0.10 * b + 0.06 * sin(TWO_PI * 0.9 * t)
                        + 0.04 * sin(TWO_PI * 2.3 * t + 1.0))
        m[LOGO] = pal(0.42 + 0.22 * b + 0.07 * sin(TWO_PI * t / 3.7))
        m[REAR] = pal(0.20 + 0.10 * b + 0.05 * sin(TWO_PI * t / 5.1 + 2.0))

        if self.mouse_pop is None and rng.random() < self.MOUSE_POP_RATE * dt:
            self.mouse_pop = 0.0
        if self.mouse_pop is not None:
            age = self.mouse_pop = self.mouse_pop + dt
            if age >= self.POP_T:
                self.mouse_pop = None
            else:
                m[LOGO] = toward(m[LOGO], WHITE_HOT, 0.85 * sin(math.pi * age / self.POP_T) ** 2)

        if (rng.random() < self.MOUSE_SPARK_RATE * (1 + 1.5 * b) * dt
                and len(self.mouse_sparks) < 3):
            self.mouse_sparks.append([0.0, rng.uniform(0.5, 0.9)])
        keep = []
        for s in self.mouse_sparks:
            s[0] += dt
            p = s[0] / s[1]
            if p >= 1.0:
                continue
            keep.append(s)
            x = LOGO - (LOGO - FRONT + 0.4) * (1.0 - (1.0 - p) ** 2)   # slows as it flies out
            env = min(1.0, s[0] / 0.08) * (1.0 - p) ** 1.5
            color = spark_color(1.3 - p)
            for i in range(4):
                m[i] = toward(m[i], color, env * (1.0 - abs(i - x) / 0.8))
        self.mouse_sparks = keep
        self._mouse_embers(m, t)

    def _mouse_embers(self, m, t):
        """An escaped ember that lands on the pad's corner rolls on under the
        mouse now and then (hashf: no draw), and its back glows."""
        land = self.ESCAPE_WHIP + self.ESCAPE_FLY + self.ESCAPE_ROLL
        for e in self.escapes:
            tau = t - e["t0"] - land
            if 0.0 < tau < 0.6 and hashf(e["n"], 7) < self.ESCAPE_MOUSE:
                m[REAR] = toward(m[REAR], spark_color(1.0), 0.6 * swell(tau, 0.1, 0.6))

    # -- the headset stand: a ring of coals under a flame ---------------------
    # The band round the foot is a ring of coals, each breathing on two slow
    # clocks of its own (dwelling dim, glowing up now and then) and
    # shimmering faintly with the flames' tongues. A wave of heat creeps from
    # the front round both sides to the post and up into the logo; each
    # breath of the bellows swells the ring and rolls the wave through hot
    # and fast. The logo is a flame: it licks with the tongues a moment
    # after the coal below it and flares gold with the bellows. Now and then
    # a coal pops, and sparks leave the hottest coal with a flash and reach
    # the logo a moment later. A roar reaches it first of the desk lights
    # (it stands by the front of the case) and blows like a big breath.
    STAND_LICK = 0.35             # s: the tongues' climb from the band to the logo
    STAND_POP_RATE = 0.15         # band pops per second
    STAND_SPARK_RATE = 0.25       # sparks per second at rest
    STAND_CLIMB = 0.45            # s: a spark's climb from the band to the logo
    STAND_SPARK_T = STAND_CLIMB + 0.5
    STAND_FLUE = TWO_PI * 0.62    # the heat wave's phase when it reaches the logo

    def render_stand(self, frame, t, dt):
        st, pal, sin, cos, rng = frame.stand, EMBER_PALETTE, math.sin, math.cos, self.stand_rng
        b = self.bellows(t) + self.ROAR_DESK * self.roar_at(t, EMBER_ROAR_AT['stand'])
        self.stand_draft = draft = (self.stand_draft + TWO_PI * (0.14 + 0.36 * b) * dt) % TWO_PI
        (_, f0, a0), (_, f1, a1), (_, f2, a2) = self.TONGUES
        w0, w1, w2 = self.tph
        amp = self.TONGUE_AMP
        a0, a1, a2 = a0 * amp, a1 * amp, a2 * amp
        roll = 0.14 + 0.26 * b                  # each breath rolls a wave of heat to the post
        hot, hottest = -1.0, st100.BACK
        for led, dp, r1, q1, r2, q2, (p0, p1, p2) in self.stand_coals:
            g = 0.5 + 0.32 * sin(r1 * t + q1) + 0.18 * sin(r2 * t + q2)
            c = 0.5 + 0.5 * cos(dp - draft)
            c *= c
            heat = (0.24 + 0.16 * b + 0.44 * g * g + roll * c * c
                    + 0.25 * (a0 * sin(p0 + w0) + a1 * sin(p1 + w1) + a2 * sin(p2 + w2)))
            st[led] = pal(heat)
            if heat > hot:
                hot, hottest = heat, led
        p0, p1, p2 = self.stand_flame
        flame = 0.8 * (a0 * sin(p0 + w0) + a1 * sin(p1 + w1) + a2 * sin(p2 + w2))
        c = 0.5 + 0.5 * cos(self.STAND_FLUE - draft)
        c *= c
        st[st100.LOGO] = spark_color(min(1.12, 0.50 + 0.24 * b + flame + 0.8 * roll * c * c))

        pops = self.stand_pops
        if rng.random() < self.STAND_POP_RATE * dt:
            pops.setdefault(rng.choice(st100.BAND), 0.0)
        for led in list(pops):
            age = pops[led] = pops[led] + dt
            if age >= self.POP_T:
                del pops[led]
            else:
                st[led] = toward(st[led], WHITE_HOT, 0.85 * sin(math.pi * age / self.POP_T) ** 2)

        if rng.random() < self.STAND_SPARK_RATE * (1 + 1.5 * b) * dt and len(self.stand_sparks) < 2:
            self.stand_sparks.append([0.0, hottest])
        keep = []
        for s in self.stand_sparks:
            age = s[0] = s[0] + dt
            if age >= self.STAND_SPARK_T:
                continue
            keep.append(s)
            if age < 0.3:                       # leaves its coal with a flash
                e = min(1.0, age / 0.04) * (1.0 - age / 0.3) ** 2
                st[s[1]] = toward(st[s[1]], spark_color(1.3 - age), 0.9 * e)
            x = age - self.STAND_CLIMB
            if x > -0.06:                       # reaches the logo, cooling
                p = max(0.0, x) / (self.STAND_SPARK_T - self.STAND_CLIMB)
                e = min(1.0, (x + 0.06) / 0.06) * (1.0 - p) ** 1.5
                st[st100.LOGO] = toward(st[st100.LOGO], spark_color(1.25 - 0.5 * p), 0.85 * e)
        self.stand_sparks = keep

    # -- the mousepad: the hearth round the desk -------------------------------
    # The long rim is the hearth's glow: deep red at rest, swelling to orange
    # with each breath of the bellows, licking faintly with the flames'
    # slowest tongues. The right end is the hot corner, a step further up the
    # fire, and a wave of heat rolls round the rim to it, slow at rest and
    # hot and quick when the bellows blow. The logo by the mouse is a live
    # coal. The pad answers the mouse: when its logo pops, the coal beside it
    # catches a moment later and the heat runs down the right end; and some
    # of the mouse's sparks fly on off its front to land on the logo with a
    # gold flash that cools down the right end to the corner. Now and then
    # the corner pops on its own. A roar reaches the corner nearest the case
    # first, then the logo, and rolls out along the rim last (it stays
    # orange); an ember escaping by the flue lands on the corner and its glow
    # runs up the right end to the logo.
    PAD_CATCH = 0.5               # share of the mouse's sparks that land on the pad
    PAD_POP_RATE = 0.05           # corner pops per second
    PAD_WEST = 1.4                # rad: the heat wave reaches the right end after the edge

    def render_pad(self, frame, t, dt):
        pad, pal, sin, cos, rng = frame.pad, EMBER_PALETTE, math.sin, math.cos, self.pad_rng
        b = self.bellows(t)
        roar = self.roar_at
        Re, Rr, Rl = (roar(t, EMBER_ROAR_AT['pad-edge']), roar(t, EMBER_ROAR_AT['pad-right']),
                      roar(t, EMBER_ROAR_AT['pad-logo']))
        self.pad_draft = draft = (self.pad_draft + TWO_PI * (0.09 + 0.30 * b + 0.30 * Rr) * dt) % TWO_PI
        roll = 0.08 + 0.20 * b
        ce = 0.5 + 0.5 * cos(draft)
        cr = 0.5 + 0.5 * cos(draft - self.PAD_WEST)
        ce *= ce
        cr *= cr
        (_, f0, a0), (_, f1, a1), _ = self.TONGUES
        w0, w1, _ = self.tph
        lick = 0.3 * self.TONGUE_AMP * (a0 * sin(w0 + 0.4) + a1 * sin(w1 + 2.0))
        g = 0.5 + 0.3 * sin(TWO_PI * t / 3.3) + 0.2 * sin(TWO_PI * t / 5.9 + 2.0)   # dwells dim, glows up
        heat = (0.27 + 0.27 * b + 0.18 * g * g + lick + roll * ce * ce,
                0.50 + 0.30 * b + 0.06 * sin(TWO_PI * t / 2.7 + 1.0) + 0.6 * lick + roll * cr * cr,
                0.56 + 0.30 * b + 0.06 * sin(TWO_PI * t / 1.9 + 0.5) + 0.04 * sin(TWO_PI * t / 4.4))
        if Re > 0.0 or Rr > 0.0 or Rl > 0.0:     # the roar, never past PAD_ROAR_CAP
            heat = tuple(h if h >= cap else min(h + add * r, cap)
                         for h, add, r, cap in zip(heat, self.PAD_ROAR, (Re, Rr, Rl), self.PAD_ROAR_CAP))
        pad[mm700.EDGE] = pal(heat[0])
        pad[mm700.RIGHT] = pal(heat[1])
        pad[mm700.LOGO] = spark_color(heat[2])

        glows = self.pad_glows
        pop = self.mouse_pop
        if pop is not None and (self.pad_heard is None or pop < self.pad_heard):
            glows.append([-0.15, mm700.LOGO, 0.30, 0.85, 0.6, WHITE_HOT])     # the coal beside it catches
            glows.append([-0.45, mm700.RIGHT, 0.35, 1.10, 0.4, spark_color(1.0)])
        self.pad_heard = pop
        seen = self.pad_seen
        for s in self.mouse_sparks:
            if s not in seen and rng.random() < self.PAD_CATCH:
                land = -0.85 * s[1]                 # off the mouse's front as it dies there
                glows.append([land, mm700.LOGO, 0.14, 0.65, 0.85, spark_color(1.2)])
                glows.append([land - 0.25, mm700.RIGHT, 0.25, 0.90, 0.45, spark_color(0.9)])
        self.pad_seen = self.mouse_sparks[:]
        if rng.random() < self.PAD_POP_RATE * dt:
            glows.append([0.0, mm700.RIGHT, 0.35, 0.70, 0.8, WHITE_HOT])
        self._pad_embers(glows, t, dt)

        if glows:
            keep = []
            for gl in glows:
                tau = gl[0] = gl[0] + dt
                if tau < gl[3]:
                    keep.append(gl)
                    if tau > 0.0:
                        pad[gl[1]] = toward(pad[gl[1]], gl[5], gl[4] * swell(tau, gl[2], gl[3]))
            self.pad_glows = keep

    def _pad_embers(self, glows, t, dt):
        """An ember escaping by the flue lands on the corner nearest the case
        (the mouse's sparks' gold flash) and its glow runs up the right end to
        the logo."""
        for e in self.escapes:
            if e["n"] > self.pad_landed:
                self.pad_landed = e["n"]
                tau = t - e["t0"] - self.ESCAPE_WHIP - self.ESCAPE_FLY - dt   # as glows count it
                glows.append([tau, mm700.RIGHT, 0.14, 0.70, 0.85, spark_color(1.15)])
                glows.append([tau - 0.25, mm700.LOGO, 0.25, 0.90, 0.45, spark_color(0.9)])

    # -- the dial rings: the grate and the draft ------------------------------
    # The left knob's ring is a grate of four coals, each breathing on two slow
    # clocks of its own and licking with the flames' tongues, swelling with
    # the bellows as a wave of heat creeps round it. The right knob's is the
    # draft: two arms of hot air spinning round like the flue, as fast as the
    # fans are set to blow. Turning a knob works the bellows: the ring roars
    # hotter the harder it is turned, a gold tongue of flame rides round under
    # the finger with a tail cooling to red behind it, and a quick turn throws
    # sparks. A press pops it: a white-hot flash under the finger that runs
    # round both sides of the ring and cools through gold. A roar reaches them
    # last but the pad's rim and swells them a little (they are never dimmed).
    RING_STOKE = 0.35             # heat a ring gains at full stir
    RING_SPARK_RATE = 8.0         # sparks a second from a knob turned hard
    RING_SPARK_T = 0.3
    RING_POP_REACH = 0.18         # s: a pop's flash reaching the far side

    def render_rings(self, frame, t, dt, dials):
        rings, pal, sin, cos, rng = frame.rings, EMBER_PALETTE, math.sin, math.cos, self.ring_rng
        b = self.bellows(t) + self.ROAR_DESK * self.roar_at(t, EMBER_ROAR_AT['rings'])
        (_, f0, a0), (_, f1, a1), (_, f2, a2) = self.TONGUES
        w0, w1, w2 = self.tph
        amp = self.TONGUE_AMP
        a0, a1, a2 = a0 * amp, a1 * amp, a2 * amp
        for e, dial in enumerate(dials):
            stir = dial.stir
            tongue = spark_color(1.05 + 0.2 * stir)
            ember = spark_color(0.7 + 0.2 * stir)
            pop = dial.pressed if dial.pressed is not None and dial.pressed < self.POP_T else None
            for j, a in enumerate(RING_ANGLE):
                lick = a0 * sin(w0 + 2.1 * j) + a1 * sin(w1 + 1.3 * j + 2.0) + a2 * sin(w2 + 0.7 * j)
                if e == 0:                              # the grate
                    r1, q1, r2, q2 = self.ring_coals[j]
                    g = 0.5 + 0.32 * sin(r1 * t + q1) + 0.18 * sin(r2 * t + q2)
                    c = 0.5 + 0.5 * cos(TWO_PI * (a - 0.06 * t))     # heat creeping clockwise
                    c *= c
                    heat = 0.24 + 0.16 * b + 0.42 * g * g + (0.12 + 0.24 * b) * c * c + 0.3 * lick
                else:                                   # the draft, as fast as the fans
                    arm = 0.5 + 0.5 * cos(2.0 * TWO_PI * (a - 0.6 * dial.whirl))
                    heat = 0.28 + 0.16 * b + 0.40 * arm * arm + 0.3 * lick
                color = spark_color(max(0.0, min(1.0, heat)) + self.RING_STOKE * stir)
                head, trail = dial.ride(a)
                if trail > 0.0:
                    color = toward(color, ember, 0.8 * trail)
                if head > 0.0:
                    color = toward(color, tongue, head)
                if pop is not None:                     # runs round from under the finger
                    d = abs((a - dial.angle + 0.5) % 1.0 - 0.5)
                    age = pop - 2.0 * d * self.RING_POP_REACH
                    if age > 0.0:
                        w = 0.9 * min(1.0, age / 0.04) * (1.0 - pop / self.POP_T) ** 1.5
                        color = toward(color, spark_color(1.3 - 0.9 * pop / self.POP_T), w)
                rings[4 * e + j] = color
            if (rng.random() < self.RING_SPARK_RATE * stir * min(1.0, abs(dial.spin)) * dt
                    and len(self.ring_sparks) < 4):
                self.ring_sparks.append([0.0, e, rng.randrange(len(RING_ANGLE))])
        keep = []
        for spark in self.ring_sparks:
            age = spark[0] = spark[0] + dt
            if age < self.RING_SPARK_T:
                keep.append(spark)
                i = 4 * spark[1] + spark[2]
                env = min(1.0, age / 0.03) * (1.0 - age / self.RING_SPARK_T) ** 2
                rings[i] = toward(rings[i], spark_color(1.3 - age), 0.9 * env)
        self.ring_sparks = keep

    # -- the deck keys: a window onto the fire ----------------------------------
    # The six free keys show the case: the columns are its front, side and rear,
    # the rows its top and bottom (the shortcut row stands where the middle fans
    # would be). Keys 0 and 1 are the front and side columns' top fans, banked
    # red; 6 and 7 their bottom fans, hot orange; 2 the flue, pulsing as its
    # arms pass; 8 the coal bed, crackling with it. Each breathes with the
    # bellows and a slow coal clock of its own and licks with the slowest
    # tongue, gently. A spark lights the key of the fan it is in (the bottom
    # one as it darts through, the top one as it hangs there), and a roar lights
    # the bottom row, then the top. Painted through a KeyPainter (at most 2 keys
    # a frame, 60 a second); a spark's flick goes in KEY_LEVELS steps.
    KEY_WINDOW = {0: ("front", 0.18), 1: ("side", 0.18), 2: ("flue", None),
                  6: ("front", 0.82), 7: ("side", 0.82), 8: ("coal", None)}
    KEY_LICK = 0.12               # of the slowest tongue's swing
    KEY_FLUE = 0.14               # the flue key's pulse as an arm passes (the fan's is 0.52)
    KEY_ROW_S = 0.2               # s: a roar reaches the top row after the bottom one
    KEY_REACH = 0.12              # case units: a spark this near lights the key
    KEY_LEVELS = 4
    KEY_CRACK = (0.04, 0.3, 0.5)  # s rise, s length, weight of the coal key's flick for a burst

    def render_deck(self, frame, t, dt):
        pal, sin, cos = EMBER_PALETTE, math.sin, math.cos
        b = self.bellows(t)
        at = EMBER_ROAR_AT['keys']
        rows = (self.roar_at(t, at + self.KEY_ROW_S), self.roar_at(t, at))   # top row, bottom row
        (fy, _, a0), _, _ = self.TONGUES
        lick = self.KEY_LICK * self.TONGUE_AMP * a0
        w0, cap, levels = self.tph[0], self.ROAR_CAP, self.KEY_LEVELS
        stoke = self.STOKE_LIFT * self.stoke
        want = {}
        for k in DECK_KEYS:
            what, y = self.KEY_WINDOW[k]
            R = rows[DECK_GRID[k][1]]
            r1, q1, r2, q2 = self.deck_coals[k]
            g = 0.08 * (0.32 * sin(r1 * t + q1) + 0.18 * sin(r2 * t + q2))   # its own coal clock
            if what == "flue":
                arm = 0.5 + 0.5 * cos(2.0 * self.flue_spin)    # an arm at the top of the fan
                color = pal(0.22 + self.KEY_FLUE * arm + 0.12 * b + g + 0.25 * R)
            elif what == "coal":
                color = pal(min(0.56 + 0.15 * b + g + 0.22 * R, cap))
                crack = max((flash(t - s, *self.KEY_CRACK[:2]) for s in self.bursts), default=0.0)
                if crack > 0.0:
                    color = toward(color, spark_color(self.CRACKLE_HEAT),
                                   self.KEY_CRACK[2] * round(crack * 3) / 3)
            else:
                u = max(0.0, min(1.0, (y - 0.07) / 0.86))
                h = (0.11 + 0.62 * u ** 1.3 + (0.05 + 0.12 * u) * b + g
                     + lick * sin(TWO_PI * fy * y + (2.1 if what == "side" else 0.0) + w0))
                x = h + R * (0.06 + 0.22 * (1.0 - u)) + stoke
                color = pal(x if x <= cap else h if h > cap else cap)
                hot = 0.0
                for s in self.sparks:               # the spark in this fan, if any
                    if s["col"] == what and s["age"] > 0.0:
                        d = abs(s["y"] - y)
                        if d < self.KEY_REACH:
                            hot = max(hot, s["env"] * (1.0 - d / self.KEY_REACH))
                if hot > 0.0:
                    color = toward(color, spark_color(1.1), 0.85 * round(hot * levels) / levels)
            want[k] = tuple(0.0 if c <= 0.0 else c if c >= 4.0 else 4.0 for c in color)
        self.key_painter.show(frame, want, dt)


FLY = (175, 255, 20)               # firefly light: chartreuse
STAR = (120, 145, 255)
MOON = (93, 107, 158)
MOON_HALO = (22, 30, 95)
SHEEN = (34, 70, 0)                # wind combing the grass
FIREFLY_METEOR = (140.0, 165.0, 255.0)  # a shooting star: STAR a little toward white, never white
# where the swarm's light reaches the mousepad's long rim on average: halfway
# between its front-right corner and its far end (PLACES), so the rim lights
# after the corner and the logo
FIREFLY_PAD_RUN = tuple((a + b) / 2.0 for a, b in zip(PLACES['pad-right'], PLACES['pad-edge']))


class Firefly(Painter):
    """A summer night meadow whose fireflies learn to flash together. The
    case by height: night sky with twinkling stars on the top fans, the moon
    on the rear exhaust (now and then a cloud or a thin veil drifts across
    it, never the same twice, its edge lit by the moon), a dark treeline on
    the middle fans, meadow grass along the bottom combed by gusts of wind.
    Fourteen fireflies wander the lower fans, each flashing on its own clock:
    a soft 0.6 s glow drawing a little J, a dip and a climb. Every flash
    nudges the others' clocks once its light reaches them (pulse-coupled
    oscillators, as real synchronous fireflies are), and that coupling comes
    and goes over 80 s: scattered twinkling -> flashes clustering -> waves of
    light rolling across the case in unison -> drifting apart again. In the
    middle of the waves the swarm flashes in trains of two or three quick
    pulses, as Photinus carolinus does at its peak. Nothing is scripted — a
    wave starts wherever the first firefly of it happens to be. Every 20-55 s
    a shooting star crosses the top fans. The desk is more of the meadow,
    where the case view draws it (PLACES), each light with fireflies of its
    own that join the waves as their light reaches them; a knob's press is a
    penlight the meadow answers."""

    palette = staticmethod(FIREFLY_PALETTE)
    RAM = ((0x00, 0x8C, 0x28), (0x9C, 0xFF, 0x10))        # leaf, firefly

    COUNT = 14
    PERIOD = (2.9, 3.9)           # natural flash periods, s
    FLASH_T = 0.6
    REACT_S = 0.1                 # reaction time to a neighbour's flash
    REACH = 0.9                   # case units/s the nudge travels: waves, not a blink
    KICK = 0.08                   # largest phase nudge per flash at full coupling
    CYCLE = 80.0                  # s: scattered -> converging -> waves -> apart
    CYCLE_START = 14.0            # first convergence ~12 s after selecting
    WANDER = 0.3                  # chance a firefly moves to a nearby fan per flash
    # where they live: mostly low over the grass, fewer by the trees, a few
    # up high, none on the moon
    HOMES = {2: 3, 4: 3, 6: 3, 5: 3, 3: 3, 17: 3, 13: 3, 16: 2, 18: 2, 14: 1, 15: 1}
    # The desk is where the case view draws it (PLACES): the headset stand out
    # in front of the case, the mousepad, the mouse and the deck behind it. A
    # flash is seen there once its light has come this many metres a second
    # from its fan, so each wave reaches the stand first, then the pad's
    # corner, the mouse, the keys and the dials, and the pad's logo and long
    # rim last; a knob's penlight reaches the case the same way.
    DESK_MPS = 1.4

    def __init__(self):
        self.night = [NIGHT_FIELD(l.y) for l in LEDS]
        for led in FAN_LEDS[1]:
            self.night[led.i] = MOON_HALO if led.outer else MOON
        self.stars = [(led.i, TWO_PI * random.uniform(0.04, 0.11), random.uniform(0.0, TWO_PI))
                      for ch in (14, 15) for led in FAN_OUTER[ch]]
        self.grass = [(led.i, TWO_PI * 2.0 * led.x) for led in LEDS if led.y > 0.66]
        self.near = {ch: [c for c in self.HOMES if c != ch and
                          math.hypot(FANS[c][2] - FANS[ch][2], FANS[c][3] - FANS[ch][3]) < 0.45]
                     for ch in self.HOMES}
        homes = list(self.HOMES)
        weights = [self.HOMES[c] for c in homes]
        self.flies = []
        for _ in range(self.COUNT):
            fly = {"phase": random.random(), "period": random.uniform(*self.PERIOD),
                   "fan": random.choices(homes, weights)[0], "flash": None}
            self._perch(fly)
            self.flies.append(fly)
        self.kicks = []           # heap of (due t, firefly index, phase nudge)
        self.t0 = None
        # the middle of PERIOD, so it lands inside the waves rather than trailing them;
        # its own random stream, so the fans' draws stay as they were
        self.mouse_fly = {"phase": random.Random().random(), "period": sum(self.PERIOD) / 2,
                          "flash": None}
        self.mouse_kicks = []     # heap of (due t, phase nudge)
        # the headset stand: its own random stream too
        rng = self.stand_rng = random.Random()
        self.stand_band = []      # (led, x across the base, y toward the front, grass)
        for led, tuft in zip(st100.BAND, self.STAND_TUFTS):
            a = TWO_PI * st100.ANGLE[led]
            x, y = math.sin(a), -math.cos(a)
            grass = NIGHT_FIELD(0.5 + 0.24 * (1.0 + y))       # the treeline's teal at the back
            self.stand_band.append((led, x, y, (grass[0] * tuft, grass[1] * tuft, grass[2] * tuft)))
        self.stand_flies = [{"phase": rng.random(), "period": period, "flash": None,
                             "at": rng.random(), "dir": rng.choice((-1, 1)), "high": False}
                            for period in self.STAND_PERIODS]
        self.stand_kicks = []     # heap of (due t, phase nudge)
        self.stand_wind = rng.uniform(0.0, TWO_PI)
        # the mousepad: the swarm's light reaching each of its lights, smoothed
        # twice on the way (PAD_LIGHTS)
        self.pad_lit = {led: [0.0] * len(taus) for led, _, taus in self.PAD_LIGHTS}
        self.pad_worm = 0.0       # the mouse's firefly's light, as the logo sees it
        # the dial rings: their own random stream too
        rng = self.ring_rng = random.Random()
        self.ring_grass = []      # per ring, per LED: (x across the knob, y toward the owner, grass)
        for tufts in self.RING_TUFTS:
            ring = []
            for a, tuft in zip(RING_ANGLE, tufts):
                x, y = math.sin(TWO_PI * a), -math.cos(TWO_PI * a)
                grass = NIGHT_FIELD(0.5 + 0.24 * (1.0 + y))   # the treeline's teal at the back
                ring.append((x, y, (grass[0] * tuft, grass[1] * tuft, grass[2] * tuft)))
            self.ring_grass.append(ring)
        self.ring_flies = [{"phase": rng.random(), "period": period, "flash": None,
                            "at": rng.random(), "dir": rng.choice((-1, 1))}
                           for period in self.RING_PERIODS]
        self.ring_kicks = []      # heap of (due t, phase nudge)
        self.ring_wind = [rng.uniform(0.0, TWO_PI), rng.uniform(0.0, TWO_PI)]
        self.ring_flickers = []   # [age, ring, angle, life]

        # -- Each of these features draws from its own stream, made
        # here after every stream above, so those keep their seeds (the tests
        # and the lab seed unseeded streams in the order they are made).
        for fly in self.flies:
            fly["veer"], fly["from"], fly["leds"] = 0.0, None, FAN_LEDS[fly["fan"]]
        for fly in (self.mouse_fly, *self.stand_flies, *self.ring_flies):
            fly["n"] = 1
        self._uncrowd()
        self.flashes = []         # (t, fan, pulses) of the swarm's flashes lately: the pad's light
        self.fly_n = [1] * self.COUNT       # pulses in each firefly's flash (_climax)
        self.sync, self.wave_t, self.wave_n = 0.0, -1e9, 1
        self.calls = []           # heap of (due t, firefly index, advance): a knob's penlight reaching it
        self.mouse_calls, self.stand_calls, self.deck_calls = [], [], []     # heaps of (due t, advance)
        self.pad_reach = {(led, ch): travel(ch, place) / self.PAD_MPS
                          for led, place, _ in self.PAD_LIGHTS for ch in self.HOMES}
        # each flash's light on the pad, as much for a train as for a soft glow
        dose = [sum(self.train(k * 1e-3, n) for k in range(1000)) for n in range(self.TRAIN_MAX + 1)]
        self.pad_share = [1.0] + [dose[1] / x for x in dose[1:]]
        self.flight_rng = random.Random()       # the J-stroke's sideways drift
        self.cloud_rng = random.Random()        # clouds and veils over the moon
        self.cloud_ev = self.next_cloud = self.cloud_kind = None
        self.meteor_rng = random.Random()       # shooting stars
        self.meteor = self.next_meteor = self.last_meteor = None
        rng = random.Random()                   # how each star twinkles
        self.twinkle = [(TWO_PI * rng.uniform(*self.TWINKLE_HZ), TWO_PI * rng.uniform(*self.TWINKLE_SLOW_HZ),
                         rng.uniform(0.0, TWO_PI), rng.uniform(0.0, TWO_PI)) for _ in self.stars]
        self.wheel_rng = random.Random()        # the mouse wheel's star
        self.wheel = self.next_wheel = None
        rng = self.deck_rng = random.Random()   # the deck keys' fireflies
        self.deck_flies = [{"phase": rng.random(), "period": period, "flash": None, "blink": False,
                            "key": key, "to": None}
                           for period, key in zip(self.KEY_PERIODS, self.KEY_START)]
        self.deck_kicks = []      # heap of (due t, phase nudge)
        self.deck_wind = rng.uniform(0.0, TWO_PI)
        self.deck_row, self.deck_rank, self.deck_last, self.deck_free = 0, 0, -1e9, -1e9
        self.keys = KeyPainter()
        # the desk lights that take up the swarm's flashes: (PLACES name, its kicks)
        self.desk_kicks = (('stand', self.stand_kicks), ('mouse', self.mouse_kicks),
                           ('keys', self.deck_kicks), ('rings', self.ring_kicks))

    @staticmethod
    def gust(t):
        """0.1..1: the wind combing the grass, in slow irregular gusts."""
        return 0.55 + 0.45 * math.sin(TWO_PI * t / 17.0) * math.sin(TWO_PI * t / 7.3 + 0.4)

    def coupling(self, t):
        c = (t - self.t0 + self.CYCLE_START) % self.CYCLE
        return self.KICK * (smoothstep((c - 26.0) / 12.0) - smoothstep((c - 62.0) / 6.0))

    def _wander(self, ch):
        """A nearby fan, accepted so that over time the fireflies stay spread
        as HOMES says (Metropolis) instead of piling onto the fan with the
        most neighbours, and never onto a fan that already has CROWD (both
        draws are made either way, so the fans' random stream is unchanged)."""
        c = random.choice(self.near[ch])
        accept = (self.HOMES[c] * len(self.near[ch])) / (self.HOMES[ch] * len(self.near[c]))
        return c if random.random() < accept and not self._crowded(c) else ch

    def _perch(self, fly):
        led = random.choice(FAN_LEDS[fly["fan"]])
        fly["x"], fly["y"] = led.x, led.y

    # -- the soft flash and the climax's trains --------------------------------
    # A flash is the soft 0.6 s glow, or at the peak of the waves a train of
    # TRAIN_MAX quick pulses TRAIN_GAP apart, each rising over TRAIN_RISE (no
    # shorter: 36 fps would show it as a hard on/off). The trains build from
    # single glows (TRAIN_UP) and relax back (TRAIN_DOWN), about 12 s in the
    # middle of the ~30 s the swarm is locked, and only once it is really in
    # step (TRAIN_SYNC on its order parameter). Each wave's first flash sets
    # its count for the whole wave, one pulse more or less than the wave
    # before, and starts its beat: every
    # train of the wave waits dark for the next beat (TRAIN_GAP apart from
    # the first flash), so all the lit fireflies blink in unison as the wave
    # rolls on; the desk's fireflies take the same count and beat a little
    # later.
    TRAIN_GAP = 0.30              # s from one pulse to the next
    TRAIN_PULSE = 0.20            # s each pulse lasts
    TRAIN_RISE = 0.09             # s each pulse rises
    TRAIN_MAX = 3
    TRAIN_UP = (44.0, 6.0)        # where in the cycle (coupling's c) they build, over how long
    TRAIN_DOWN = (52.0, 6.0)      # where they relax back, over how long
    TRAIN_SYNC = (0.75, 0.15)     # smoothed order parameter: trains from the first, fully at the sum
    TRAIN_SYNC_S = 1.5            # s: its smoothing
    WAVE_S = 1.2                  # s: a flash this soon after a wave's first is part of that wave
    DESK_WAVE_S = 2.5             # s: a desk flash this soon after a wave's first follows it

    @classmethod
    def glow(cls, p):
        """The soft flash, 0..1..0 as p goes 0 -> 1 over FLASH_T."""
        return smoothstep(p / 0.18) if p < 0.18 else (1.0 - (p - 0.18) / 0.82) ** 2.2

    @classmethod
    def train_len(cls, n):
        """s a flash of n pulses lasts (n = 1: the soft glow)."""
        return cls.FLASH_T if n <= 1 else cls.TRAIN_GAP * (n - 1) + cls.TRAIN_PULSE

    @classmethod
    def train(cls, a, n, window=0.0):
        """A flash of n pulses, `a` s on: 0..1. The pulses are averaged over
        `window` s (the device's frame interval), so a light that shows only
        every few fan frames still carries each one; the soft glow is not."""
        if n <= 1:
            return cls.glow(a / cls.FLASH_T) if 0.0 < a < cls.FLASH_T else 0.0
        i = int(a / cls.TRAIN_GAP)
        env = 0.0
        for k in (i - 1, i):
            if 0 <= k < n:
                env += flash(a - k * cls.TRAIN_GAP, cls.TRAIN_RISE, cls.TRAIN_PULSE, 2.0, window)
        return env

    def _climax(self, dt):
        """How in step the swarm is (its order parameter, smoothed): the
        trains wait for it."""
        x = y = 0.0
        for fly in self.flies:
            a = TWO_PI * fly["phase"]
            x += math.cos(a)
            y += math.sin(a)
        r = math.hypot(x, y) / self.COUNT
        self.sync += (r - self.sync) * (1.0 - math.exp(-dt / self.TRAIN_SYNC_S))

    def _pulses(self, t):
        """Pulses in a wave starting now: 1 outside the climax."""
        c = (t - self.t0 + self.CYCLE_START) % self.CYCLE
        (up, rise), (down, fall), (lo, span) = self.TRAIN_UP, self.TRAIN_DOWN, self.TRAIN_SYNC
        peak = smoothstep((c - up) / rise) - smoothstep((c - down) / fall)
        peak *= smoothstep((self.sync - lo) / span)
        return 1 + int(round((self.TRAIN_MAX - 1) * peak))

    def _desk_n(self, t):
        """Pulses for a desk firefly's flash starting now: the last wave's, a
        beat later."""
        return self.wave_n if t - self.wave_t < self.DESK_WAVE_S else 1

    def _on_beat(self, t, n):
        """When a flash of n pulses due at t starts: on the current wave's
        next beat (n = 1, the soft glow: at once)."""
        if n <= 1 or t - self.wave_t >= self.DESK_WAVE_S:
            return t
        return self.wave_t + math.ceil((t - self.wave_t) / self.TRAIN_GAP - 1e-9) * self.TRAIN_GAP

    def render(self, frame, t, dt):
        if self.t0 is None:
            self.t0 = t
        buf, sin = frame.buf, math.sin
        buf[:] = self.night
        self._stars(buf, t)
        self._clouds(t)
        self._moon(buf, t)
        self._meteors(frame, t, dt)

        gust = self.gust(t)
        for i, xp in self.grass:
            s = 0.5 + 0.5 * sin(xp - 1.6 * t)   # crests roll front -> rear
            w = gust * s * s * s
            r, g, b = buf[i]
            buf[i] = (r + SHEEN[0] * w, g + SHEEN[1] * w, b + SHEEN[2] * w)

        self._penlight(frame.dials, t)
        self._climax(dt)
        self._fireflies(frame, t, dt)

    # -- the sky: stars that twinkle -------------------------------------------
    # Each star swells up now and then (sin > 0.96 on its own slow clock), and
    # while it is up it shimmers, as starlight does through moving air: a
    # quick flicker (TWINKLE_HZ) beating against a slower one, TWINKLE of its
    # light either way round 1 - TWINKLE, so it never outshines the plain
    # star and never reads as a fault. TWINKLE = 0 is the one line that turns
    # it all off: the stars swell smoothly and the mouse wheel's star
    # glints on a plain 14.3 s beat (_wheel_star).
    TWINKLE = 0.25
    TWINKLE_HZ = (4.0, 7.0)
    TWINKLE_SLOW_HZ = (1.3, 2.7)

    def _stars(self, buf, t):
        sin, k = math.sin, self.TWINKLE
        for (i, rate, ph), (f1, f2, p1, p2) in zip(self.stars, self.twinkle):
            s = sin(rate * t + ph)
            if s > 0.96:
                w = ((s - 0.96) / 0.04) ** 2 * 0.55 * (1.0 - k + k * sin(f1 * t + p1) * sin(f2 * t + p2))
                r, g, b = buf[i]
                buf[i] = (r + STAR[0] * w, g + STAR[1] * w, b + STAR[2] * w)

    # -- the moon: clouds and veils that never repeat ----------------------------
    # A dense cloud (5-9 s across, dimming the moon 45-80 %) comes after 8-21 s
    # of clear moon, mostly drifting the usual way and now and then the other.
    # One time in four a thin veil (10-16 s, 20-35 %) comes between two of
    # them instead, with only 2-6 s of clear moon either side (a veil fills a
    # gap, it does not make a longer one), so the moon is still no more of the
    # time than under the one cloud every 29 s (CLOUD_OLD), nor for much longer. As a
    # cloud's leading edge nears the moon the halo's LEDs on that side
    # brighten a little before they darken: the moon lighting its edge. The
    # mouse's and stand's moons and the shadows on the stand's band and the
    # pad read the same cloud (cloud(), cloud_shape()).
    CLOUD_FIRST = (8.0, 20.0)     # s after selecting before the first
    CLOUD_GAP = (8.0, 21.0)       # s of clear moon between two
    CLOUD_VEIL = 0.25             # chance the next is a veil (never two running)
    CLOUD_VEIL_GAP = (2.0, 6.0)   # s of clear moon either side of a veil
    CLOUD_DENSE = ((5.0, 9.0), (0.45, 0.8), (0.025, 0.05))     # s across, how much it dims, how wide
    CLOUD_THIN = ((10.0, 16.0), (0.2, 0.35), (0.06, 0.09))     # a veil's
    CLOUD_BACK = 0.25             # chance it drifts the other way
    CLOUD_LINING = 0.35           # toward MOON at the edge of the densest cloud (0.8)
    CLOUD_EDGE = 0.15             # of its crossing: it thickens over the first, thins over the last
    CLOUD_OLD = (0.7, 0.035, 1, 0.0)    # the one cloud every 29 s, while _clouds() is off

    def _clouds(self, t):
        """Decides the clouds, once a frame (render runs before every desk
        hook): as one ends, what comes next and after how long."""
        rng = self.cloud_rng
        if self.next_cloud is None:
            self.next_cloud, self.cloud_kind = t + rng.uniform(*self.CLOUD_FIRST), self.CLOUD_DENSE
        ev = self.cloud_ev
        if ev is not None and t - ev[0] >= ev[1]:
            ev = self.cloud_ev = None
            veil = self.cloud_kind is self.CLOUD_THIN           # the one that has just gone
            if not veil and rng.random() < self.CLOUD_VEIL:
                self.cloud_kind = self.CLOUD_THIN
            else:
                self.cloud_kind = self.CLOUD_DENSE
            short = veil or self.cloud_kind is self.CLOUD_THIN
            self.next_cloud = t + rng.uniform(*(self.CLOUD_VEIL_GAP if short else self.CLOUD_GAP))
        if ev is None and t >= self.next_cloud:
            dur, depth, width = self.cloud_kind
            self.cloud_ev = (t, rng.uniform(*dur), rng.uniform(*depth), rng.uniform(*width),
                             -1 if rng.random() < self.CLOUD_BACK else 1)

    def cloud(self, t):
        """0..1 while a cloud crosses the moon, 1 or more between them."""
        if self.next_cloud is None:             # _clouds() off: 7 s of every 29
            return ((t - self.t0) % 29.0) / 7.0
        ev = self.cloud_ev
        return (t - ev[0]) / ev[1] if ev is not None else 1.5

    def cloud_shape(self, c):
        """(how much it dims, how wide, which way, its lit edge) of the cloud
        crossing now, c = cloud(t) of the way across: it thickens over the
        first CLOUD_EDGE and thins away over the last, so nothing it shades
        steps where it starts or ends."""
        ev = self.cloud_ev
        if ev is None:
            return self.CLOUD_OLD
        fade = smoothstep(c / self.CLOUD_EDGE) * smoothstep((1.0 - c) / self.CLOUD_EDGE)
        return ev[2] * fade, ev[3], ev[4], self.CLOUD_LINING * ev[2] / 0.8 * fade

    def _moon(self, buf, t):
        c = self.cloud(t)
        if c >= 1.0:
            return
        depth, width, way, lining = self.cloud_shape(c)
        exp, mx = math.exp, FANS[1][2]
        xc = mx - 0.07 + 0.14 * (c if way > 0 else 1.0 - c)
        lit = lining * exp(-((xc - mx) / 0.05) ** 2)       # its edge lit only near the moon
        lead = xc + way * 1.3 * width
        for led in FAN_LEDS[1]:
            col = buf[led.i]
            if lit > 0.004 and led.outer:
                col = toward(col, MOON, lit * exp(-((led.x - lead) / (0.6 * width)) ** 2))
            k = 1.0 - depth * exp(-((led.x - xc) / width) ** 2)
            buf[led.i] = (col[0] * k, col[1] * k, col[2] * k)

    # -- shooting stars ----------------------------------------------------------
    # Every 20-55 s (its own stream, never on a beat) a blue-white streak arcs
    # over the top of the front-top fan, hops to the side-top fan and arcs over
    # it, then over the moon's halo, burning out there; 40 % of them run the
    # other way, from the moon. Each arc is a motion-blurred comet round the
    # top of the ring (ring_comet), so it streaks at 36 fps as at 95. It waits
    # while a wave of fireflies is flashing, and a firefly flashing on a fan it
    # crosses outshines it there (the two lights mixed read as white). A
    # heartbeat after it burns out the
    # desk echoes it: the mouse wheel's star flares, and a spot laps each dial
    # ring, the right one first.
    METEOR_FIRST = (10.0, 25.0)   # s after selecting before the first
    METEOR_GAP = (20.0, 55.0)     # s between two
    METEOR_FANS = (14, 15, 1)     # front to rear
    METEOR_BACK = 0.4             # chance it runs rear to front
    METEOR_ARC = math.radians(100.0)    # either side of 12 o'clock, over each fan
    METEOR_FAN_T = 0.18           # s over each fan: each LED it passes lights over ~30 ms
    METEOR_HOP = 0.04             # s from one fan to the next
    METEOR_LIFE = (0.05, 0.36, 0.30)    # s it flares up over, burns before fading, fades over
    METEOR_HALO = 0.8             # its light over the moon's halo
    METEOR_WAIT = 1.0             # s it waits while a wave flashes
    METEOR_ECHO_MPS = 2.0         # m/s its echo comes to the desk from where it burnt out
    WHEEL_FLARE = (0.07, 0.4, 0.85)     # the wheel's star: s rising (as a train's pulse), s long, toward it
    RING_LAP = (0.36, 0.06, 0.5)  # s a lap takes, s the left ring trails the right, at most toward it

    def _meteors(self, frame, t, dt):
        rng = self.meteor_rng
        if self.next_meteor is None:
            self.next_meteor = t + rng.uniform(*self.METEOR_FIRST)
        m = self.meteor
        if m is None:
            if t < self.next_meteor:
                return
            if self.coupling(t) >= 0.5 * self.KICK and self.flashes and t - self.flashes[-1][0] < 0.8:
                self.next_meteor = t + self.METEOR_WAIT
                return
            fans = self.METEOR_FANS[::-1] if rng.random() < self.METEOR_BACK else self.METEOR_FANS
            m = self.meteor = self.last_meteor = (t, fans)
        start, fans = m
        age, span = t - start, self.METEOR_FAN_T + self.METEOR_HOP
        if age >= len(fans) * span:
            self.meteor = None
            self.next_meteor = t + rng.uniform(*self.METEOR_GAP)
            return
        rise, burn, out = self.METEOR_LIFE
        life = smoothstep(age / rise) * (1.0 - smoothstep((age - burn) / out))
        way = 1.0 if fans[0] == self.METEOR_FANS[0] else -1.0
        arc, ft = self.METEOR_ARC, self.METEOR_FAN_T
        lit = {}                                # each fan's brightest firefly (last frame's)
        for j, fly in enumerate(self.flies):
            a = fly["flash"]
            if a is not None and a > 0.0:
                env = self.train(a, self.fly_n[j])
                for ch in (fly["fan"],) if fly["from"] is None else (fly["fan"], fly["from"][0]):
                    lit[ch] = max(lit.get(ch, 0.0), env)
        for k, ch in enumerate(fans):
            u = age - k * span                  # s since it came over fan ch
            if -0.03 < u < ft + 0.06:           # it comes in from below the edge and goes on past it
                w = life * smoothstep((u + 0.03) / 0.05) * (1.0 - smoothstep((u - ft + 0.01) / 0.06))
                w *= 1.0 - lit.get(ch, 0.0)
                if ch == 1:
                    w *= self.METEOR_HALO
                if w > 0.003:
                    ring_comet(self, frame, ch, way * arc * (2.0 * u / ft - 1.0), FIREFLY_METEOR,
                               gain=1.5, width=0.32, tail=0.9, speed=way * 2.0 * arc / ft, dt=dt,
                               occlude=0.8, wmul=w)

    def _meteor_echo(self, place):
        """s the last shooting star's echo reaches a desk place, or None."""
        m = self.last_meteor
        if m is None:
            return None
        start, fans = m
        return (start + len(fans) * (self.METEOR_FAN_T + self.METEOR_HOP)
                + travel(fans[-1], place) / self.METEOR_ECHO_MPS)

    # -- call and answer: a knob's press is a penlight -----------------------------
    # The ring flashes all its fireflies at a press, and the meadow
    # sees it. Its light reaches each case firefly (nearest first, DESK_MPS)
    # and, CALL_REACT_S later, brings its next flash nearer: CALL_ADVANCE of
    # a cycle within CALL_NEAR, less further off as the light falls with the
    # square of the distance. Those close to flashing answer at once: a few,
    # the low ones by the desk first, 0.8-1.1 s after the press. In the waves
    # a press sets the next wave off early, from the desk's side of the case.
    # The keys, the mouse and the stand hear it too.
    CALL_ADVANCE = 0.35
    CALL_NEAR = 0.75              # m: the whole advance this near the knob
    CALL_REACT_S = 0.2            # s more than REACT_S: a penlight is answered, not caught up with

    def _call(self, place):
        """(s after the press, phase advance) of the penlight at a fan or place."""
        d = travel('rings', place)
        return (self.REACT_S + self.CALL_REACT_S + d / self.DESK_MPS,
                self.CALL_ADVANCE * min(1.0, (self.CALL_NEAR / d) ** 2) if d > 0.0 else self.CALL_ADVANCE)

    def _penlight(self, dials, t):
        for dial in dials:
            if dial.pressed != 0.0:             # 0.0 on the frame of the press
                continue
            for j, fly in enumerate(self.flies):
                due, advance = self._call(fly["fan"])
                heapq.heappush(self.calls, (t + due, j, advance))
            for place, calls in (('keys', self.deck_calls), ('mouse', self.mouse_calls),
                                 ('stand', self.stand_calls)):
                due, advance = self._call(place)
                heapq.heappush(calls, (t + due, advance))

    def _answer(self, t):
        calls = self.calls
        while calls and calls[0][0] <= t:
            _, j, advance = heapq.heappop(calls)
            self.flies[j]["phase"] += advance

    @staticmethod
    def _lit(fly):
        """True while a firefly's flash shows. Knobs pressed fast can bring
        its next flash due before this one ends; it then waits for it, so no
        flash is cut short (with no press a clock never comes round mid-flash:
        the nudges only hold a flashing firefly back)."""
        a = fly["flash"]
        return a is not None and a > 0.0

    def _answer_desk(self, calls, flies, t):
        while calls and calls[0][0] <= t:
            _, advance = heapq.heappop(calls)
            for fly in flies:
                fly["phase"] += advance

    # -- flight: a real J-stroke, a glide-off for wanderers, no crowded fans -------
    # Each soft flash dips a little and then climbs about a LED as it fades
    # (J_DIP, J_CLIMB), drifting a little sideways (VEER, its own stream); a
    # train's pulses each sit a little higher. A firefly that moves to another
    # fan while the swarm is scattered glides off toward it as its light dies,
    # over the gap between the fans. No fan holds more than CROWD.
    J_DIP = 0.014                 # case units down first
    J_TURN = 0.3                  # of the flash: where it turns up
    J_CLIMB = 0.08                # case units up by the end
    VEER = 0.02                   # case units sideways at most
    GLIDE_FROM = 0.15             # of the flash: it leaves its old perch from here
    CROWD = 3                     # fireflies on one fan at most: more blink as one bright ring

    def _crowded(self, ch):
        return sum(f["fan"] == ch for f in self.flies) >= self.CROWD

    def _uncrowd(self):
        """Fireflies placed more than CROWD to a fan at the start move to the
        emptiest fan nearby (or, with none, the emptiest anywhere they live),
        onto a LED picked without a random draw, so the fans' random stream
        stays as it was."""
        for j, fly in enumerate(self.flies):
            ch = fly["fan"]
            if sum(f["fan"] == ch for f in self.flies) <= self.CROWD:
                continue
            room = ([c for c in self.near[ch] if not self._crowded(c)]
                    or [c for c in self.HOMES if not self._crowded(c)])
            if room:
                c = min(room, key=lambda c: (sum(f["fan"] == c for f in self.flies), -self.HOMES[c],
                                             math.hypot(FANS[c][2] - FANS[ch][2],
                                                        FANS[c][3] - FANS[ch][3]), c))
                leds = FAN_LEDS[c]
                led = leds[int(hashf(j, 11) * len(leds))]
                fly["fan"], fly["x"], fly["y"], fly["leds"] = c, led.x, led.y, leds

    def _take_off(self, fly, was, t):
        """At a flash's start: its sideways drift, and where it glides from."""
        fly["veer"] = self.flight_rng.uniform(-self.VEER, self.VEER)
        if was[0] != fly["fan"] and self.coupling(t) < 0.5 * self.KICK:
            fly["from"], fly["leds"] = was, FAN_LEDS[was[0]] + FAN_LEDS[fly["fan"]]
        else:
            fly["from"], fly["leds"] = None, FAN_LEDS[fly["fan"]]

    def _stroke(self, fly, a, n):
        """Where a firefly's light is, `a` s into its flash of n pulses."""
        if n > 1:
            i = min(n - 1, int(a / self.TRAIN_GAP))
            q = min(1.0, (a - i * self.TRAIN_GAP) / self.TRAIN_PULSE)
            return fly["x"], fly["y"] + 0.010 - 0.02 * i - 0.012 * q
        p = a / self.FLASH_T
        if p < self.J_TURN:
            dy = self.J_DIP * math.sin(math.pi * p / self.J_TURN)
        else:
            dy = -self.J_CLIMB * ((p - self.J_TURN) / (1.0 - self.J_TURN)) ** 1.2
        x, y = fly["x"] + fly["veer"] * p, fly["y"] + dy
        src = fly["from"]
        if src is not None:
            g = 1.0 - smoothstep((p - self.GLIDE_FROM) / (1.0 - self.GLIDE_FROM))
            x += (src[1] - fly["x"]) * g
            y += (src[2] - fly["y"]) * g
        return x, y

    def _fireflies(self, frame, t, dt):
        flies = self.flies
        for fly in flies:
            fly["phase"] += dt / fly["period"]
        while self.kicks and self.kicks[0][0] <= t:
            _, j, nudge = heapq.heappop(self.kicks)
            # a flash seen late in the cycle hurries the clock, one seen
            # early holds it back — both pull toward flashing together (a
            # forward-only nudge just speeds everyone up and never locks)
            ph = flies[j]["phase"]
            flies[j]["phase"] = max(0.0, ph - nudge * math.sin(TWO_PI * ph))
        self._answer(t)
        eps = self.coupling(t)
        flashes = self.flashes
        while flashes and t - flashes[0][0] > 3.0:
            flashes.pop(0)
        for j, fly in enumerate(flies):
            if fly["phase"] < 1.0 or self._lit(fly):
                continue
            fly["phase"] = 0.0
            was = (fly["fan"], fly["x"], fly["y"])
            if random.random() < self.WANDER:
                fly["fan"] = self._wander(fly["fan"])
            self._perch(fly)
            fly["flash"] = 0.0
            self._take_off(fly, was, t)
            if t - self.wave_t > self.WAVE_S:       # a new wave: one pulse more or less at most
                n = self.wave_n
                self.wave_t, self.wave_n = t, max(1, n - 1, min(n + 1, self._pulses(t)))
            n = self.fly_n[j] = self.wave_n
            start = self._on_beat(t, n)
            fly["flash"] = t - start                # waits dark for its beat
            flashes.append((start, fly["fan"], n))
            if eps > 0.0:
                for k, other in enumerate(flies):
                    if k != j:
                        d = math.hypot(other["x"] - fly["x"], other["y"] - fly["y"])
                        heapq.heappush(self.kicks, (t + self.REACT_S + d / self.REACH, k, eps))
                fan = fly["fan"]
                for place, kicks in self.desk_kicks:
                    heapq.heappush(kicks, (t + self.REACT_S + travel(fan, place) / self.DESK_MPS, eps))

        exp = math.exp
        for j, fly in enumerate(flies):
            if fly["flash"] is None:
                continue
            a = fly["flash"] = fly["flash"] + dt
            n = self.fly_n[j]
            if a <= 0.0:
                continue
            if a >= self.train_len(n):
                fly["flash"] = None
                continue
            env = self.train(a, n, dt)
            x, y = self._stroke(fly, a, n)
            for led in (fly["leds"] if fly["from"] is not None else FAN_LEDS[fly["fan"]]):
                d2 = (led.x - x) ** 2 + (led.y - y) ** 2
                w = exp(-d2 / (2 * 0.032 ** 2))
                if not led.outer:
                    w = min(1.0, w * 1.3)
                halo = 0.22 * exp(-d2 / (2 * 0.09 ** 2))   # light on the leaves
                self.paint(frame, led, (w + halo) * env, FLY, gain=1.6, occlude=0.85)

    # -- the mouse: one more firefly -----------------------------------------
    # A patch of the same night: the palm logo is the moon (the case's cloud
    # crosses both at once), the wheel a bit of sky with a star, front and
    # back meadow grass combed by the same wind. One firefly lives on the
    # mouse and watches the case: every flash there nudges its clock the way
    # the case's fireflies nudge each other (it never nudges back, so the
    # case is unchanged) — it twinkles on its own while they scatter and
    # joins the waves when they sync, a beat behind the case, since a wave
    # reaches the desk last. Its flash glides from back to front. The wheel's
    # star glints at random, twinkling, and flares as a shooting star's echo.
    MOUSE_SKY = NIGHT_FIELD(0.08)
    MOUSE_GRASS = NIGHT_FIELD(0.92)
    WHEEL_GAP = (6.0, 22.0)       # s between the wheel star's glints, never on a beat
    WHEEL_GLINT = (0.9, 1.7)      # s a glint lasts
    WHEEL_STRENGTH = (0.45, 1.0)

    def render_mouse(self, frame, t, dt):
        if self.t0 is None:
            self.t0 = t
        m, sin = frame.mouse, math.sin
        gust = self.gust(t)
        for i, xp in ((FRONT, 0.0), (REAR, 1.2)):  # crests roll front -> back
            s = 0.5 + 0.5 * sin(xp - 1.6 * t)
            w = gust * s * s * s
            g = self.MOUSE_GRASS
            m[i] = (g[0] + SHEEN[0] * w, g[1] + SHEEN[1] * w, g[2] + SHEEN[2] * w)
        m[SCROLL] = self._wheel_star(t)
        self._wheel_meteor(m, t, dt)
        c = self.cloud(t)
        k = 1.0 - self.cloud_shape(c)[0] * math.exp(-((c - 0.5) / 0.25) ** 2) if c < 1.0 else 1.0
        m[LOGO] = (MOON[0] * k, MOON[1] * k, MOON[2] * k)

        fly = self.mouse_fly
        fly["phase"] += dt / fly["period"]
        while self.mouse_kicks and self.mouse_kicks[0][0] <= t:
            _, nudge = heapq.heappop(self.mouse_kicks)
            ph = fly["phase"]
            fly["phase"] = max(0.0, ph - nudge * sin(TWO_PI * ph))
        self._answer_desk(self.mouse_calls, (fly,), t)
        if fly["phase"] >= 1.0 and not self._lit(fly):
            fly["phase"], fly["n"] = 0.0, self._desk_n(t)
            fly["flash"] = t - self._on_beat(t, fly["n"])
        if fly["flash"] is not None:
            a = fly["flash"] = fly["flash"] + dt
            length = self.train_len(fly["n"])
            if a <= 0.0:
                return
            if a >= length:
                fly["flash"] = None
                return
            env = self.train(a, fly["n"], window('mouse', dt))
            x = REAR - 2.6 * (a / length) ** 1.4
            for i in range(4):
                m[i] = toward(m[i], FLY, env * math.exp(-(i - x) ** 2 / (2 * 0.55 ** 2)))

    def _wheel_star(self, t):
        """The wheel's sky, with a star glinting now and then (its own stream):
        each glint its own length and strength, twinkling like the case's."""
        if not self.TWINKLE:                    # off: a plain glint, every 14.3 s
            s = math.sin(TWO_PI * 0.07 * t + 1.0)
            return toward(self.MOUSE_SKY, STAR, ((s - 0.96) / 0.04) ** 2 * 0.55) if s > 0.96 \
                else self.MOUSE_SKY
        rng = self.wheel_rng
        if self.next_wheel is None:
            self.next_wheel = t + rng.uniform(1.0, 12.0)
        g = self.wheel
        if g is None and t >= self.next_wheel:
            g = self.wheel = (t, rng.uniform(*self.WHEEL_GLINT), rng.uniform(*self.WHEEL_STRENGTH),
                              TWO_PI * rng.uniform(*self.TWINKLE_HZ),
                              TWO_PI * rng.uniform(*self.TWINKLE_SLOW_HZ))
        if g is None:
            return self.MOUSE_SKY
        p = (t - g[0]) / g[1]
        if p >= 1.0:
            self.wheel = None
            self.next_wheel = t + rng.uniform(*self.WHEEL_GAP)
            return self.MOUSE_SKY
        b = 1.0 - (2.0 * p - 1.0) ** 2          # the plain glint's swell
        k = self.TWINKLE
        w = b * b * 0.55 * g[2] * (1.0 - k + k * math.sin(g[3] * t) * math.sin(g[4] * t + 1.0))
        return toward(self.MOUSE_SKY, STAR, w)

    def _wheel_meteor(self, m, t, dt):
        due = self._meteor_echo('mouse')
        if due is not None:
            rise, length, most = self.WHEEL_FLARE
            w = flash(t - due, rise, length, 2.0, window('mouse', dt))
            if w > 0.0:
                m[SCROLL] = toward(m[SCROLL], FIREFLY_METEOR, most * w)

    # -- the headset stand: a ring of meadow under the moon ------------------
    # The band at its foot is grass, darker at the back toward the trees, and
    # the case's wind combs it as a crest that runs round the base, faster
    # and brighter in the gusts. The logo high on the post is the moon (the
    # case's cloud crosses it too, and its shadow drifts over the band the
    # way the cloud goes). Two fireflies live round the base and watch the
    # case like the mouse's (never nudging back); each flash glides a little
    # way on round the band and the next lights up further along, and now and
    # then one flies up past the moon.
    STAND_PERIODS = (3.32, 3.48)  # either side of the middle of PERIOD: inside the waves
    STAND_TUFTS = (0.85, 1.05, 0.8, 1.1, 0.9, 1.12, 0.82, 1.0)   # clumps, round the band
    STAND_HIGH = 0.15             # chance a flash is up by the logo instead
    STAND_GLIDE = 0.14            # turns a flash glides round the band (~1 LED)

    def render_stand(self, frame, t, dt):
        if self.t0 is None:
            self.t0 = t
        st, exp = frame.stand, math.exp
        gust = self.gust(t)
        self.stand_wind += dt * (0.7 + 1.8 * gust)        # rad/s round the base
        cw, sw = math.cos(self.stand_wind), math.sin(self.stand_wind)
        c = self.cloud(t)
        shade = c < 1.0
        depth, _, way, _ = self.cloud_shape(c)
        xs = 3.0 * (c if way > 0 else 1.0 - c) - 1.5     # the cloud's shadow crossing the base
        dim = 0.5 * depth / 0.7
        for led, x, y, (r, g, b) in self.stand_band:
            s = 0.5 + 0.5 * (x * sw - y * cw)               # the crest, clockwise from above
            w = gust * s * s * s
            k = 1.0 - dim * exp(-((x - xs) / 0.6) ** 2) if shade else 1.0
            st[led] = ((r + SHEEN[0] * w) * k, (g + SHEEN[1] * w) * k, (b + SHEEN[2] * w) * k)
        k = 1.0 - depth * exp(-((c - 0.5) / 0.25) ** 2) if shade else 1.0
        st[st100.LOGO] = (MOON[0] * k, MOON[1] * k, MOON[2] * k)

        flies = self.stand_flies
        for fly in flies:
            fly["phase"] += dt / fly["period"]
        kicks = self.stand_kicks
        while kicks and kicks[0][0] <= t:
            _, nudge = heapq.heappop(kicks)
            for fly in flies:
                ph = fly["phase"]
                fly["phase"] = max(0.0, ph - nudge * math.sin(TWO_PI * ph))
        self._answer_desk(self.stand_calls, flies, t)
        for fly in flies:
            if fly["phase"] >= 1.0 and not self._lit(fly):
                # on from where the last flash ended, mostly the same way,
                # and not onto the other firefly
                rng = self.stand_rng
                if rng.random() < 0.25:
                    fly["dir"] = -fly["dir"]
                at = fly["at"] + fly["dir"] * (self.STAND_GLIDE + rng.uniform(0.03, 0.15))
                for other in flies:
                    gap = (at - other["at"]) % 1.0
                    if other is not fly and min(gap, 1.0 - gap) < 0.2:
                        fly["dir"] = -fly["dir"]
                        at = fly["at"] + fly["dir"] * rng.uniform(0.03, 0.15)
                fly["at"] = at % 1.0
                fly["high"] = rng.random() < self.STAND_HIGH
                fly["phase"], fly["n"] = 0.0, self._desk_n(t)
                fly["flash"] = t - self._on_beat(t, fly["n"])
            if fly["flash"] is None:
                continue
            a = fly["flash"] = fly["flash"] + dt
            length = self.train_len(fly["n"])
            if a <= 0.0:
                continue
            if a >= length:
                fly["flash"] = None
                continue
            p = a / length
            env = self.train(a, fly["n"], dt)
            if fly["high"]:
                st[st100.LOGO] = toward(st[st100.LOGO], FLY, 0.9 * env)
                continue
            n = len(st100.BAND)
            at = n * (fly["at"] + fly["dir"] * self.STAND_GLIDE * p ** 1.4)   # in LEDs round the band
            for i, led in enumerate(st100.BAND):
                d = (i - at) % n
                if d > n / 2:
                    d -= n
                d *= d
                st[led] = toward(st[led], FLY, env * (exp(-d / 0.4) + 0.3 * exp(-d / 3.5)))

    # -- the mousepad: meadow ground round the desk ----------------------------
    # The rim is the meadow floor: grass, combed by the case's wind in crests
    # that roll along the long edge and then the right end, brighter in the
    # gusts, and darkened by the shadow of the case's cloud. The logo by the
    # mouse is a glow-worm, a small steady glow breathing slowly; it brightens
    # as the mouse's firefly flashes beside it. When the case's fireflies
    # flash, their light reaches each of the pad's lights from the fan it
    # left (PAD_LIGHTS, PAD_MPS: light, not a firefly's answer, so quicker
    # than DESK_MPS): the right end at the corner nearest the case first, the
    # whole long rim, slower to swell, last: a faint shimmer while they
    # scatter, and when they flash together, a wave of light that rolls round
    # the desk a beat behind the case.
    PAD_GRASS = NIGHT_FIELD(0.95)
    PAD_WORM = (40.0, 92.0, 6.0)  # the glow-worm at rest, a dim FLY
    # each light, where the swarm's light reaches it, and its smoothing on the way (s)
    PAD_LIGHTS = ((mm700.RIGHT, 'pad-right', (0.09, 0.12)),
                  (mm700.LOGO, 'pad-logo', (0.09, 0.12)),
                  (mm700.EDGE, FIREFLY_PAD_RUN, (0.16, 0.24)))
    PAD_GAIN = 2.4                # the swarm's summed light: ~1 at a wave's crest
    PAD_MPS = 2.5                 # m/s the swarm's light spreads over the pad
    PAD_LOGO = 1.6                # the logo's share: full FLY at most waves' crests
    # (each fan's light gets there at its own time, so the crest is lower)

    def render_pad(self, frame, t, dt):
        if self.t0 is None:
            self.t0 = t
        pad, sin, exp = frame.pad, math.sin, math.exp
        win, reach, scale = window('pad', dt), self.pad_reach, self.PAD_GAIN / self.COUNT
        share = self.pad_share
        lit = {}
        for led, _, taus in self.PAD_LIGHTS:
            x = 0.0
            for tf, ch, n in self.flashes:                   # the swarm's light, as it gets here
                a = t - tf - reach[led, ch]
                if 0.0 < a < self.train_len(n) + win:
                    x += self.train(a, n, win) * share[n]
            x *= scale
            stages = self.pad_lit[led]
            for i, tau in enumerate(taus):
                stages[i] = x = x + (stages[i] - x) * exp(-dt / tau)
            lit[led] = x
        fly = self.mouse_fly
        a = fly["flash"]
        m = self.train(a, fly["n"]) * share[fly["n"]] if a is not None else 0.0
        self.pad_worm = worm = m + (self.pad_worm - m) * exp(-dt / 0.12)

        gust = self.gust(t)
        c = self.cloud(t)
        depth, _, way, _ = self.cloud_shape(c)
        u = c if way > 0 else 1.0 - c
        dim = 0.5 * depth / 0.7
        gr, gg, gb = self.PAD_GRASS
        for led, xp, tuft, shadow, glow in ((mm700.EDGE, 0.0, 1.25, 0.45, 1.25 * lit[mm700.EDGE]),
                                            (mm700.RIGHT, 1.1, 1.4, 0.65, 1.1 * lit[mm700.RIGHT])):
            s = 0.5 + 0.5 * sin(xp - 1.6 * t)       # the wind's crests, as on the case
            w = gust * s * s * s
            k = tuft * (1.0 - dim * exp(-((u - shadow) / 0.25) ** 2)) if c < 1.0 else tuft
            g = ((gr + SHEEN[0] * w) * k, (gg + SHEEN[1] * w) * k, (gb + SHEEN[2] * w) * k)
            pad[led] = toward(g, FLY, min(0.9, glow)) if glow > 0.004 else g
        k = 0.75 + 0.25 * sin(TWO_PI * t / 4.7)
        wr, wg, wb = self.PAD_WORM
        glow = min(1.0, 0.8 * worm + self.PAD_LOGO * lit[mm700.LOGO])
        pad[mm700.LOGO] = toward((wr * k, wg * k, wb * k), FLY, glow)

    # -- the dial rings: a tuft of meadow round each knob ----------------------
    # Each ring is grass, darker toward the trees at the back, combed by a crest
    # of wind running round it: on the left knob the case's own gusts, on the
    # right the fans' wind, quicker the harder they are set to blow. One
    # firefly lives in each ring and watches the case like the mouse's (never
    # nudging back), joining the flash waves a beat behind. Turning a knob
    # rustles the grass and startles fireflies up out of it: one rides round
    # under the finger, and a quick turn sets others flickering. A press makes
    # them all flash at once round the ring, and its firefly starts its clock
    # again from there. A shooting star's echo laps each ring.
    RING_PERIODS = (3.36, 3.44)   # either side of the middle of PERIOD: inside the waves
    RING_TUFTS = ((0.9, 1.1, 0.85, 1.05), (1.05, 0.85, 1.1, 0.9))   # clumps, per LED
    RING_GLIDE = 0.14             # turns a flash glides round the ring
    RING_STARTLE = 6.0            # flickers a second from a knob turned hard

    def render_rings(self, frame, t, dt, dials):
        if self.t0 is None:
            self.t0 = t
        rings, exp, rng, ft = frame.rings, math.exp, self.ring_rng, self.FLASH_T
        gust = self.gust(t)
        win = window('rings', dt)
        kicks = self.ring_kicks
        while kicks and kicks[0][0] <= t:
            _, nudge = heapq.heappop(kicks)
            for fly in self.ring_flies:
                ph = fly["phase"]
                fly["phase"] = max(0.0, ph - nudge * math.sin(TWO_PI * ph))
        for e, (dial, fly, grass) in enumerate(zip(dials, self.ring_flies, self.ring_grass)):
            stir = dial.stir
            blow = 1.0 if e == 0 else 0.4 + 1.6 * dial.level      # the fans' wind on the right
            wind = self.ring_wind[e] = (self.ring_wind[e] + dt * (0.7 + 1.8 * gust) * blow) % TWO_PI
            cw, sw = math.cos(wind), math.sin(wind)
            rustle = min(1.0, gust + 1.5 * stir)
            fly["phase"] = 0.0 if dial.pressed == 0.0 else fly["phase"] + dt / fly["period"]
            if fly["phase"] >= 1.0:                 # on from where the last flash ended
                if rng.random() < 0.25:
                    fly["dir"] = -fly["dir"]
                fly["at"] = (fly["at"] + fly["dir"] * (self.RING_GLIDE + rng.uniform(0.03, 0.15))) % 1.0
                fly["phase"], fly["n"] = 0.0, self._desk_n(t)
                fly["flash"] = t - self._on_beat(t, fly["n"])
            glow = None
            if fly["flash"] is not None:
                a = fly["flash"] = fly["flash"] + dt
                length = self.train_len(fly["n"])
                if a >= length:
                    fly["flash"] = None
                elif a > 0.0:
                    env = self.train(a, fly["n"], win)
                    glow = (fly["at"] + fly["dir"] * self.RING_GLIDE * (a / length) ** 1.4, env)
            burst = 0.0                             # a press: all of them at once
            if dial.pressed is not None and dial.pressed < ft:
                burst = 0.95 * self.glow(dial.pressed / ft)
            if (stir > 0.0 and len(self.ring_flickers) < 4
                    and rng.random() < self.RING_STARTLE * stir * min(1.0, 2.0 * abs(dial.spin)) * dt):
                self.ring_flickers.append([0.0, e, rng.random(), rng.uniform(0.25, 0.45)])
            for j, (a, (x, y, (gr, gg, gb))) in enumerate(zip(RING_ANGLE, grass)):
                s = 0.5 + 0.5 * (x * sw - y * cw)         # the crest, clockwise from above
                w = rustle * s * s * s
                color = (gr + SHEEN[0] * w, gg + SHEEN[1] * w, gb + SHEEN[2] * w)
                if glow is not None:
                    d = (a - glow[0] + 0.5) % 1.0 - 0.5
                    color = toward(color, FLY, glow[1] * exp(-d * d / 0.02))
                head, trail = dial.ride(a)
                if trail > 0.0:
                    color = toward(color, FLY, 0.45 * trail)
                if head > 0.0:
                    color = toward(color, FLY, 0.9 * head)
                if burst > 0.0:
                    color = toward(color, FLY, burst)
                rings[4 * e + j] = color
        keep = []
        for fl in self.ring_flickers:               # startled out of the grass
            age = fl[0] = fl[0] + dt
            if age < fl[3]:
                keep.append(fl)
                env = math.sin(math.pi * age / fl[3]) ** 2
                for j, a in enumerate(RING_ANGLE):
                    d = (a - fl[2] + 0.5) % 1.0 - 0.5
                    i = 4 * fl[1] + j
                    rings[i] = toward(rings[i], FLY, 0.8 * env * exp(-d * d / 0.02))
        self.ring_flickers = keep
        self._ring_meteor(rings, t, dt, dials[0].level if dials else 1.0)

    def _ring_meteor(self, rings, t, dt, level):
        """A shooting star's echo: a spot laps each ring once, the right ring
        (nearer the case) first. The rings are never dimmed, so this extra
        light follows the brightness knob."""
        due = self._meteor_echo('rings')
        if due is None:
            return
        lap, lag, most = self.RING_LAP
        for e, late in ((1, 0.0), (0, lag)):
            age = t - due - late
            if 0.0 < age < lap:
                w = most * level * flash(age, 0.08, lap, 1.5, window('rings', dt))
                if w > 0.003:
                    ring_spot(rings, RING_TURNS[e], 0.75 + age / lap, 0.14, FIREFLY_METEOR, w)

    # -- the deck keys: six dark meadow keys with fireflies of their own ---------
    # Near-black meadow: the row under the LCD a touch teal (toward the
    # trees), the row above the theme key's grass; every channel that is not 0
    # is 6 or more, so the deck's &~3 keeps the hue. A faint green sheen of
    # the gust runs across them from the case's side. Three key fireflies
    # watch the case like the stand's (never nudging back); each flash lights
    # one key with the case's soft flash, and the next lights a neighbouring
    # free key; now and then one glides on to the next key as it fades. Once
    # the swarm is coupled, their flashes ripple across one row from the
    # case's side (KEY_RIPPLE), a beat behind the case, the other row on the
    # next wave; in the climax each key blinks once, crisply, on the trains'
    # beat, so the train runs across the row. Painted through a KeyPainter,
    # which changes at most 2 keys a frame and 60 a second: a smooth rise
    # takes most of that, so a key's soft flash rises a little slower than the
    # case's (KEY_RISE) and no two key flashes start within KEY_STAGGER of
    # each other (a later one waits dark for its turn).
    KEY_GRASS = ((0.0, 24.0, 14.0), (8.0, 30.0, 6.0))   # by row: under the LCD, above the theme key's
    KEY_SHEEN = (0.0, 15.0, 0.0)  # at a full gust's crest: only green, so no channel turns on below 4
    KEY_PERIODS = (3.30, 3.40, 3.50)   # round the middle of PERIOD: inside the waves
    KEY_START = (0, 7, 2)
    KEY_FLASH = 0.8               # toward FLY at a flash's peak
    KEY_GLIDE = 0.35              # chance a flash glides on to the next key
    KEY_RIPPLE = (2, 1, 0)        # the columns a wave lights in turn: from the case's side
    KEY_STAGGER = 0.15            # s at least from one key flash's start to the next
    KEY_RISE = 0.15               # s a key's soft flash rises (the case's: 0.11): the painter keeps up
    KEY_BLINK = (0.10, 0.28)      # a climax blink: s rising (the painter keeps up), s long
    KEY_WAVE_S = 0.6              # s: key flashes this close are one wave's ripple

    def render_deck(self, frame, t, dt):
        if self.t0 is None:
            self.t0 = t
        want = self._deck_meadow(t, dt)
        self._deck_flies(want, t, dt)
        self.keys.show(frame, want, dt)

    def _deck_meadow(self, t, dt):
        gust, sin = self.gust(t), math.sin
        self.deck_wind = (self.deck_wind + dt * (0.7 + 1.8 * gust)) % TWO_PI
        want = {}
        for k, (col, row) in DECK_GRID.items():
            s = 0.5 + 0.5 * sin(TWO_PI * (2 - col) / 3.0 - self.deck_wind)    # from the case's side
            w = gust * s * s * s
            (r, g, b), (sr, sg, sb) = self.KEY_GRASS[row], self.KEY_SHEEN
            want[k] = (r + sr * w, g + sg * w, b + sb * w)
        return want

    def _deck_flies(self, want, t, dt):
        flies, rng = self.deck_flies, self.deck_rng
        for fly in flies:
            fly["phase"] += dt / fly["period"]
        kicks = self.deck_kicks
        while kicks and kicks[0][0] <= t:
            _, nudge = heapq.heappop(kicks)
            for fly in flies:
                ph = fly["phase"]
                fly["phase"] = max(0.0, ph - nudge * math.sin(TWO_PI * ph))
        self._answer_desk(self.deck_calls, flies, t)
        waves = self.coupling(t) >= 0.5 * self.KICK
        for fly in flies:
            if fly["phase"] < 1.0 or self._lit(fly):
                continue
            fly["phase"] = 0.0
            fly["blink"] = blink = self._desk_n(t) > 1
            if fly["flash"] is not None and fly["to"] is not None:
                fly["key"] = fly["to"]              # cut short: it got there
            fly["to"] = None
            if waves:                               # the ripple, from the case's side
                if t - self.deck_last > self.KEY_WAVE_S:
                    self.deck_row, self.deck_rank = 1 - self.deck_row, 0
                else:
                    self.deck_rank = min(2, self.deck_rank + 1)
                self.deck_last = t
                fly["key"] = self.KEY_RIPPLE[self.deck_rank] + (6 if self.deck_row else 0)
            else:                                   # on to a free key next to it
                taken = {f["key"] for f in flies if f is not fly}
                near = [k for k in deck_neighbours(fly["key"]) if k not in taken]
                if near:
                    fly["key"] = rng.choice(near)
                on = [k for k in deck_neighbours(fly["key"]) if k not in taken]
                if on and rng.random() < self.KEY_GLIDE:
                    fly["to"] = rng.choice(on)
            start = max(t, self.deck_free)          # waits dark for its turn (and beat)
            if blink:
                start = self._on_beat(start, 2)
            self.deck_free = start + (self.TRAIN_GAP if blink else self.KEY_STAGGER)
            fly["flash"] = t - start
        for fly in flies:
            a = fly["flash"]
            if a is None:
                continue
            a = fly["flash"] = a + dt
            if a <= 0.0:
                continue
            rise, length = self.KEY_BLINK if fly["blink"] else (self.KEY_RISE, self.FLASH_T)
            if a >= length:
                fly["flash"] = None
                if fly["to"] is not None:
                    fly["key"], fly["to"] = fly["to"], None
                continue
            if fly["blink"]:
                env = self.KEY_FLASH * flash(a, rise, length, 2.0, dt)
            else:
                env = self.KEY_FLASH * flash(a, rise, length, 2.2)
            key, to = fly["key"], fly["to"]
            if to is None:
                want[key] = toward(want[key], FLY, env)
            else:                                   # it flies on to the next key as it fades
                g = smoothstep((a / length - 0.3) / 0.6)
                want[key] = toward(want[key], FLY, env * (1.0 - g))
                want[to] = toward(want[to], FLY, env * g)


def scene_palette(name):
    """The wash palette of a scene (the standing theme's unless it has its own)."""
    return getattr(SCENES.get(name), 'palette', palette)


def _hsv(h, s, v):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, u = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, u, p), (q, v, p), (p, v, u), (p, q, v), (u, p, v), (v, p, q)][i]


SCENES = {"beads": Beads, "theme": Theme, "candydrip": CandyDrip, "syrup": Syrup,
          "lavalamp": LavaLamp, "cycle": Cycle, "droplets": Droplets,
          "vortex": Vortex, "fade": Fade, "identify": Identify,
          "timewarp": Timewarp, "ember": Ember, "firefly": Firefly}

# ember, beads and firefly are Ember2, Beads2 and Firefly2, each
# in its own module (themes/ember/kept.py, themes/beads/kept.py, themes/firefly/kept.py) on top of its class here,
# which it leaves as it is. Each module puts its scene in SCENES under the
# theme's name; one that fails to import leaves the class above in its place, so
# the app still starts.
for _name in ('ember', 'beads', 'firefly'):
    try:
        importlib.import_module(f'{__package__}.{_name}.kept' if __package__ else f'{_name}.kept')
    except Exception:
        traceback.print_exc()

# This PC's own themes (own.py, own_scene.py): each live one's scene under its name, made behind the
# engine's guard when it is first chosen. Nothing of a theme's own code is loaded here.
try:
    importlib.import_module(f'{__package__}.own_scene' if __package__ else 'own_scene').register(SCENES)
except Exception:
    traceback.print_exc()

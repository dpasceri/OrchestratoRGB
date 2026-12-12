"""Beads. Two pearls run together, the larger takes the smaller, and
what was a point of light comes back as a widening reflection.

Look and Scene use the same rain and the same light in the glass. Keep
the journeys through the fan stacks and the cooler's exact film cues.
The main drops colour both pools and the four logos. The desk answers
half a slot later, except when a heavy drop lands on everything at once.
All of that is a function of show time, even if a device misses frames.
"""
from bisect import bisect_right
from functools import lru_cache
import colorsys
import json
import math
import pathlib

from ..looks import FAN_MM, RING_ANGLE, hashf, hue_lerp, make_palette, smoothstep

TAU = 2.0 * math.pi
WHITE = (255.0, 255.0, 255.0)

# -- the clock both PCs share ------------------------------------------------------------------

SLOT = 3.6                      # s from one drop to the next on a path (the desk's drip clock)
TEAL, PINK = (25., 255., 204.), (255., 58., 143.)
# The film in shade. Leave headroom for the two reflected lights on a
# curved surface and for the bright core where two drops close.
palette = make_palette([(0., (14, 201, 172)), (.22, (2, 135, 163)), (.38, (6, 67, 161)),
                        (.53, (23, 22, 113)), (.71, (86, 39, 174)), (.86, (148, 39, 155)),
                        (1., (209, 43, 104))])
PEARL = (176., 255., 243.)
BLUE = (63., 117., 255.)
LILAC = (163., 142., 255.)
BEADS = (TEAL, PINK)
REST = 0.2                      # a path lets about one slot in six go by, never two running
MAIN_SALT = 0xC001
LAND_MAIN = 0.0                 # s into its slot a main path's drop lands in its pool
LAND_COLUMN = 1.8               # and a column's last splash, the desk's landing: the off-beat
HEAVY_EVERY = 28                # slots in a window; one heavy drop lands in each (about every 100 s)
HEAVY_FORM = 5.6                # s a heavy drop hangs and swells before it lets go
HEAVY_HUSH = 0.30               # how far the rest of a machine dims while it gathers
SHOCK_MPS = 0.9                 # m/s: the heavy drop's shock running up through a case
SHOCK_MM = 70.0                 # its width


def bead_colour(k):
    """The colour of the drop that lands on slot k."""
    return BEADS[k % 2]


@lru_cache(maxsize=1024)
def rests(k, salt):
    """Whether a path (its salt) lets slot k go by: about one in six, never two running.
    A main path does not ask it of a heavy slot (Path): the heavy drop always falls.
    (Kept for the asking: a function of two whole numbers, it gives the same answer every
    time, so this changes no colour.)"""
    return hashf(k, salt) < REST <= hashf(k - 1, salt)


@lru_cache(maxsize=64)
def heavy_slot(window):
    """The slot the heavy drop of a window lands on: 6 to 21 slots into it."""
    return window * HEAVY_EVERY + 6 + int(hashf(window, 0x6EA) * (HEAVY_EVERY - 12))


def is_heavy(k):
    return heavy_slot(k // HEAVY_EVERY) == k


_NEAR = (None, None, None)      # the last heavy_near asked, (s, land, answer): a frame asks it a dozen times for one moment


def heavy_near(s, land=LAND_MAIN):
    """(slot, show time it lands) of the heavy drop nearest show time s. (Its last answer
    is kept for the next asking at the same moment: a function of s alone, it gives the
    same answer every time, so this changes no colour; each thread reads and writes the
    whole of it at once.)"""
    global _NEAR
    held = _NEAR
    if held[0] == s and held[1] == land:
        return held[2]
    w = int((s - land) // (SLOT * HEAVY_EVERY))
    best = None
    for window in (w - 1, w, w + 1):
        k = heavy_slot(window)
        at = k * SLOT + land
        if best is None or abs(at - s) < abs(best[1] - s):
            best = (k, at)
    _NEAR = (s, land, best)
    return best


def hush(s):
    """How bright the rest of a machine stands: 1 most of the time, dimming by HEAVY_HUSH
    while a heavy drop gathers, back over a second and a half after it lands."""
    _, at = heavy_near(s)
    if s < at:
        return 1.0 - HEAVY_HUSH * smoothstep((s - at + HEAVY_FORM + 0.6) / HEAVY_FORM)
    return 1.0 - HEAVY_HUSH * (1.0 - smoothstep((s - at) / 1.5))


@lru_cache(maxsize=4096)
def makes_way(landing, main):
    """Whether a drop that would land at show time `landing` makes way for a heavy one: on a
    main path the two before it (they would still be on its stops), on any other from a
    little before it gathers until it has landed. (Kept for the asking, as rests is: the
    same landing gives the same answer every time.)"""
    _, at = heavy_near(landing)
    if main:
        return 0.0 < at - landing <= 2.0 * SLOT + 0.01
    return at - HEAVY_FORM - 2.5 < landing < at + 1.5


# -- colour ----------------------------------------------------------------------------------------

FADE_N = 1024                   # the fade as a table: FADE_N entries to a palette position, held at both ends
FADE = tuple(palette(k / FADE_N) for k in range(FADE_N + 1))


def fade(pos):
    i = int(pos * FADE_N)
    return FADE[0 if i < 0 else FADE_N if i > FADE_N else i]


def held(colour):
    """A colour held to 0..255 without changing its hue."""
    r, g, b = colour
    m = r if r > g else g
    if b > m:
        m = b
    if m > 255.0:
        m = 255.0 / m
        r, g, b = min(255.0, r * m), min(255.0, g * m), min(255.0, b * m)
    return (r if r > 0.0 else 0.0, g if g > 0.0 else 0.0, b if b > 0.0 else 0.0)


def toward(c, light, w):
    """Blend one reflection. All of the light weights here are nonnegative."""
    if w >= 1.:
        return light
    if w <= 0.:
        return c
    r, g, b = c
    return r + (light[0] - r) * w, g + (light[1] - g) * w, b + (light[2] - b) * w


def dim(c, k):
    return c[0] * k, c[1] * k, c[2] * k


def candy(buf, j, w, colour):
    # Mix the two lights directly. A bright pearl on a dark surface keeps
    # its own colour along its edge, even across the blue/rose boundary.
    if w > .001:
        buf[j] = toward(buf[j], colour, w)


def _hsv(r, g, b):
    """Hue along the blue side of the wheel, for comparing the logos."""
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return (h + 1. if h < .25 else h), s, v


# Where the glass hangs vertically the shoulder of each stack stays mint.
# Narrow the blue to a seam between that and the violet underneath. This
# way the light that travels across the shoulder cannot turn a whole fan
# the colour of the night sky.
film_palette = make_palette([(0., (64, 242, 195)), (.23, (9, 182, 149)), (.35, (10, 142, 142)),
                             (.397, (36, 67, 147)), (.46, (105, 29, 158)), (.61, (142, 44, 176)),
                             (.79, (167, 43, 160)), (1., (221, 53, 116))])
FILM = tuple(film_palette(i / FADE_N) for i in range(FADE_N + 1))


# In a curved sheet the reflection breaks into ribbons. The front
# surface takes the cold one and the inside catches a softer pink return.
TOP, FOOT = .12, .93
POUR_DEEP = .11


def stand(pos, y, deep, across=0.):
    """Height and skew in the glass. A flat fan still has a near and a far side."""
    return round(pos, 7), round(y / 48. + across / 96. - 4. * deep, 7), deep


def shared(stood):
    """Lights that stand alike (a QX's two faces, every light of a fan lying flat) are
    poured once: (the distinct ones, each light's index among them)."""
    seen, out, index = {}, [], []
    for one in stood:
        if one not in seen:
            seen[one] = len(out)
            out.append(one)
        index.append(seen[one])
    return tuple(out), tuple(index)


def poured(stood, s, k):
    """Two moving reflections at different depths, sliding down the film."""
    out = []
    sin, table = math.sin, FILM
    a, b = .61 * s, .39 * s
    for pos, phase, deep in stood:
        arc = sin(phase + a)
        glint = sin(.57 * phase + b)
        i = int((pos - .089 * arc + .08 * glint + deep) * FADE_N)
        r, g, blue = table[0 if i < 0 else FADE_N if i > FADE_N else i]
        # A narrow ice edge above a wider bloom. Round rings break it
        # into two points at the sides and join it again at the foot.
        if arc > .45:
            w = (arc - .45) ** 2 * (1.32 + .73 * glint)
            r += (94. - r) * w
            g += (249. - g) * w
            blue += (239. - blue) * w
        elif arc < -.57:
            w = (arc + .57) ** 2 * (2.15 - glint)
            r += (255. - r) * w
            g += (100. - g) * w
            blue += (162. - blue) * w
        out.append((r * k, g * k, blue * k))
    return out


# -- a drop's journey -------------------------------------------------------------------------------
# The stops a drop makes, each a timetable of phases: it forms (swells, quivers and lets go),
# falls, splashes, runs down both sides, forms again at the bottom ... and lands in a pool or
# soaks into its last stop. Every moment hands the next exactly what it leaves (place, size,
# strength and gloss), so nothing steps between them.

FORM_T, FALL_T, SPLASH_T, RUN_T = 1.1, 0.28, 0.18, 0.75
GLOSS, GLINT = .24, .46
QUIVER, QUIVER_HZ = .055, 1.6
HEAVY_HZ = 1.1                 # the film's last sway as the heavy pearl lets go
RUN_START, RUN_END = 0.9, 0.6   # a rivulet's strength as it leaves the crown and as it reaches the bottom
STAIN_T, STAIN_RISE, STAIN_LEVEL = 2.2, 0.22, 0.6       # the drop's colour blooming in the disc it lands on
WAKE_T, WAKE_LEVEL = 0.30, 0.55     # the rivulets' wet trail down the rim
HEAVY_THROUGH = 0.12            # s more a heavy drop takes for each stop it falls straight through


class Journey:
    """The phases of a drop on a path of `stops` stops (stop 0 is where it is born),
    `falls[i]` the s it falls onto stop i (falls[stops] into the pool, when there is one):
    phases [(start, end, name, stop, source)] from its birth, `source` the stop a fall
    leaves. `land` is when it reaches its end (the pool, or its last splash), `span` when
    the last of it is gone. A heavy one hangs HEAVY_FORM s at stop `hang` (the last when
    None) and falls from there straight into the pool, through any stops below it."""

    def __init__(self, stops, falls, pool, heavy=False, hang=None):
        out, at = [], 0.0
        last = stops - 1
        hang = last if hang is None else hang
        for i in range(stops):
            if i > 0:
                out.append((at, at + falls[i], 'fall', i, i - 1))
                at += falls[i]
                if i == last and not pool:
                    self.land = at
                out.append((at, at + SPLASH_T, 'splash', i, i))
                at += SPLASH_T
                if i == last and not pool:
                    out.append((at, at + RUN_T, 'soak', i, i))
                    at += RUN_T
                    break
                out.append((at, at + RUN_T, 'run', i, i))
                at += RUN_T
            form = HEAVY_FORM if heavy and i == hang else FORM_T
            out.append((at, at + form, 'form', i, i))
            at += form
            if heavy and i == hang:
                break
        if pool:
            fall = falls[stops] + (HEAVY_THROUGH * (last - hang) if heavy else 0.0)
            out.append((at, at + fall, 'fall', stops, hang if heavy else last))
            at += fall
            self.land = at
        elif stops == 1:
            self.land = at
        self.phases = tuple(out)
        self.starts = tuple(p[0] for p in out)
        self.span = at + STAIN_T
        self.heavy = heavy
        self.splashes = {i: start for start, _, name, i, _ in out if name == 'splash'}
        self.runs = {i: (start, 1.0 if name == 'run' else 0.8) for start, _, name, i, _ in out if name in ('run', 'soak')}

    def at(self, age):
        """(name, stop, p from 0 to 1, s into the phase, its length, the stop a fall leaves)
        at `age` s after its birth, or None."""
        if age < 0.0 or age >= self.phases[-1][1]:
            return None
        start, end, name, stop, source = self.phases[bisect_right(self.starts, age) - 1]
        return name, stop, (age - start) / (end - start), age - start, end - start, source


def form_bead(p, age, length, colour, born, heavy=False):
    """A bead forming at the bottom of a rim, at p of its `length` s: (its offset along the
    rim in rad, sigma, strength, colour, how much of it is there). It swells and narrows as
    it gathers, quivers along the rim from three quarters on, and glints toward white as it
    lets go. A heavy one grows instead, to half the rim, and quivers slower and wider."""
    grown = smoothstep(p)
    quiver = 0.0
    if p > 0.75:
        hz, wide = (HEAVY_HZ, 1.4) if heavy else (QUIVER_HZ, 1.0)
        quiver = QUIVER * wide * 4.0 * (p - 0.75) * math.sin(TAU * hz * (age - length))
    gloss = GLOSS * grown
    if p > 0.86:
        gloss += (GLINT - gloss) * smoothstep((p - 0.86) / 0.14)
    there = min(1.0, age / 0.35) if born else 1.0
    sigma = 0.34 + 0.44 * grown if heavy else 0.36 - 0.06 * grown
    return quiver, sigma, 0.62 + 0.38 * grown, toward(colour, WHITE, gloss), there


def drain(buf, lights, theta, grown, most=0.55):
    """While a heavy bead gathers at `theta`, the light of the rest of what it hangs from
    runs into it: each light dims by how far round it is from the bead."""
    for j, a in lights:
        d = abs((a - theta + math.pi) % TAU - math.pi) / math.pi
        k = 1.0 - most * grown * d ** 0.7
        r, g, b = buf[j]
        buf[j] = (r * k, g * k, b * k)


def _bead(buf, rim, theta, colour, strength, sigma, wmul):
    """A bead on a rim at `theta` (rad from its top), `sigma` rad wide, with a soft falloff."""
    k = strength * wmul
    if k < 0.001:
        return
    s2 = 2.0 * sigma * sigma
    far = 3.4 * sigma
    exp, pi = math.exp, math.pi
    for j, a in rim:
        d = (a - theta + pi) % TAU - pi
        if -far < d < far:
            w = exp(-d * d / s2) * k
            if w >= 0.004:
                candy(buf, j, w, colour)


def _glow(buf, lights, places, point, colour, strength, sigma, wmul):
    """A drop in the air at `point`: the lights near it catch it."""
    k = strength * wmul
    if k < 0.001:
        return
    s2 = 2.0 * sigma * sigma
    px, py, pz = point
    for j in lights:
        x, y, z = places[j]
        d2 = (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2
        if d2 < 9.0 * s2:
            w = math.exp(-d2 / s2) * k
            if w >= 0.004:
                candy(buf, j, w, colour)


def _glows(buf, lights, places, point, first, second, sigma):
    """Two drops' worth of light in the air at one `point`, as _glow twice would mix them
    (`first` then `second`, each (colour, strength)), the distances worked out once."""
    (c1, k1), (c2, k2) = first, second
    if k1 < 0.001 and k2 < 0.001:
        return
    s2 = 2.0 * sigma * sigma
    px, py, pz = point
    exp = math.exp
    for j in lights:
        x, y, z = places[j]
        d2 = (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2
        if d2 < 9.0 * s2:
            g = exp(-d2 / s2)
            w = g * k1
            if w >= 0.004:
                candy(buf, j, w, c1)
            w = g * k2
            if w >= 0.004:
                candy(buf, j, w, c2)


def ride(buf, journey, age, colour, places, stops, asked, air, sink):
    """One drop of a path at `age`, on whichever of its stops are asked for. `air` is how
    wide a drop in the air is, `sink` where the pool catches it, in `places`' units."""
    now = journey.at(age)
    if now is not None:
        name, i, p, a, length, source = now
        body = stops[i] if i < len(stops) else None
        if name == 'form':
            if body.names & asked:
                heavy = length > FORM_T + 0.01
                q, sigma, strength, bead, there = form_bead(p, a, length, colour, i == 0, heavy)
                if body.upright:
                    if heavy:
                        drain(buf, body.rim, math.pi, smoothstep(p))
                        drain(buf, body.inner, math.pi, smoothstep(p), 0.35)
                    if i > 0 and a < 0.12:      # the two rivulets fade into the bead, they do not switch
                        cf = smoothstep(a / 0.12)
                        for side in (-1.0, 1.0):
                            _bead(buf, body.rim, side * math.pi, colour, RUN_END, 0.24, 1.0 - cf)
                        there *= cf
                    # The second, smaller pearl catches the first along
                    # the lower arc. As the gap closes the core brightens.
                    gap = 1.76 * (1. - smoothstep(p / .81))
                    if gap > .01:
                        side = 1. if colour == TEAL else -1.
                        _bead(buf, body.rim, math.pi - side * gap, toward(colour, WHITE, .36),
                              .76, .33, there * smoothstep(p / .22) * smoothstep(gap / .42))
                    _bead(buf, body.rim, math.pi + q, bead, strength, sigma, there)
                else:                           # a flat one: the bead gathers under its middle
                    w = (0.25 + 0.75 * smoothstep(p)) * there
                    for j in body.disc:
                        candy(buf, j, min(1.0, w), bead)
                    for j in body.ring_only:
                        candy(buf, j, 0.4 * w, bead)
        elif name == 'fall':
            src = stops[source]
            heavy = journey.heavy and body is None
            start = src.bottom
            end = body.top if body is not None else sink if sink is not None else (start[0], start[1] - 140.0, start[2])
            q = p * p
            at = (start[0] + (end[0] - start[0]) * q, start[1] + (end[1] - start[1]) * q, start[2] + (end[2] - start[2]) * q)
            tail = min(1.0, max(0.0, (p - 0.14) / 0.86)) ** 2
            behind = (start[0] + (end[0] - start[0]) * tail, start[1] + (end[1] - start[1]) * tail, start[2] + (end[2] - start[2]) * tail)
            cf = smoothstep(a / 0.12)
            passing = (src, body) if body is not None else (src,) + tuple(stops[source + 1:])
            wide = air * (1.5 if heavy else 1.0)
            gloss = toward(colour, WHITE, GLOSS)
            for b in passing:
                if b is not None and b.names & asked:
                    _glow(buf, b.slots, places, behind, colour, 0.55, wide, cf)
                    _glow(buf, b.slots, places, at, gloss, 1.0, wide, cf)
            if heavy and src.upright and src.names & asked:      # its host gets its light back as it goes
                back = 1.0 - smoothstep(a / 0.3)
                if back > 0.0:
                    drain(buf, src.rim, math.pi, back)
                    drain(buf, src.inner, math.pi, back, 0.35)
            if cf < 1.0 and src.names & asked:  # what it leaves goes with it
                if src.upright:
                    _bead(buf, src.rim, math.pi, toward(colour, WHITE, GLINT * (1.0 - cf)), 1.0, 0.78 if heavy else 0.30, 1.0 - cf)
                else:
                    glint = toward(colour, WHITE, GLINT)
                    for j in src.disc:
                        candy(buf, j, 1.0 - cf, glint)
                    for j in src.ring_only:
                        candy(buf, j, 0.4 * (1.0 - cf), glint)
        elif name == 'splash':                  # the arrival's glow on both stops, as the fall left it, soaking away
            left = 1.0 - p                      # (both of the fall's glows: with the gloss alone, the stop it
            gloss = toward(colour, WHITE, GLOSS)    # left stepped up to 70 in the splash's first frame)
            for b in (stops[source - 1], body) if source > 0 else (body,):
                if b.names & asked:
                    _glows(buf, b.slots, places, body.top, (colour, 0.55 * left), (gloss, left), air)
            if body.names & asked:
                _bead(buf, body.rim, 0.0, toward(colour, WHITE, 0.2 * left), 1.0 - 0.15 * p, 0.28 + 0.30 * p, 1.0)
        elif body is not None and body.names & asked:
            if name == 'run':
                e = 0.5 - 0.5 * math.cos(math.pi * p)
                cf = smoothstep(a / 0.12)
                for side in (-1.0, 1.0):
                    _bead(buf, body.rim, side * e * math.pi, colour, RUN_START + (RUN_END - RUN_START) * e, 0.24, cf)
                if cf < 1.0:                    # the crown narrows into the two
                    _bead(buf, body.rim, 0.0, colour, 0.85, 0.58, 1.0 - cf)
            elif name == 'soak':
                e = 0.5 - 0.5 * math.cos(math.pi * p)
                left = (1.0 - p) ** 1.2
                cf = smoothstep(a / 0.12)
                for side in (-1.0, 1.0):
                    _bead(buf, body.rim, side * e * 0.8 * math.pi, colour, RUN_START * left, 0.24, left * cf)
                if cf < 1.0:                    # the crown narrows into the two
                    _bead(buf, body.rim, 0.0, colour, 0.85, 0.58, 1.0 - cf)
    # what it leaves on the stops it has passed: a pulse and a stain in the disc it landed
    # on, and the wet trail of its two rivulets down the rim
    for i, splashed in journey.splashes.items():
        body = stops[i]
        since = age - splashed
        if not 0.0 <= since < STAIN_T or not body.names & asked:
            continue
        pulse = math.exp(-since / 0.3) * 0.5 * smoothstep(since / 0.12)
        w = STAIN_LEVEL * (smoothstep(since / STAIN_RISE) if since < STAIN_RISE else (1.0 - (since - STAIN_RISE) / (STAIN_T - STAIN_RISE)) ** 1.6)
        gloss = toward(colour, WHITE, GLOSS)
        for j in body.disc:
            if w >= 0.001:
                candy(buf, j, w, colour)
            if pulse >= 0.02:
                candy(buf, j, pulse, gloss)
        start, reach = journey.runs[i]
        ran = age - start
        if 0.0 < ran < RUN_T + 5.0 * WAKE_T:
            passes = body.passes[reach]
            for j, at in passes:
                passed = ran - at
                if passed > 0.0:
                    w = WAKE_LEVEL * smoothstep(passed / 0.08) * math.exp(-passed / WAKE_T)
                    if w >= 0.001:
                        candy(buf, j, w, colour)


def passes(rim):
    """When the twin rivulets pass each rim light, s into their run, for a run all the way
    round and for one that soaks in at 0.8 of it: {reach: [(slot, s)]}."""
    out = {}
    for reach in (1.0, 0.8):
        out[reach] = tuple((j, RUN_T * math.acos(1.0 - 2.0 * (abs(a) / math.pi) / reach) / math.pi)
                           for j, a in rim if abs(a) / math.pi < reach)
    return out


class Path:
    """Where a path's drops go: `stops` (bodies) from the one they are born on, a pool at
    the end or not, the s into its slot each drop arrives (`land`), its salt for its rests,
    and whether it is a machine's main path (the one the heavy drop takes, hanging at stop
    `hang`). A main path rests on no heavy slot: the heavy drop falls in every window, as the
    hush, the shock and the desk have it (were one let go by, the machine would hold its
    breath for a drop that never came)."""

    def __init__(self, stops, pool, land, salt, main=False, hang=None):
        self.stops, self.pool, self.land, self.salt, self.main = tuple(stops), pool, land, salt, main
        falls = [0.0] + [FALL_T] * (len(stops) - 1) + [FALL_T]
        self.journey = Journey(len(stops), falls, pool)
        self.heavy = Journey(len(stops), falls, pool, heavy=True, hang=hang) if main else None
        self.names = frozenset().union(*(b.names for b in self.stops))
        longest = self.heavy or self.journey
        self.before, self.after = longest.land, longest.span - longest.land

    def drops(self, s):
        """(slot, journey, age) of every drop of this path with something to show at s."""
        lo = math.floor((s - self.land - self.after) / SLOT)
        hi = math.floor((s - self.land + self.before) / SLOT) + 1
        out = []
        for k in range(lo, hi + 1):
            heavy = self.main and is_heavy(k)
            if not heavy and (rests(k, self.salt) or makes_way(k * SLOT + self.land, self.main)):
                continue
            journey = self.heavy if heavy else self.journey
            age = s - (k * SLOT + self.land - journey.land)
            if 0.0 <= age < journey.span:
                out.append((k, journey, age))
        return out

    def landings(self, s, within):
        """(slot, s since, heavy) of this path's drops that reached its end in the last
        `within` s."""
        last = math.floor((s - self.land) / SLOT)
        out = []
        for k in range(last - int(within // SLOT) - 1, last + 1):
            age = s - (k * SLOT + self.land)
            heavy = self.main and is_heavy(k)
            if 0.0 <= age < within and (heavy or not (rests(k, self.salt) or makes_way(k * SLOT + self.land, self.main))):
                out.append((k, age, heavy))
        return out


# The rear fan is seen almost edge on. Two pearl images turn slowly
# through that edge, close into one, and draw apart again on both PCs.
GUST_EVERY = 12.0               # s: one gust in each such stretch, somewhere in its middle eight seconds
GUST_T = 1.5
GUST_BEAD = toward(PINK, WHITE, 0.12)


def gust_at(s):
    """q (0 to 1) of the gust blowing at show time s, or None."""
    n = int(s // GUST_EVERY)
    for m in (n - 1, n):
        q = (s - (m * GUST_EVERY + 2.0 + 8.0 * hashf(m, 0x6057))) / GUST_T
        if 0.0 <= q < 1.0:
            return q
    return None


def wound(rim, disc, back):
    return tuple((j, a + (.23 if j in back else 0.)) for j, a in rim), disc


def whirl(buf, rim, disc, s):
    head = (.32 * s + .26 * math.sin(.43 * s)) % TAU
    gap = 1.33 * (1. - math.cos(.84 * s))
    cos = math.cos
    for j, angle in rim:
        a = angle - head
        c = fade(.54 - .39 * cos(a + .86))
        c = toward(c, PEARL, .90 * (.5 + .5 * cos(a)) ** 10)
        buf[j] = toward(c, (255., 127., 176.), .87 * (.5 + .5 * cos(a - gap)) ** 12)
    for j, angle in disc:
        buf[j] = fade(.50 - .27 * cos(angle - head + .75))
    q = gust_at(s)
    if q is not None:
        # A larger drop rolls over the pair and carries the rose away.
        _bead(buf, rim, head + (q - .5) * 1.85, GUST_BEAD, .98, .55,
              smoothstep(q / .34) * smoothstep((1. - q) / .34))


# -- a mapped machine's devices, as a drop sees them ---------------------------------------------------

def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _mean(points):
    n = len(points)
    return (sum(p[0] for p in points) / n, sum(p[1] for p in points) / n, sum(p[2] for p in points) / n)


class Body:
    """One device's lights as a drop sees them: its middle, which way its face looks, how
    big it is, each light's angle round the middle in its own plane (0 at the top and pi at
    the bottom for one that stands upright), and which lights are its rim (its biggest
    rings) and which its disc (the inner rings, which light the blades)."""

    def __init__(self, name, kind, slots, places, rings):
        self.name, self.kind, self.names = name, kind, frozenset((name,))
        groups = {}
        for slot, p, r in zip(slots, places, rings):
            groups.setdefault(r, []).append(p)
        size = {r: sum(math.dist(p, _mean(g)) for p in g) / len(g) for r, g in groups.items()}
        biggest = max(size, key=lambda r: (size[r], len(groups[r])))
        rim = groups[biggest]
        self.middle = _mean(rim)
        n = (0.0, 0.0, 0.0)
        for a, b in zip(rim, rim[1:] + rim[:1]):
            c = _cross(_sub(a, self.middle), _sub(b, self.middle))
            n = (n[0] + c[0], n[1] + c[1], n[2] + c[2])
        length = math.sqrt(_dot(n, n))
        self.normal = (n[0] / length, n[1] / length, n[2] / length) if length > 1e-9 else (0.0, 0.0, 1.0)
        self.upright = abs(self.normal[1]) < 0.5
        self.flat = abs(self.normal[1]) > 0.8
        ref = (0.0, 1.0, 0.0) if self.upright else (1.0, 0.0, 0.0)
        k = _dot(ref, self.normal)
        up = _sub(ref, (k * self.normal[0], k * self.normal[1], k * self.normal[2]))
        length = math.sqrt(_dot(up, up)) or 1.0
        self.up = (up[0] / length, up[1] / length, up[2] / length)
        self.side = _cross(self.normal, self.up)
        self.radius = size[biggest]
        self.lights = [(slot, self._angle(p), size[r] > 0.6 * self.radius) for slot, p, r in zip(slots, places, rings)]
        self._parts()

    def _angle(self, p):
        d = _sub(p, self.middle)
        return math.atan2(_dot(d, self.side), _dot(d, self.up))

    def _parts(self, disc=None):
        self.slots = tuple(j for j, _, _ in self.lights)
        self.rim = tuple((j, a) for j, a, outer in self.lights if outer)
        inner = tuple((j, a) for j, a, outer in self.lights if not outer)
        self.disc = disc or tuple(j for j, _ in inner) or tuple(j for j, _ in self.rim)
        self.inner = tuple((j, 0.0) for j in self.disc)
        self.ring_only = tuple(j for j, _ in self.rim if j not in set(self.disc))
        u, m, r = self.up, self.middle, self.radius
        self.top = (m[0] + r * u[0], m[1] + r * u[1], m[2] + r * u[2]) if self.upright else m
        self.bottom = (m[0] - r * u[0], m[1] - r * u[1], m[2] - r * u[2]) if self.upright else m
        self.passes = passes(self.rim)

    def join(self, other, places):
        """The cooler: its head's ring and its cap's round the same middle, one body, both
        rims; the cap's ring, round the screen, is its disc."""
        self.names = self.names | other.names
        self.lights += [(j, self._angle(places[j]), True) for j in other.slots]
        self._parts(disc=other.slots)


CARD_FANS = (0, 1, 2)           # the card's lit parts (cardlights.PARTS): its three fans,
CARD_TOP, CARD_BACK = 3, 4      # the logo on its top edge and the one on its back
CARD_POOL = (.94, .68, .38)  # the three pools under the film, rose through blue


class Look:
    """Beads on a mapped machine (rig.py's contract). Everything that does not move is
    worked out here from where the lights are; frame() works out only what is asked."""

    def __init__(self, lights):
        self.lights = tuple(lights)
        self.places = tuple(light.at for light in self.lights)
        slots = {}
        for j, light in enumerate(self.lights):
            slots.setdefault(light.device, []).append(j)
        self.slots = {name: tuple(js) for name, js in slots.items()}
        heights = [p[1] for p in self.places if p is not None]
        hi, lo = (max(heights), min(heights)) if heights else (1.0, 0.0)
        span = max(1.0, hi - lo)
        bodies = {}
        for name, js in self.slots.items():
            ls = [self.lights[j] for j in js]
            if len(ls) >= 3 and all(light.at is not None for light in ls):
                bodies[name] = Body(name, ls[0].kind, js, [light.at for light in ls], [light.ring for light in ls])
        # the cooler: its head, joined by the cap round its screen
        self.cooler = None
        for head in sorted((b for b in bodies.values() if b.kind == 'titan'), key=lambda b: b.name)[:1]:
            for cap in sorted((b for b in bodies.values() if b.kind == 'cap'), key=lambda b: b.name):
                if math.dist(cap.middle, head.middle) < 2.0 * head.radius:
                    head.join(cap, self.places)
                    del bodies[cap.name]
                    break
            self.cooler = head
        # the upright fans in stacks: the columns; a fan standing alone: the whirl
        upright = sorted((b for b in bodies.values() if b.upright and b is not self.cooler and b.kind not in ('titan', 'cap')),
                         key=lambda b: (-b.middle[1], b.name))
        stacks = []
        for b in upright:
            for stack in stacks:
                last = stack[-1]
                if math.hypot(b.middle[0] - last.middle[0], b.middle[2] - last.middle[2]) < 30.0 \
                        and last.middle[1] - b.middle[1] > 0.8 * (last.radius + b.radius):
                    stack.append(b)
                    break
            else:
                stacks.append([b])
        self.columns = sorted((s for s in stacks if len(s) > 1), key=lambda c: (round(c[0].middle[0]), round(c[0].middle[2])))
        self.whirls = [s[0] for s in stacks if len(s) == 1][:1]
        self.ceiling = [b for b in bodies.values() if b.flat]
        cards = sorted(name for name, js in self.slots.items() if self.lights[js[0]].kind == 'aorus' and len(js) >= 3)
        self.card = cards[0] if cards else None
        # the main path: the flat fan nearest over the cooler, the cooler, into the pool; with
        # no cooler, the tallest column, into whatever is under it
        self.paths, self.eave, self.main = [], None, None
        columns = list(self.columns)
        if self.cooler is not None:
            over = [b for b in self.ceiling if b.middle[1] > self.cooler.middle[1]
                    and math.hypot(b.middle[0] - self.cooler.middle[0], b.middle[2] - self.cooler.middle[2]) < 70.0]
            self.eave = min(over, key=lambda b: b.middle[1]) if over else None
            self.main = Path(([self.eave] if self.eave else []) + [self.cooler], True, LAND_MAIN, MAIN_SALT, main=True)
            b = self.cooler.bottom
            self.impact = (b[0], b[1] - 120.0, b[2])
        elif columns:
            tallest = max(columns, key=len)
            columns.remove(tallest)
            self.main = Path(tallest, True, LAND_MAIN, MAIN_SALT, main=True)
            b = tallest[-1].bottom
            self.impact = (b[0], b[1] - 60.0, b[2])
        else:
            self.impact = None
        if self.main is not None:
            self.paths.append(self.main)
        for n, column in enumerate(columns):
            salt = int(abs(column[0].middle[0]) * 7 + abs(column[0].middle[2]) * 13) + 101
            self.paths.append(Path(column, False, (LAND_COLUMN + 0.9 * (n % 2)) % SLOT, salt))
        # what stands under it all, light by light: its place in the fade by its height (a
        # light with no place, by where it is along its device), and how deep it sits
        on_rim = {j: outer for b in list(bodies.values()) + ([self.cooler] if self.cooler else []) for j, _, outer in b.lights}
        stood = []
        for j, light in enumerate(self.lights):
            if light.at is not None:
                stood.append(stand(TOP + (FOOT - TOP) * (hi - light.at[1]) / span, light.at[1], 0.0 if on_rim.get(j, True) else POUR_DEEP,
                                   light.at[0] + .64 * light.at[2]))
            else:
                along = light.index / max(1, len(self.slots[light.device]))
                stood.append(stand(0.25 + 0.55 * along, lo + span * (1.0 - along), 0.0))
        self.stood = {name: (js,) + shared([stood[j] for j in js]) for name, js in self.slots.items()}
        self.whirl_parts = [(b.name,) + wound(tuple((j, a) for j, a, outer in b.lights if outer),
                                              tuple((j, a) for j, a, outer in b.lights if not outer),
                                              frozenset(j for j in b.slots if self.lights[j].face < 0)) for b in self.whirls]
        self.flat_away = [(b, math.hypot(b.middle[0] - self.eave.middle[0], b.middle[2] - self.eave.middle[2]))
                          for b in self.ceiling if b is not self.eave] if self.eave else []
        self.away = frozenset(name for b, _ in self.flat_away for name in b.names)

    def frame(self, t, devices=None):
        s = float(t)
        if devices is None:
            asked = frozenset(self.slots)
            order = list(range(len(self.lights)))
        else:
            asked = frozenset(name for name in self.slots if name in devices)
            order = sorted(j for name in asked for j in self.slots[name])
        buf = [(0.0, 0.0, 0.0)] * len(self.lights)
        k = hush(s) if self.main is not None else 1.0
        for name in asked:
            js, distinct, index = self.stood[name]
            colours = poured(distinct, s, k)
            for j, u in zip(js, index):
                buf[j] = colours[u]
        for name, rim, disc in self.whirl_parts:
            if name in asked:
                whirl(buf, rim, disc, s)
        if self.card in asked:
            self._card(buf, s, k)
        for path in self.paths:
            # a path is drawn when one of its stops is asked, the main one also when any of the
            # rest of the radiator is (its drops light it while they gather under the eave: _gather)
            if path.names & asked or path.main and self.away & asked:
                for n, journey, age in path.drops(s):
                    colour = bead_colour(n)
                    ride(buf, journey, age, colour, self.places, path.stops, asked, 26.0, self.impact)
                    if path.main and self.eave is not None:
                        self._gather(buf, journey, age, colour, asked)
        if self.impact is not None:
            self._shock(buf, order, s)
        return [held(buf[j]) for j in order]

    def _gather(self, buf, journey, age, colour, asked):
        """While a bead gathers under the eave, the rest of the radiator's light runs to it:
        the fan straight over it brightens with it, those further along send it a wave; as
        the bead lets go, what is left there soaks away over a third of a second."""
        end = journey.phases[0][1]              # the end of its forming under the eave
        if not 0.0 <= age < end + 0.35:
            return
        p = min(1.0, age / end)
        left = 1.0 - smoothstep((age - end) / 0.35) if age > end else 1.0
        gloss = toward(colour, WHITE, GLOSS)
        for b, d in self.flat_away:
            if b.names & asked:
                if d < 30.0:
                    w = 0.55 * smoothstep(p)
                else:
                    w = 0.6 * math.exp(-((d - 260.0 * (1.0 - p)) / 70.0) ** 2) * smoothstep(p / 0.3)
                w *= left
                if w >= 0.001:
                    for j in b.slots:
                        candy(buf, j, w, gloss)

    def _card(self, buf, s, k):
        """The pool: the card's three fans rest rose to blue with a slow shimmer through
        them, its logos teal and royal; a drop lands on the middle one and blooms out to the
        others in its colour, which they let go along the fade. A heavy one lands on all
        three at once, whiter, and stays longer."""
        js = self.slots[self.card]
        fans = [js[i] for i in CARD_FANS if i < len(js)]
        sin = math.sin
        for n, j in enumerate(fans):
            r, g, b = fade(CARD_POOL[n] + 0.05 * sin(TAU * s / 7.3 + 1.1 * n))
            buf[j] = (r * k, g * k, b * k)
        if len(js) > CARD_TOP:
            r, g, b = fade(0.12 + 0.05 * sin(TAU * s / 9.1))
            buf[js[CARD_TOP]] = (r * k, g * k, b * k)
        if len(js) > CARD_BACK:
            r, g, b = fade(0.48 + 0.06 * sin(TAU * s / 11.3 + 2.0))
            buf[js[CARD_BACK]] = (r * k, g * k, b * k)
        if self.main is None:
            return
        for n, age, big in self.main.landings(s, 2.0 * SLOT):
            colour = bead_colour(n)
            glint = toward(colour, WHITE, 0.45 if big else GLINT)
            for m, j in enumerate(fans):
                a = age - (0.0 if m == 1 or big else 0.32)
                if a <= 0.0:
                    continue
                flash = smoothstep(a / 0.12) * math.exp(-a / (0.6 if big else 0.49))
                stain = min(1.0, a / 0.2) * max(0.0, 1.0 - a / (4.0 if big else 2.2)) ** 1.6
                candy(buf, j, (.85 if big else .66 if m == 1 else .47) * stain, colour)
                # The reflected crown folds back in from the outer fans.
                echo = a - (1.12 if m == 1 else .46)
                if 0. < echo < 1.6:
                    candy(buf, j, .39 * math.sin(math.pi * echo / 1.6) ** 2, glint)
                candy(buf, j, flash * (1.0 if big else 0.8), glint)
            if len(js) > CARD_TOP and age > 0.05:
                a = age - 0.05
                candy(buf, js[CARD_TOP], smoothstep(a / 0.12) * math.exp(-a / 0.4), toward(colour, WHITE, 0.3))

    def _shock(self, buf, order, s):
        """A heavy drop's landing runs up through the case as a ring of its colour."""
        n, at = heavy_near(s)
        age = s - at
        if not 0.0 <= age < 1.6:
            return
        colour = toward(bead_colour(n), WHITE, 0.3)
        r = SHOCK_MPS * 1000.0 * age
        left = (1.0 - age / 1.6) ** 1.5 * smoothstep(age / 0.12)
        ix, iy, iz = self.impact
        places, exp, sqrt = self.places, math.exp, math.sqrt
        for j in order:
            p = places[j]
            if p is not None:
                w = exp(-((sqrt((p[0] - ix) ** 2 + (p[1] - iy) ** 2 + (p[2] - iz) ** 2) - r) / SHOCK_MM) ** 2) * left
                if w >= 0.004:
                    candy(buf, j, min(1.0, 1.1 * w), colour)


# -- this PC ---------------------------------------------------------------------------------------------
# This PC is not mapped the way a slave is: its fans are linkmap.py's flat sketch (x from the
# front 0 to the rear 1, y from the top 0 to the bottom 1, each light's angle clockwise from the
# top), the canvas the drops are drawn on. Where a light really is, in the case's millimetres, is
# worked out as the 3D page stands its fan (case-fans.js, setCaseFanPose): the fan's middle and
# turn from the layout the page reads (fan-layout.json in the state folder), the light on its ring
# at its sketch angle, clockwise from the top as the fan's lit face is seen. The sketch's x runs
# from the front to the rear while that angle runs clockwise as the glass sees a fan, so inside a
# fan that faces the glass or the roof the sketch's lights are drawn the mirror way round; these
# places are not (drawn the mirror way, a fan's front half would show on its rear half). Without
# the page's layout, looks.FAN_MM and FACING stand in (COPY).
# The same journeys and clock run on it, so a drop lands in this PC's pool at the same instant
# and in the same colour as in a mapped machine's, the two whirls turn together, and the heavy
# drop falls on both at once.
SIDE, FRONT, REAR = (15, 18, 13), (14, 16, 17), 1
COLD, FLOOR = (2, 4, 6), (5, 3)
FACING = {**dict.fromkeys(FRONT + (REAR,), 'x'), **dict.fromkeys(SIDE + COLD, 'z'), **dict.fromkeys(FLOOR, 'y')}
RING_MM = {True: 60.0, False: 22.0}         # a ring's radius in mm: outer, inner
LAYOUT_MM, LAYOUT_AT = 65.0, (0.0, 260.0, 0.0)      # the page's layout units (case-fans.js MM_PER_LAYOUT_UNIT, CASE_LAYOUT_ORIGIN)
TURN = {'x': (0.0, 90.0, 0.0), 'z': (0.0, 0.0, 0.0), 'y': (-90.0, 0.0, 0.0)}    # a FACING as the page's layout turns a fan, degrees


def _turn(degrees):
    """A fan's turn as the page applies it (three.js, Euler order XYZ): the matrix, by rows."""
    ax, ay, az = (math.radians(a) for a in degrees)
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    return ((cy * cz, -cy * sz, sy),
            (cx * sz + sx * sy * cz, cx * cz - sx * sy * sz, -sx * cy),
            (sx * sz - cx * sy * cz, sx * cz + cx * sy * sz, cx * cy))


COPY = {ch: (FAN_MM[ch], _turn(TURN[FACING[ch]])) for ch in FACING}


def stood_fans(path=None):
    """{channel: (its middle in mm, its turn)} for this PC's fans as the 3D page stands them,
    from the page's own layout (`path`, or fan-layout.json in the state folder), so that a fan
    moved or turned on the page moves here too. A file the page would not take (not version
    2, a fan missing or not whole) or no file at all: COPY."""
    from ...map import linkmap as _lm
    try:
        if path is None:
            from ...engine.state import STATE_DIR
            path = STATE_DIR / 'fan-layout.json'
        held = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))     # (this file's Path is a drop's)
        fans = held['fans']
        if held.get('version') != 2 or len(fans) != len(_lm.FANS):
            return dict(COPY)
        stood = {}
        for ch in _lm.FANS:
            fan = fans[f'fan-{ch}']
            at, turn = fan['position'], fan['rotation']
            for v in (at, turn):
                if type(v) is not list or len(v) != 3 or not all(type(n) in (int, float) and math.isfinite(n) and abs(n) <= 10000 for n in v):
                    return dict(COPY)
            stood[ch] = (tuple(n * LAYOUT_MM + o for n, o in zip(at, LAYOUT_AT)), _turn(turn))
        return stood
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return dict(COPY)


def fan_places(stood):
    """Each light's place in mm, in strand order, its fan standing as `stood` has it: the
    light's sketch angle on its ring in the fan's own plane (x right and y up as the lit face
    is seen), turned and set where the fan stands."""
    from ...map import linkmap as _lm
    out = []
    for led in _lm.LEDS:
        (cx, cy, cz), m = stood[led.ch]
        r = RING_MM[led.outer]
        x, y = r * math.sin(led.angle), r * math.cos(led.angle)
        out.append((cx + m[0][0] * x + m[0][1] * y, cy + m[1][0] * x + m[1][1] * y, cz + m[2][0] * x + m[2][1] * y))
    return tuple(out)


# linkmap.py, the twelve fans' stage, is loaded where it is first needed, and what is made of it is made
# then: a Scene needs it, a Look never does. So a machine that loads this file for its Look alone (a
# slave, a PC whose hubs are lit by its own map) builds nothing of those fans.

@lru_cache(maxsize=None)
def sketch():
    """Each light's place on linkmap's flat sketch, in strand order: the canvas the drops are drawn on."""
    from ...map import linkmap as _lm
    return tuple((led.x, led.y, 0.0) for led in _lm.LEDS)


@lru_cache(maxsize=None)
def copy_places():
    """Each light's place in mm by the copy (COPY); a Scene works from the page's layout (Scene.mm)."""
    return fan_places(COPY)


def __getattr__(name):
    """SKETCH and MM, the names this file gives sketch() and copy_places() by: each made when it is
    first asked for."""
    if name == 'SKETCH':
        return sketch()
    if name == 'MM':
        return copy_places()
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


class _Fan:
    """One of this PC's fans as a drop sees it: Body's fields, on the sketch. A QX's back
    rim stands where its front one does, so a drop is drawn on the front one and `twins`
    copies it across (the same colours for half the work)."""
    upright = True

    def __init__(self, ch):
        from ...map import linkmap as _lm
        self.name, self.names = ch, frozenset((ch,))
        leds = _lm.FAN_LEDS[ch]
        _, _, cx, cy = _lm.FANS[ch]
        self.middle = (cx, cy, 0.0)
        front = {(round(led.x, 9), round(led.y, 9)): led.i for led in leds if led.outer and led.idx < 12}
        self.twins = tuple((front[(round(led.x, 9), round(led.y, 9))], led.i) for led in leds
                           if led.outer and led.idx >= 12 and (round(led.x, 9), round(led.y, 9)) in front)
        backs = {i for _, i in self.twins}
        self.slots = tuple(led.i for led in leds if led.i not in backs)
        self.rim = tuple((led.i, (led.angle + math.pi) % TAU - math.pi) for led in leds if led.outer and led.i not in backs)
        self.disc = tuple(led.i for led in leds if not led.outer)
        self.inner = tuple((j, 0.0) for j in self.disc)
        self.ring_only = ()
        self.top = (cx, cy - _lm.R_OUTER, 0.0)          # the sketch's y runs down
        self.bottom = (cx, cy + _lm.R_OUTER, 0.0)
        self.passes = passes(self.rim)


# The desk catches a drop between two landings in the cases.
LAND_DESK = LAND_COLUMN
KB_FALL = 1.28
GOLDEN = .618033988749895


def desk_landings(s, within):
    """The desk impacts in the last `within` seconds, including heavy drops."""
    out = []
    for i in range(math.ceil(within / SLOT)):
        for n, age, big in rain(s - i * SLOT, True):
            if 0. <= age < SLOT and i * SLOT + age < within:
                out.append((n, i * SLOT + age, big))
    return out


# The four Corsair logos (the keyboard bar's middle block, the mouse's palm, the pad's hub, the
# stand's post) are one bead on a string, the same colour at the same moment on all four.
# Their music is the side column's: the
# drop that is about to land in the towers' pools hangs on the four of them. As the case's bead
# gathers on its last fan they turn to its colour and swell, they let go as it does, are at
# their brightest as it lands on the beat, and keep its colour, settling, until the next one
# gathers: teal, pink, teal, with the pool. A slot the column lets go by, they keep what they
# have. The heavy drop gathers on them for as long as it hangs in the case: while everything
# else holds its breath and dims they fill, and they ring with its shock. They have no clock:
# every moment is one of the main path's, asked of the same functions (rests, makes_way,
# heavy_slot), and the four agree because each is this one function of the show time.
LOGO_HELD = 0.54                # how bright the four stand between two drops (the bead that landed, settled)
LOGO_SETTLE = (2.45, 3.4)    # s they take to settle to it after a drop; after the heavy one
LOGO_GLINT = (0.44, 0.55)       # toward white as the drop lands; the heavy one
LOGO_RING = (0.46, 0.72)        # s that gloss rings away in (the pool's pulse; the shock's)
LOGO_TRIM = {'kb': 1.0, 'mouse': 1.0, 'pad': 1.0, 'stand': 1.0}     # each logo's share of it, so the four look alike


def logo_lands(k, salt):
    """Whether a drop lands in this PC's pool on slot k (the main path's, by its salt): the
    heavy one always, any other unless the path rests or it makes way for the heavy one."""
    return is_heavy(k) or not (rests(k, salt) or makes_way(k * SLOT + LAND_MAIN, True))


@lru_cache(maxsize=256)
def logo_drops(k, salt):
    """The drop that landed last by slot k and the next one after it, each (when it lands,
    its colour, 1 for the heavy one). Never more than three slots go by without a landing.
    (Kept for the asking, as rests is: two whole numbers give the same answer every time.)"""
    last = next(n for n in range(k, k - 8, -1) if logo_lands(n, salt))
    coming = next(n for n in range(k + 1, k + 9) if logo_lands(n, salt))
    return tuple((n * SLOT + LAND_MAIN, bead_colour(n), int(is_heavy(n))) for n in (last, coming))


_LOGO = (None, None, None)      # the last logo_bead asked, (s, salt, answer): the four ask it for one moment (as _NEAR)


def logo_bead(s, salt):
    """The four logos' colour at show time s, at full brightness: a function of s alone.
    (Its last answer is kept for the next asking at the same moment, as heavy_near's is.)"""
    global _LOGO
    kept = _LOGO
    if kept[0] == s and kept[1] == salt:
        return kept[2]
    (landed, colour, big), (lands, coming, heavy) = logo_drops(math.floor((s - LAND_MAIN) / SLOT), salt)
    since = s - landed
    settle = LOGO_SETTLE[big]
    level = LOGO_HELD + (1.0 - LOGO_HELD) * (1.0 - since / settle) ** 1.6 if since < settle else LOGO_HELD
    gloss = LOGO_GLINT[big] * math.exp(-since / LOGO_RING[big])
    form = HEAVY_FORM if heavy else FORM_T
    age = s - (lands - FALL_T - form)           # the next bead's, as the column's last fan and the stand count it
    if age > 0.0:
        if age < form:                          # it gathers: they turn to it and swell
            w = smoothstep(age / form)
            gloss = gloss * (1.0 - w) + GLOSS * w
        else:                                   # it has let go: brightest as it lands
            w = 1.0
            x = (age - form) / FALL_T
            gloss = GLOSS + (LOGO_GLINT[heavy] - GLOSS) * x * x
        if coming != colour:                    # (a heavy one's colour comes in the time any drop's does; it then goes on filling)
            colour = hue_lerp(colour, coming, smoothstep(age / FORM_T)) if age < FORM_T else coming
        level += (1.0 - level) * w
    r, g, b = colour
    out = ((r + (255.0 - r) * gloss) * level, (g + (255.0 - g) * gloss) * level, (b + (255.0 - b) * gloss) * level)
    _LOGO = (s, salt, out)
    return out


def pulse(age, peak, end):
    """A soft attack and an eased return to still water. Zero outside the event."""
    if not 0. < age < end:
        return 0.
    p = age / peak if age < peak else (end - age) / (end - peak)
    return p * p * (3. - 2. * p)


@lru_cache(maxsize=8)
def rain(s, desk=False):
    """Signed seconds from impact. Include the next drop while it gathers
    and keep the last ripple even when the next slot is a rest."""
    drops = []
    heavy, at = heavy_near(s)
    off = LAND_DESK if desk else LAND_MAIN
    n = math.floor((s - off) / SLOT)
    for i in (n, n + 1):
        land = i * SLOT + off
        if desk:
            if at - HEAVY_FORM - 2.5 < land < at + 2.6:
                continue
        elif i == heavy or not logo_lands(i, MAIN_SALT):
            continue
        if -SLOT < s - land < SLOT:
            drops.append((i, s - land, False))
    if -HEAVY_FORM - KB_FALL <= s - at < SLOT:
        drops.append((heavy, s - at, True))
    return tuple(drops)


GLASS = tuple(toward(c, WHITE, .43) for c in BEADS)


def wave(distance):
    """One bright front, followed by the much softer inner reflection."""
    return math.exp(-distance * distance) + .38 * math.exp(-((distance + 2.45) ** 2) * .76)


def sticks(s):
    """Two suspended strings. The outer pearl falls later but catches
    the first at the foot. Broad shoulders span the sticks' 10 Hz steps."""
    rows = [[fade(.19 + .15 * i + .08 * side + .065 * math.sin(.51 * s + i)) for i in range(5)]
            for side in range(2)]
    for slot, age, big in rain(s):
        for side, row in enumerate(rows):
            p = 1. + age / ((2.8 if big else 2.2) - .55 * side)
            w = pulse(p, .44, 1.45)
            if w:
                y = 4. * min(1., p) ** 1.55
                for i in range(5):
                    candy(row, i, w * math.exp(-.52 * (i - y) ** 2), GLASS[slot % 2])
            for i in range(5):
                candy(row, i, .46 * pulse(age - (4 - i) * .15, .39, 1.5), BEADS[slot % 2])
    return rows


def case_rain(s, count):
    """The strip and its two visible tail lights. The ring of the power
    button shares the first three pixels, so let the front widen there."""
    row = [fade(.34 + .50 * i / 14 + .085 * math.sin(.6 * s - .35 * i)) for i in range(15)]
    for slot, age, big in rain(s):
        for i in range(15):
            d = abs(i - 8)
            front = age - .135 * d
            w = pulse(front, .38, 1.64) + .34 * pulse(front - 1., .48, 1.7)
            candy(row, i, w * (.98 if big else .78), GLASS[slot % 2])
    return row[:count] + [row[-1]] * max(0, count - len(row))


class Scene:
    """The twelve fans and the desk, all reading the same two sets of landings."""

    def __init__(self):
        from .. import kb_looks
        from ...devices import lt100, mm700, nightsword, st100
        from ...map import linkmap as lm
        from ..anims import KeyPainter
        self.kb_looks, self.mm700, self.nightsword, self.st100 = kb_looks, mm700, nightsword, st100
        self.lt100 = lt100
        self.sketch = sketch()
        fans = {ch: _Fan(ch) for ch in lm.FANS}
        self.asked = frozenset(fans)
        self.main = Path([fans[ch] for ch in SIDE], True, LAND_MAIN, MAIN_SALT, main=True, hang=1)
        self.twins = tuple(pair for ch in SIDE + FRONT for pair in fans[ch].twins)
        self.front = Path([fans[ch] for ch in FRONT], False, LAND_COLUMN, 0xF207)
        self.sink = (lm.FANS[SIDE[-1]][2], lm.FANS[SIDE[-1]][3] + lm.R_OUTER + .16, 0.)
        at = stood_fans()
        self.mm = mm = fan_places(at)
        top, low = max(p[1] for p in mm), min(p[1] for p in mm)
        lands = at[SIDE[-1]][0]
        self.impact = (lands[0], 60., lands[2] + 30.)
        self.poured = tuple(j for ch in SIDE + FRONT for j in fans[ch].slots)
        self.stood, self.stood_index = shared([
            stand(TOP + (FOOT - TOP) * (top - mm[j][1]) / (top - low), mm[j][1],
                  0. if lm.LEDS[j].outer else POUR_DEEP, mm[j][0] + .64 * mm[j][2])
            for j in self.poured])
        back = frozenset(l.i for l in lm.FAN_LEDS[REAR] if 12 <= l.idx < 24 or l.idx >= 30)
        self.whirl = wound(tuple((l.i, l.angle) for l in lm.FAN_OUTER[REAR]),
                           tuple((l.i, l.angle) for l in lm.FAN_INNER[REAR]), back)
        # Fold the vertical stack onto the three low windows, the lowest
        # fan closest to the impact. Mirror top to bottom within each ring.
        self.windows = []
        for ch, above in zip(COLD, reversed(SIDE)):
            groups = {}
            for led in lm.FAN_LEDS[ch]:
                x, y, _ = mm[led.i]
                source = min((l for l in lm.FAN_LEDS[above] if l.outer == led.outer),
                             key=lambda l: math.cos(l.angle + led.angle))
                key = (source.i, round(x, 6), round(y - at[ch][0][1], 6))
                groups.setdefault(key, []).append(led.i)
            for (src, x, y), slots in groups.items():
                self.windows.append((slots, src, abs(x - lands[0]), x / 64., y / 60.))
        self.floor = [(fans[ch].disc, tuple(j for j, _ in fans[ch].rim)) for ch in FLOOR]
        self.keys = KeyPainter()
        self.keys_dim = tuple(dim(c, .73) for c in FADE)
        self.key_glass = [(i, .10 + .81 * y / kb_looks.H, .49 * x + .76 * y)
                          for i, x, y in kb_looks.KEYS]
        self.band = [(i, min(a, 1. - a), math.cos(TAU * a)) for i, a in st100.ANGLE.items()]

    @staticmethod
    def render_case(s):
        """The slower workers sample one full-colour picture. The board
        gets three fixed dyes to run through its own hardware fades."""
        return case_rain(s, 64), sticks(s), [BLUE, LILAC, PINK]

    def logo(self, s, light):
        """The logos' one colour at show time s, as `light` (a LOGO_TRIM name) shows it."""
        k = LOGO_TRIM[light]
        r, g, b = logo_bead(s, self.main.salt)
        return (r, g, b) if k == 1.0 else (r * k, g * k, b * k)

    # -- the fans ------------------------------------------------------------------------------------
    def render(self, frame, t, dt):
        s = frame.show
        buf = frame.buf
        k = hush(s)
        colours = poured(self.stood, s, k)
        for i, u in zip(self.poured, self.stood_index):
            buf[i] = colours[u]
        whirl(buf, *self.whirl, s)
        for path in (self.main, self.front):
            for n, journey, age in path.drops(s):
                ride(buf, journey, age, bead_colour(n), self.sketch, path.stops, self.asked, 0.043, self.sink)
        for a, b in self.twins:
            buf[b] = buf[a]
        self._pool(buf, s, k)
        self._shock(buf, s)

    def _pool(self, buf, s, k):
        """The reflection is the light actually on the strand. A ripple
        opens a silver edge in it, then a second fainter one behind."""
        waves = self.main.landings(s, 3.2)
        moving = [(age * 265., 1. / (85. if big else 58.),
                   pulse(age, .28, 3.2) * (1.18 if big else .83), GLASS[n % 2])
                  for n, age, big in waves]
        sin, exp = math.sin, math.exp
        water = dim(TEAL, k)
        for slots, src, distance, x, y in self.windows:
            d = y - .39 * sin(x - .62 * s) - .2 * sin(.41 * s + 1.6 * x)
            edge = exp(-6. * d * d)
            base = fade(.79 - .037 * x - .18 * y + .063 * sin(.4 * s - x))
            # Weight the three contributions once for all the channels.
            reflection = .22 + .50 * edge
            foam = .62 * edge
            direct = (1. - reflection) * (1. - foam) * k
            reflection *= 1. - foam
            r, g, b = buf[src]
            c = (direct * base[0] + reflection * r + foam * water[0],
                 direct * base[1] + reflection * g + foam * water[1],
                 direct * base[2] + reflection * b + foam * water[2])
            for radius, inv, strength, light in moving:
                delta = (distance - radius) * inv + .44 * d
                if -5. < delta < 3.:
                    c = toward(c, light, strength * wave(delta) * (.81 + .19 * edge))
            for j in slots:
                buf[j] = c
        for m, (inside, outside) in enumerate(self.floor):
            for rim, row in enumerate((inside, outside)):
                c = dim(fade(.87 - .23 * rim + .1 * sin(.56 * s + m)), k)
                for n, age, big in waves:
                    a = age - .34 * m - .23 * rim
                    w = pulse(a, .23, 1.41) + .33 * pulse(a - .93, .36, 1.54)
                    c = toward(c, GLASS[n % 2], w * (1. if big else .78))
                for j in row:
                    buf[j] = c

    def _shock(self, buf, s):
        n, at = heavy_near(s)
        age = s - at
        if not 0.0 <= age < 1.6:
            return
        colour = toward(bead_colour(n), WHITE, 0.3)
        r = SHOCK_MPS * 1000.0 * age
        left = (1.0 - age / 1.6) ** 1.5 * smoothstep(age / 0.12)
        ix, iy, iz = self.impact
        exp, sqrt = math.exp, math.sqrt
        for i, (x, y, z) in enumerate(self.mm):
            w = exp(-((sqrt((x - ix) ** 2 + (y - iy) ** 2 + (z - iz) ** 2) - r) / SHOCK_MM) ** 2) * left
            if w >= 0.004:
                candy(buf, i, min(1.0, 1.1 * w), colour)

    def render_kb(self, frame, t, dt):
        """A bead already slipping down the glass is overtaken by one
        released from the bar. They close, then throw out a double crown."""
        kl, row, s = self.kb_looks, frame.kb, frame.show
        sin = math.sin
        k = hush(s)
        level = .73 * k
        table = self.keys_dim
        for i, pos, phase in self.key_glass:
            index = int(FADE_N * (pos + .13 * sin(phase - .58 * s)))
            base = table[index if index < FADE_N else FADE_N]
            row[i] = base if k == 1. else dim(base, k)
        for i, x in kl.BAR:
            row[i] = dim(fade(.26 + .13 * sin(.59 * x - .46 * s)), level)
        for desk in (True, False):
            for n, age, big in rain(s, desk):
                if big and not desk:
                    continue
                # Keep the forming bead clear of the logo in the middle.
                side = (n + int(desk)) % 2
                x = 1.4 + 5.3 * ((n * GOLDEN + .28 * desk) % 1.)
                x = x if side else kl.W - x
                self._run(row, n, age, big, x, 1. if desk else .68)
        row[kl.LOGO] = self.logo(s, 'kb')

    def _run(self, row, n, age, big, x, level):
        kl = self.kb_looks
        bead, gloss = bead_colour(n), GLASS[n % 2]
        form = HEAVY_FORM if big else FORM_T
        p = 1. + age / KB_FALL
        if p < .23:
            fill = smoothstep((age + KB_FALL + form) / form)
            wet = level * fill * (1. - smoothstep(p / .23))
            if wet:
                kl.bar_spot(row, x, toward(bead, WHITE, .43 * fill), wet, 1.23 - .59 * fill)
        if -.46 < p < 1.:
            # Two different paths meet at p=.78. The little one moves
            # first. Its last glint passes to the head of the larger one.
            gap = 1. - smoothstep((p - .26) / .52)
            y = kl.BAR_Y + (6. - kl.BAR_Y) * max(p, 0.) ** 1.58
            if gap:
                small = y + gap * 2.95 * smoothstep((p + .46) / .81)
                kl.spot(row, x + (1.45 if n % 2 else -1.45) * gap, small, gloss,
                        .83 * level * gap * smoothstep((p + .46) / .38), .70, .71, caps=True)
            if p > 0.:
                gain = level * smoothstep(p / .21)
                kl.spot(row, x, y - 1.08, bead, .52 * gain, 1., 1.24, caps=True)
                kl.spot(row, x, y, gloss, gain, 1.12 if big else .84, .84, caps=True)
        elif 0. <= age < 2.45:
            left = 1. - smoothstep(age / .77)
            kl.spot(row, x, 4.92, bead, .52 * level * left, 1., 1.24, caps=True)
            kl.spot(row, x, 6., gloss, level * left, 1.12 if big else .84, .84, caps=True)
            # The rim opens in both directions. A little pearl rises
            # off the pool at the centre and falls through the same hole.
            crown = pulse(age, .25, 1.68) * level
            run = (8. if big else 5.7) * (1. - math.exp(-1.68 * age))
            for end in (x - run, x + run):
                kl.spot(row, end, 6. - .32 * crown, gloss, crown, 1.31, .74, caps=True)
            if age < 1.21:
                kl.spot(row, x, 6. - 1.9 * math.sin(math.pi * age / 1.21), gloss,
                        .68 * level * pulse(age, .56, 1.21), .75, .69, caps=True)

    def render_towers(self, frame, t, dt):
        """The wall sees a whole palm of colour at once. A pair of soft
        patches merges on the way down each post. The foot holds that
        colour as a much fainter reflection opens upward behind it."""
        lt, s, row = self.lt100, frame.show, frame.towers
        level = .94 * hush(s)
        for side in range(lt.TOWERS):
            base = side * lt.PER_TOWER
            # Wire order: the foot, then the bottom of the strip upwards.
            row[base] = fade(.77 + .105 * math.sin(.47 * s + side))
            for j in lt.STRIP:
                h = (j - 1) / (len(lt.STRIP) - 1)
                pos = .90 - .79 * h + .11 * math.sin(6.1 * h + .42 * s + 1.3 * side)
                row[base + j] = dim(fade(pos), level)
            for n, age, big in rain(s, desk=bool(side)):
                bead = bead_colour(n)
                duration = HEAVY_FORM if big else 3.26
                p = 1. + age / duration
                if 0. < p < 1.33:
                    head = 1. - min(1., p) ** 1.64
                    lead = .72 * (1. - min(1., p))
                    gain = pulse(p, .68, 1.33)
                    for j in lt.STRIP:
                        h = (j - 1) / (len(lt.STRIP) - 1)
                        w = math.exp(-((h - head) / .19) ** 2)
                        pearl = math.exp(-((h - lead) / .135) ** 2)
                        candy(row, base + j, gain * (.75 * w + .46 * pearl), bead)
                        candy(row, base + j, .39 * gain * w * pearl, PEARL)
                if age > -.45:
                    candy(row, base, pulse(age + .45, .79, 3.36), GLASS[n % 2])
                if 0. < age < 3.:
                    for j in lt.STRIP:
                        h = (j - 1) / (len(lt.STRIP) - 1)
                        candy(row, base + j, .49 * pulse(age - h * 1.41, .49, 1.58), bead)

    def render_pad(self, frame, t, dt):
        """The long edge takes the keyboard's splash. The short edge at
        the mouse takes it later and holds the right post's reflection."""
        s, row = frame.show, frame.pad
        row[0] = fade(.40 + .145 * math.sin(.42 * s))
        row[1] = fade(.71 + .115 * math.sin(.42 * s - .64))
        for desk in (True, False):
            for n, age, big in rain(s, desk):
                if big and not desk:
                    continue
                for j in range(2):
                    lag = (.08, .53)[j] if desk else (.58, .11)[j]
                    w = pulse(age - lag, .56, 2.91)
                    candy(row, j, w * (.93 if big else .73), bead_colour(n))
        for dial in frame.dials:
            if dial.pressed is not None:
                candy(row, 1, .56 * pulse(dial.pressed, .4, 1.44), PEARL)
        row[self.mm700.LOGO] = self.logo(s, 'pad')

    def render_mouse(self, frame, t, dt):
        s, row = frame.show, frame.mouse
        for j, pos in ((0, .18), (1, .39), (3, .84)):
            row[j] = fade(pos + .1 * math.sin(.52 * s - j))
        for n, age, big in rain(s, True):
            for j, lag in ((0, .35), (1, .57), (3, .95)):
                candy(row, j, .88 * pulse(age - lag, .38, 1.63), GLASS[n % 2] if j == 1 else bead_colour(n))
        row[self.nightsword.LOGO] = self.logo(s, 'mouse')

    def render_stand(self, frame, t, dt):
        """A drop runs off the post. Its reflection parts around the
        headset and closes again at the front of the base."""
        s, row = frame.show, frame.stand
        for j, _, x in self.band:
            row[j] = fade(.56 - .28 * x + .094 * math.sin(.53 * s - x))
        for n, age, big in rain(s):
            for j, arc, _ in self.band:
                a = age - 2.45 * arc
                candy(row, j, pulse(a, .36, 1.76), bead_colour(n))
                candy(row, j, .62 * pulse(a, .27, .82), GLASS[n % 2])
        row[self.st100.LOGO] = self.logo(s, 'stand')

    def render_deck(self, frame, t, dt):
        """The two uncovered keys catch one pearl from opposite sides.
        Keep painting the full six under the key pictures."""
        s = frame.show
        want = {j: fade((.32 if j < 3 else .73) + .1 * math.sin(.63 * s - j))
                for j in self.keys.keys}
        for n, age, big in rain(s, True):
            for j in want:
                col = j % 3 if n % 2 else 2 - j % 3
                lag = .44 * col + (1.32 if j >= 6 else 0.)
                w = pulse(age + 2.21 - lag, .69, 2.35)
                if w:
                    want[j] = toward(want[j], GLASS[n % 2], .89 * w)
        self.keys.show(frame, want, dt)

    def render_rings(self, frame, t, dt, dials):
        """Twin rivulets from the top of each dial meet on the near edge.
        The dial's own light still rides under the finger."""
        s, row = frame.show, frame.rings
        drops = rain(s, True)
        for side, dial in enumerate(dials):
            for j, turn in enumerate(RING_ANGLE):
                arc = min(turn, 1. - turn)
                colour = fade(.18 + arc + .19 * side + .075 * math.sin(.52 * s - turn * TAU))
                for n, age, big in drops:
                    a = age + 2.67 - 1.9 * arc - .39 * side
                    colour = toward(colour, GLASS[n % 2], pulse(a, .51, 1.94))
                head, trail = dial.ride(turn)
                colour = toward(colour, TEAL if not side else PINK, .83 * trail)
                if dial.pressed is not None:
                    head = max(head, pulse(dial.pressed - .69 * arc, .24, .95))
                row[4 * side + j] = toward(colour, PEARL, head)

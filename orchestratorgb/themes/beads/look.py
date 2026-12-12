"""Beads on the whole rig: one rain, falling on the show's clock.

The idea. Beads of colour in the theme's candy fade gather wherever a machine's lights hang
lowest, swell, quiver, let go and fall through whatever is below them, and what they land in
answers. Every machine is rained on by the same clock: a drop lands in each tower's pool at
the same instant, in the same colour (teal and pink take turns, as the desk's beads do),
and about every hundred seconds the rain gathers one heavy drop: the light of what it
hangs from runs into it, the rest of the machine holds its breath, and it lands on both PCs
at once, its shock running up through each case. No drop crosses from one tower to the
other: they are two vessels under one sky, in step.

What does what is found from where the lights are (a machine's map), not from names:
- A stack of upright fans (a column) is a drip chain: a bead forms at the bottom of the top
  fan's rim, falls, splashes on the next fan's top, runs down both sides of its rim, gathers
  at its bottom and goes on, and soaks into the last fan; on the off-beat.
- The cooler is the heart. A bead gathers under the flat fan nearest over it (the
  radiator's, whose light runs to it), falls onto the cooler, splashes, runs down both its
  flanks (the right one is what shows through the glass), hangs at its bottom and falls
  into the pool. The heavy drop hangs there.
- The graphics card is the pool: its three fans take each drop's colour as it lands and let
  it go again, like ink in water; a heavy drop sets all of it ringing.
- A fan that stands alone (the rear exhaust) is the whirl: the whole fade wound round it,
  turning, the one ring it is wrapped round, as on this PC's rear fan (Scene); both whirls
  turn in step.
- Everything under the drops is the standing fade, poured: teal at the top of a case to pink
  at the bottom, slow syrupy swells running down through it.
On this PC the same clock and journeys run on its own fans (Scene): the side column drips
into the pool at the bottom of the case (the cold row is its side, seen through the glass,
its surface the cold ribbon that every landing runs along; the floor pair its face), the
front column drips on the off-beat, the rear fan whirls; and on the desk one drop a slot
gathers on the keyboard's bar, the pad is the desk's pool and the stand a small fountain
in step with the case. The four Corsair logos on the desk (the keyboard's, the mouse's, the
pad's, the stand's) are one bead of the side column's, the same on all four (logo_bead).

This file holds both halves of the theme: `Look` for a mapped machine (rig.py has its
contract) and `Scene` for this PC and its desk (engine.py and anims.py have a scene's). What
falls at the same moment on both takes its time from the show time through the same
functions below (the clock, the journeys). Nothing rolls dice and nothing keeps memory from
one frame to the next, except the scene's rings, which answer the knobs.
"""
from bisect import bisect_left, bisect_right
from functools import lru_cache
import json
import math
import pathlib

from ..looks import FAN_MM, RING_ANGLE, hashf, hue_lerp, palette, smoothstep, swell, toward

TAU = 2.0 * math.pi
WHITE = (255.0, 255.0, 255.0)

# -- the clock both PCs share ------------------------------------------------------------------

SLOT = 3.6                      # s from one drop to the next on a path (the desk's drip clock)
TEAL, PINK = palette(0.06), palette(1.0)        # the beads' two colours, taking turns
BEADS = (TEAL, PINK)
REST = 0.2                      # a path lets about one slot in six go by, never two running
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


def candy(buf, j, w, colour):
    """Mix light j toward `colour` by hue straight along the fade (teal, cyan, royal, violet,
    pink), keeping the saturation: a pink drop on a teal rim is pink at its middle and violet
    then blue at its edge, never lavender, never round the wheel through orange."""
    if w >= 0.001:
        mix(buf, j, w, _hsv(*colour))


def mix(buf, j, w, to):
    """candy(), the colour's hue, saturation and value (`to`, from _hsv) worked out once."""
    x = w if w < 1.0 else 1.0
    r, g, b = buf[j]
    hi = r if r > g else g
    if b > hi:
        hi = b
    if hi <= 0.0:
        h1, s1 = 0.75, 0.0
    else:
        lo = r if r < g else g
        if b < lo:
            lo = b
        d = hi - lo
        if d <= 0.0:
            h1 = 0.75
        elif hi == r:
            h1 = ((g - b) / d) % 6.0 / 6.0
        elif hi == g:
            h1 = ((b - r) / d + 2.0) / 6.0
        else:
            h1 = ((r - g) / d + 4.0) / 6.0
        if h1 < 0.25:
            h1 += 1.0
        s1 = d / hi
    h2, s2, v2 = to
    buf[j] = _rgb(h1 + (h2 - h1) * x, s1 + (s2 - s1) * x, hi + (v2 - hi) * x)


def _hsv(r, g, b):
    hi = r if r > g else g
    if b > hi:
        hi = b
    lo = r if r < g else g
    if b < lo:
        lo = b
    if hi <= 0.0:
        return 0.75, 0.0, 0.0
    d = hi - lo
    if d <= 0.0:
        h = 0.75
    elif hi == r:
        h = ((g - b) / d) % 6.0 / 6.0
    elif hi == g:
        h = ((b - r) / d + 2.0) / 6.0
    else:
        h = ((r - g) / d + 4.0) / 6.0
    if h < 0.25:                    # reds past the pink end stay past it
        h += 1.0
    return h, d / hi, hi


def _rgb(h, s, v):
    h = (h % 1.0) * 6.0
    i = int(h)
    f = h - i
    p, q, u = v * (1.0 - s), v * (1.0 - s * f), v * (1.0 - s * (1.0 - f))
    return ((v, u, p), (q, v, p), (p, v, u), (p, q, v), (u, p, v), (v, p, q))[i % 6]


# -- the standing fade, poured -------------------------------------------------------------------
# Teal at the top of a case to pink at the bottom, never still: a slow swell runs down through
# it and drags the colour above a little way down with it, fast at its front and slow behind,
# like syrup, with a smaller ripple of another length and pace so it never repeats
# (kept.Pour's, laid on any machine's heights in mm).
POUR = ((0.075, 7.3, 640.0), (0.022, 11.9, 410.0))     # (palette positions, s, mm a wave)
POUR_SKEW = 0.5                 # the swell's front this much steeper than its back
POUR_DEEP = 0.07                # turns a fan's inner lights run behind its rim: they sit deeper
TOP, FOOT = 0.08, 0.97          # the fade at the top and at the bottom of a case
CROWN, KNEE = 0.05, 0.02        # the pour never takes it further up than the beads' own teal; it eases onto it


def stand(pos0, y, deep):
    """What a light needs for the pour, worked out once: (its place in the fade, the phase
    of the swell where it is, and the sine and cosine of the ripple's)."""
    (_, _, l1), (_, _, l2) = POUR
    c2 = TAU * (y / l2 - 1.7 * deep)
    return round(pos0, 9), round(TAU * (y / l1 - deep), 9), round(math.sin(c2), 9), round(math.cos(c2), 9)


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
    """Each stood light's colour under the pour at show time s, k its brightness."""
    (a1, p1, _), (a2, p2, _) = POUR
    w1, w2 = TAU * s / p1, TAU * s / p2
    s2, c2 = a2 * math.sin(w2), a2 * math.cos(w2)
    sin, log1p, exp, skew, table = math.sin, math.log1p, math.exp, POUR_SKEW, FADE
    out = []
    for pos, ph, sr, cr in stood:
        th = w1 + ph
        pos -= a1 * sin(th + skew * sin(th)) + s2 * cr + c2 * sr
        x = (pos - CROWN) / KNEE
        if x < 8.0:
            pos = CROWN + KNEE * log1p(exp(x))
        i = int(pos * FADE_N)
        r, g, b = table[0 if i < 0 else FADE_N if i > FADE_N else i]
        out.append((r * k, g * k, b * k))
    return out


# -- a drop's journey -------------------------------------------------------------------------------
# The stops a drop makes, each a timetable of phases: it forms (swells, quivers and lets go),
# falls, splashes, runs down both sides, forms again at the bottom ... and lands in a pool or
# soaks into its last stop. Every moment hands the next exactly what it leaves (place, size,
# strength and gloss), so nothing steps between them.

FORM_T, FALL_T, SPLASH_T, RUN_T = 1.1, 0.28, 0.18, 0.75
GLOSS, GLINT = 0.14, 0.28       # toward white: once a bead has swollen; at its snap (never over 0.3)
QUIVER, QUIVER_HZ = 0.13, 8.0    # rad at its widest along the rim, and how fast (hue-mixed, it shows more than added light did)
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
        hz, wide = (5.0, 1.4) if heavy else (QUIVER_HZ, 1.0)
        quiver = QUIVER * wide * 4.0 * (p - 0.75) * math.sin(TAU * hz * (age - length))
    gloss = GLOSS * grown
    if p > 0.86:
        gloss += (GLINT - gloss) * smoothstep((p - 0.86) / 0.14)
    there = min(1.0, age / 0.35) if born else 1.0
    sigma = 0.30 + 0.48 * grown if heavy else 0.34 - 0.10 * grown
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
    """A bead on a rim at `theta` (rad from its top), `sigma` rad wide, mixed in by hue."""
    k = strength * wmul
    if k < 0.001:
        return
    s2 = 2.0 * sigma * sigma
    far = 3.4 * sigma
    exp, pi = math.exp, math.pi
    to = _hsv(*colour)
    for j, a in rim:
        d = (a - theta + pi) % TAU - pi
        if -far < d < far:
            w = exp(-d * d / s2) * k
            if w >= 0.004:
                mix(buf, j, w, to)


def _glow(buf, lights, places, point, colour, strength, sigma, wmul):
    """A drop in the air at `point`: the lights near it catch it."""
    k = strength * wmul
    if k < 0.001:
        return
    s2 = 2.0 * sigma * sigma
    px, py, pz = point
    to = None
    for j in lights:
        x, y, z = places[j]
        d2 = (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2
        if d2 < 9.0 * s2:
            w = math.exp(-d2 / s2) * k
            if w >= 0.004:
                if to is None:
                    to = _hsv(*colour)
                mix(buf, j, w, to)


def _glows(buf, lights, places, point, first, second, sigma):
    """Two drops' worth of light in the air at one `point`, as _glow twice would mix them
    (`first` then `second`, each (colour, strength)), the distances worked out once."""
    (c1, k1), (c2, k2) = first, second
    if k1 < 0.001 and k2 < 0.001:
        return
    s2 = 2.0 * sigma * sigma
    px, py, pz = point
    to1 = to2 = None
    exp = math.exp
    for j in lights:
        x, y, z = places[j]
        d2 = (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2
        if d2 < 9.0 * s2:
            g = exp(-d2 / s2)
            w = g * k1
            if w >= 0.004:
                if to1 is None:
                    to1 = _hsv(*c1)
                mix(buf, j, w, to1)
            w = g * k2
            if w >= 0.004:
                if to2 is None:
                    to2 = _hsv(*c2)
                mix(buf, j, w, to2)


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
                    _bead(buf, body.rim, math.pi + q, bead, strength, sigma, there)
                else:                           # a flat one: the bead gathers under its middle
                    w = (0.25 + 0.75 * smoothstep(p)) * there
                    if p > 0.75:
                        w *= 1.0 + 0.10 * math.sin(TAU * 9.0 * (a - length))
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
                    _bead(buf, src.rim, math.pi, toward(colour, WHITE, GLINT * (1.0 - cf)), 1.0, 0.78 if heavy else 0.24, 1.0 - cf)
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
        to = _hsv(*colour)
        gloss = _hsv(*toward(colour, WHITE, GLOSS))
        for j in body.disc:
            if w >= 0.001:
                mix(buf, j, w, to)
            if pulse >= 0.02:
                mix(buf, j, pulse, gloss)
        start, reach = journey.runs[i]
        ran = age - start
        if 0.0 < ran < RUN_T + 5.0 * WAKE_T:
            passes = body.passes[reach]
            for j, at in passes:
                passed = ran - at
                if passed > 0.0:
                    w = WAKE_LEVEL * smoothstep(passed / 0.08) * math.exp(-passed / WAKE_T)
                    if w >= 0.001:
                        mix(buf, j, w, to)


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


# -- the whirl ---------------------------------------------------------------------------------------
# The whole fade wound round a fan that stands alone, teal and pink opposite each other with a
# bright crest at the teal end, turning; its back ring a little behind its front one and the
# blade disc further behind, calmer, so it winds inward like a whirlpool (anims.cyclone and
# kept's vortex). Now and then a pink bead whips once round ahead of
# the crest and melts back in. On every machine at the same moment.
WHIRL_RPS = 0.55                # turns a second
WHIRL_BACK, WHIRL_EYE = 0.45, 1.35      # rad the back ring and the disc run behind
WHIRL_DISC = (0.22, 0.80)       # the disc's stretch of the fade: under the crest, opposite it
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
    """A whirl's lights, worked out once: (slot, angle with its lag) for its rim and its
    disc; `back`, the slots on its back face, run WHIRL_BACK behind."""
    return (tuple((j, a + (WHIRL_BACK if j in back else 0.0)) for j, a in rim),
            tuple((j, a + WHIRL_EYE + (WHIRL_BACK if j in back else 0.0)) for j, a in disc))


def whirl(buf, rim, disc, s):
    """The whirl on a fan, its lights as wound() gives them."""
    head = (s * WHIRL_RPS * TAU) % TAU
    cos, pi, table = math.cos, math.pi, FADE
    for j, a in rim:                            # paint(colour, gain, occlude 0.85), written out
        rel = (a - head) % TAU
        i = int((1.0 - abs(rel / pi - 1.0)) * FADE_N)
        r, g, b = table[0 if i < 0 else FADE_N if i > FADE_N else i]
        gain = 0.95 + 0.45 * cos(rel)
        r, g, b = r * gain, g * gain, b * gain
        m = r if r > g else g
        if b > m:
            m = b
        if m > 255.0:
            m = 255.0 / m
            r, g, b = r * m, g * m, b * m
        u, v, w = buf[j]
        buf[j] = (u * 0.15 + r, v * 0.15 + g, w * 0.15 + b)
    lo, hi = WHIRL_DISC
    for j, a in disc:
        rel = (a - head) % TAU
        i = int((lo + (hi - lo) * (1.0 - abs(rel / pi - 1.0))) * FADE_N)
        r, g, b = table[0 if i < 0 else FADE_N if i > FADE_N else i]
        k = 0.98 + 0.14 * cos(rel)
        buf[j] = (r * k, g * k, b * k)
    q = gust_at(s)
    if q is not None:
        ahead = 6.0 * q * (1.0 - q)
        tip = head + TAU * smoothstep(q)
        tail = 0.15 + 0.3 * ahead
        there = 0.85 * smoothstep(q / 0.3) * smoothstep((1.0 - q) / 0.3)
        for j, a in rim:
            d = (a - tip + pi) % TAU - pi
            w = math.exp(-d * d / 0.2592)
            if d < 0.0:                         # its tail, behind it
                w = max(w, 0.6 * math.exp(d / tail))
            if w * there > 0.001:
                candy(buf, j, w * there, GUST_BEAD)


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
CARD_POOL = (0.70, 0.78, 0.86)  # where on the fade its three fans rest: the pool, violet to pink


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
            self.main = Path(([self.eave] if self.eave else []) + [self.cooler], True, LAND_MAIN, 0xC001, main=True)
            b = self.cooler.bottom
            self.impact = (b[0], b[1] - 120.0, b[2])
        elif columns:
            tallest = max(columns, key=len)
            columns.remove(tallest)
            self.main = Path(tallest, True, LAND_MAIN, 0xC001, main=True)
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
                stood.append(stand(TOP + (FOOT - TOP) * (hi - light.at[1]) / span, light.at[1], 0.0 if on_rim.get(j, True) else POUR_DEEP))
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
        """The pool: the card's three fans rest violet to pink with a slow shimmer through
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
                a = age - (0.0 if m == 1 or big else 0.12)
                if a <= 0.0:
                    continue
                flash = smoothstep(a / 0.12) * math.exp(-a / (0.6 if big else 0.28))
                stain = min(1.0, a / 0.2) * max(0.0, 1.0 - a / (4.0 if big else 2.2)) ** 1.6
                candy(buf, j, (0.85 if big else 0.48 if m == 1 else 0.32) * stain, colour)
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


# The pool at the bottom of the case: the cold row is its side, seen through the glass, violet
# at the front to pink at the rear (anims.Theme's stretches), its surface the cold ribbon
# (kept's silk); the floor pair is its face, seen from above. Each drop
# from the side column lands under the side column; the surface lifts, swells and catches the
# light there and the swell runs along it both ways in the drop's colour, and rings spread out
# across the floor fans.
RIBBON_Y, RIBBON_SIG = 0.96, 0.030          # the surface's rest height on the sketch, its thickness
RIBBON = 0.16                   # its place in the fade: an azure, shimmering up to the electric cyan
RIBBON_CYAN = 0.06
RIBBON_FOLD = (0.55, 0.6)       # the violet under-fold: its place in the fade, its pull
RIBBON_SPINE = (0.10, 0.12)     # toward white along its middle: always, and more where it is cyan
WAVE_MPS = 0.55                 # m/s a landing runs along the surface, each way
WAVE_T = 1.1                    # s it lasts
WAVE_MM = 65.0                  # its width
WAVE_LIFT = 0.04                # how far it lifts the surface where it passes, on the sketch
POOL_RANGE = {2: (0.60, 0.80), 4: (0.72, 0.92), 6: (0.84, 1.0)}


# -- the desk --------------------------------------------------------------------------------------------
# One drop a slot falls on the desk, on the off-beat (the towers' pools take theirs on the
# beat): it gathers on the keyboard's top bar, runs down the keys, splashes on the front row and
# runs off along it, and a bead of the same colour drips down a column of the deck's keys beside
# it. The pad is the desk's pool: its rim answers each landing, and the mouse lying on it catches
# the wave as it passes. The headset stand is a small fountain in step with the side column:
# its drop lands on its band as the case's lands in its pool. The knobs'
# rings are two little pools of the beads' two colours: a turn rolls a glossy bead round under
# the finger, a press splashes one, and drops a bead into the pad.
LAND_DESK = LAND_COLUMN         # s into its slot the desk's drop lands on the front row
KB_LEVEL, KB_BREATH = 0.60, 0.07    # the keys' fade under the beads, kept down so a bead is the brightest thing
KB_POUR = ((0.085, 7.3, 9.0), (0.045, 11.9, 6.0))      # the swells down the rows: of the fade, s, keys per wave
KB_TOP = 0.06                   # the keys' fade starts at the beads' teal (kb_looks: never the green end)
KB_FALL, KB_GRAVITY = 0.52, 1.7     # s from the bar to the front row, and how it gathers speed
KB_RUN = 4.4                    # keys a rivulet runs along the front row
KB_STREAK = (0.42, 0.22)        # the wet it leaves down the keys: how much, s it lasts
KB_GLOSS, KB_GLINT = 0.18, 0.35
GOLDEN = 0.6180339887           # each drop lands well away from the last
PAD_POOL = ((0, 0.44, 0.08, 0.0, 1.0), (1, 0.64, 0.08, 1.9, 1.0), (2, 0.80, 0.07, 3.6, 0.62))   # (light, place, swing, phase, level)
PAD_WAVES = ((0.10, 0, 0.25, 1.60, 0.75, False), (0.22, 1, 0.22, 1.30, 0.80, False), (0.34, 2, 0.18, 0.95, 0.85, True))
MOUSE_T = (0.10, 0.30, 0.62, 0.93)      # the mouse's fade, front to back
MOUSE_WAVE = 0.30               # s after the desk's landing the pad's wave reaches the mouse
STAND_POOL = (0.40, 0.62)       # the band at rest: royal to violet, a glossy light drifting round
STAND_SIGMA = 0.055             # a rivulet's width round the band, turns
DECK_POS = {0: 0.30, 1: 0.34, 2: 0.38, 6: 0.62, 7: 0.66, 8: 0.70}
RING_POOL = ((0.06, 0.40), (1.0, 0.55))     # each knob: the fade at its crest, at its far side
RING_FLOW = 0.3                 # turns of the right ring per turn of the fans' whirl
DESK_SPAN = FORM_T + KB_FALL + SPLASH_T + RUN_T + 0.6


def desk_drop(s):
    """(slot, s since its birth, heavy) of the desk's drop to draw at show time s, or None.
    A heavy one lands at the towers' moment, LAND_MAIN, after hanging HEAVY_FORM s; the
    drops around it make way."""
    n, at = heavy_near(s)
    born = at - HEAVY_FORM - KB_FALL
    if born <= s < at + 2.6:
        return n, s - born, True
    k = math.floor((s - LAND_DESK + FORM_T + KB_FALL) / SLOT)
    for m in (k, k - 1):
        landing = m * SLOT + LAND_DESK
        if at - HEAVY_FORM - 2.5 < landing < at + 2.6:
            continue
        age = s - (landing - FORM_T - KB_FALL)
        if 0.0 <= age < DESK_SPAN:
            return m, age, False
    return None


def desk_landings(s, within):
    """(slot, s since it landed, heavy) of the desk's drops that landed in the last `within` s."""
    out = []
    n, at = heavy_near(s)
    if 0.0 <= s - at < within:
        out.append((n, s - at, True))
    last = math.floor((s - LAND_DESK) / SLOT)
    for m in range(last - int(within // SLOT) - 1, last + 1):
        landing = m * SLOT + LAND_DESK
        if 0.0 <= s - landing < within and not at - HEAVY_FORM - 2.5 < landing < at + 2.6:
            out.append((m, s - landing, False))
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
LOGO_HELD = 0.62                # how bright the four stand between two drops (the bead that landed, settled)
LOGO_SETTLE = (STAIN_T, 3.4)    # s they take to settle to it after a drop; after the heavy one
LOGO_GLINT = (0.30, 0.42)       # toward white as the drop lands; the heavy one
LOGO_RING = (0.30, 0.60)        # s that gloss rings away in (the pool's pulse; the shock's)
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


class Scene:
    """Beads on this PC: its fans (render), the desk lights' hooks and the knobs' rings, the
    interface engine.run calls. Everything that falls with the other machines is worked out
    from frame.show, the show time."""

    def __init__(self):
        from .. import kb_looks
        from ...devices import mm700, nightsword, st100
        from ...map import linkmap as _lm
        from ..anims import KeyPainter, deck_neighbours
        self.kb_looks, self.mm700, self.nightsword, self.st100 = kb_looks, mm700, nightsword, st100
        self.deck_neighbours = deck_neighbours
        self.sketch = sketch()                      # the canvas the drops are drawn on
        fans = {ch: _Fan(ch) for ch in _lm.FANS}
        self.asked = frozenset(fans)
        self.main = Path([fans[ch] for ch in SIDE], True, LAND_MAIN, 0xC001, main=True, hang=1)
        self.twins = tuple(pair for ch in SIDE + FRONT for pair in fans[ch].twins)
        self.front = Path([fans[ch] for ch in FRONT], False, LAND_COLUMN, 0xF207)
        self.sink = (_lm.FANS[SIDE[-1]][2], _lm.FANS[SIDE[-1]][3] + _lm.R_OUTER + 0.16, 0.0)
        at = stood_fans()                           # this PC's fans as the 3D page stands them
        self.mm = mm = fan_places(at)
        top_y, low_y = max(p[1] for p in mm), min(p[1] for p in mm)
        lands = at[SIDE[-1]][0]                     # the side column's drops reach the pool under it, in mm
        self.impact = (lands[0], 60.0, lands[2] + 30.0)
        poured_leds = [led for led in _lm.LEDS if led.ch not in COLD]
        self.poured = tuple(led.i for led in poured_leds)
        self.stood, self.stood_index = shared([stand(TOP + (FOOT - TOP) * (top_y - mm[led.i][1]) / (top_y - low_y), mm[led.i][1],
                                                     0.0 if led.outer else POUR_DEEP) for led in poured_leds])
        cold = {}                                   # the pool's side: lights that stand alike worked out once
        for ch in COLD:
            lo, hi = POOL_RANGE[ch]
            _, _, cx, _ = _lm.FANS[ch]
            for led in _lm.FAN_LEDS[ch]:
                f = (led.x - cx + _lm.R_OUTER) / (2 * _lm.R_OUTER)
                x9, x15, x11, xt = 9.0 * led.x, 15.0 * led.x, 11.0 * led.x, TAU * led.x / 1.33
                key = (lo + (hi - lo) * f, led.y, 1.0 if led.outer else 1.35, abs(mm[led.i][0] - lands[0]),
                       math.sin(x9), math.cos(x9), math.sin(x15), math.cos(x15), math.sin(x11), math.cos(x11),
                       xt, math.sin(xt), math.cos(xt))
                cold.setdefault(tuple(round(v, 9) for v in key), []).append(led.i)
        self.cold = tuple((tuple(alike),) + key for key, alike in cold.items())
        back = frozenset(led.i for led in _lm.FAN_LEDS[REAR] if 12 <= led.idx < 24 or led.idx >= 30)
        self.whirl = wound(tuple((led.i, led.angle) for led in _lm.FAN_OUTER[REAR]),
                           tuple((led.i, led.angle) for led in _lm.FAN_INNER[REAR]), back)
        self.floor = tuple((tuple(led.i for led in _lm.FAN_INNER[ch]), tuple(led.i for led in _lm.FAN_OUTER[ch])) for ch in FLOOR)
        # the desk
        self.keys = KeyPainter()
        self.kb_fade = tuple(palette(i / 255.0) for i in range(256))
        self.kb_top = int(255.0 * KB_TOP)
        self.kb_rows = tuple((y, tuple((slot, math.sin(0.45 * x), math.cos(0.45 * x)) for x, slot in zip(xs, slots)))
                             for y, xs, slots in kb_looks.ROWS)
        self.ring_press = [None, None]      # each knob: s since its press, as last seen
        self.ring_bead = [None, None]       # and the bead colour it pressed into
        self.stand_band = tuple((led, st100.ANGLE[led]) for led in st100.BAND)
        self.stand_reach = {led: RUN_T * math.acos(1.0 - 4.0 * min(a, 1.0 - a)) / math.pi for led, a in self.stand_band}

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
        self._pool(buf, s, k)
        whirl(buf, *self.whirl, s)
        for path in (self.main, self.front):
            for n, journey, age in path.drops(s):
                ride(buf, journey, age, bead_colour(n), self.sketch, path.stops, self.asked, 0.043, self.sink)
        for a, b in self.twins:
            buf[b] = buf[a]
        self._shock(buf, s)

    def _pool(self, buf, s, k):
        """The cold row and the floor: the pool the side column drips into."""
        sin, cos, exp = math.sin, math.cos, math.exp
        waves = self.main.landings(s, 2.6)
        moving = []                             # each wave on the surface now: (where its swell is, its width, its height, colour)
        for n, age, big in waves:
            last = WAVE_T * (1.5 if big else 1.0)
            if age < last:
                moving.append((WAVE_MPS * 1000.0 * age, WAVE_MM * (1.6 if big else 1.0),
                               (1.0 - age / last) ** 1.3 * smoothstep(age / 0.15), 1.6 if big else 1.0, bead_colour(n)))
        wx, wy, ws, tide = 0.9 * s, 0.6 * s, 1.7 * s, TAU * s / 8.9
        swx, cwx, swy, cwy, sws, cws, stide, ctide = sin(wx), cos(wx), sin(wy), cos(wy), sin(ws), cos(ws), sin(tide), cos(tide)
        d_main, d_fold = 2.0 * RIBBON_SIG ** 2, 2.0 * 0.02 ** 2
        fold, pull = RIBBON_FOLD
        spine, spine_cyan = RIBBON_SPINE
        table, top, skew = FADE, FADE_N, POUR_SKEW
        tints = {}
        for alike, pos, y, body, away, sx9, cx9, sx15, cx15, sx11, cx11, xt, sxt, cxt in self.cold:
            i = alike[0]
            pos -= 0.05 * sin(tide - xt + skew * (stide * cxt - ctide * sxt))
            lift, tint, tint_w = 0.0, None, 0.0
            for front, width, height, big, colour in moving:
                u = (away - front) / width
                if -3.0 < u < 3.0:
                    along = exp(-u * u) * height
                    lift += WAVE_LIFT * along * big
                    if along > tint_w:
                        tint, tint_w = colour, along
            d = y - (RIBBON_Y - lift + 0.045 * (sx9 * cwx - cx9 * swx) + 0.025 * (sx15 * cwy + cx15 * swy))
            e = d + 0.035
            if -0.085 < e < 0.085:
                pos += (fold - pos) * pull * exp(-e * e / d_fold)
            swelled = lift / WAVE_LIFT
            reach = d_main * (1.0 + 1.8 * swelled)
            w = exp(-d * d / reach) * body if d * d < 8.0 * reach else 0.0
            glossy = 0.0
            if w > 0.004:
                m = 0.5 + 0.5 * (sx11 * cws + cx11 * sws)
                m *= m
                pos += (RIBBON - RIBBON_CYAN * m - pos) * (1.6 * w if w < 0.625 else 1.0)
                if w > 0.7:
                    glossy = ((w - 0.7) / 0.3 if w < 1.0 else 1.0) ** 2 * (spine + spine_cyan * m)
                if swelled > 0.0:
                    glossy += 0.30 * (swelled if swelled < 1.0 else 1.0) * (w * 1.4 if w < 0.714 else 1.0)
            n = int(pos * top)
            r, g, b = table[0 if n < 0 else top if n > top else n]
            if glossy:
                r, g, b = r + (255.0 - r) * glossy, g + (255.0 - g) * glossy, b + (255.0 - b) * glossy
            buf[i] = (r * k, g * k, b * k)
            if tint is not None:
                on = tint_w * min(1.0, w * 1.6 + 0.3)
                if on > 0.004:
                    to = tints.get(tint)
                    if to is None:
                        to = tints[tint] = _hsv(*toward(tint, WHITE, 0.22))
                    mix(buf, i, 0.9 * on, to)
            for j in alike[1:]:
                buf[j] = buf[i]
        for n, age, big in waves:               # rings out across the floor, front fan first
            colour = bead_colour(n)
            to, gloss = _hsv(*colour), _hsv(*toward(colour, WHITE, GLINT))
            for m, (inner, outer) in enumerate(self.floor):
                a = age - 0.32 * m
                if a <= 0.0:
                    continue
                level = (1.5 if big else 1.0) * (1.0 if m == 0 else 0.55)
                stain = min(1.0, a / 0.2) * max(0.0, 1.0 - a / 2.2) ** 1.6 * 0.6 * min(1.0, level)
                ring_in = min(1.0, level * smoothstep(a / 0.15) * exp(-a / 0.35))
                ring_out = min(1.0, level * math.sin(math.pi * min(1.0, a / 0.6)) ** 2 * (1.0 if a > 0.15 else smoothstep(a / 0.15)))
                for ring, light, wet in ((inner, ring_in, stain), (outer, ring_out, 0.6 * stain)):
                    for i in ring:
                        if wet >= 0.001:
                            mix(buf, i, wet, to)
                        if light >= 0.001:
                            mix(buf, i, light, gloss)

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

    # -- the keyboard: the bar is the eave, the front row where it lands ----------------------------------
    def render_kb(self, frame, t, dt):
        self._keys(frame)
        frame.kb[self.kb_looks.LOGO] = self.logo(frame.show, 'kb')     # the bar's middle block: the logo, the four's

    def _keys(self, frame):
        kl = self.kb_looks
        s = frame.show
        kb, sin = frame.kb, math.sin
        level = KB_LEVEL * (1.0 - KB_BREATH + KB_BREATH * sin(TAU * s / 6.5)) * hush(s)
        (a1, s1, k1), (a2, s2, k2) = KB_POUR
        sway = 0.6 * s
        rows, top, table = kl.ROWS, self.kb_top, self.kb_fade
        ss, cs = 0.03 * math.sin(sway), 0.03 * math.cos(sway)
        for y, keys in self.kb_rows:
            pos = y / kl.H - a1 * sin(TAU * (s / s1 - y / k1)) - a2 * sin(TAU * (s / s2 - y / k2) + 1.3)
            for slot, sx, cx in keys:
                i = int(255.0 * (pos + ss * cx + cs * sx))
                r, g, b = table[top if i < top else 255 if i > 255 else i]
                kb[slot] = (r * level, g * level, b * level)
        crest = 0.5 + 0.5 * sin(TAU * (s / s1 - kl.BAR_Y / k1))
        eave = level * (0.92 + 0.22 * crest * crest)
        for slot, x in kl.BAR:
            r, g, b = table[int(255.0 * (0.085 + 0.025 * sin(sway + 0.45 * x)))]
            kb[slot] = (r * eave, g * eave, b * eave)
        drop = desk_drop(s)
        if drop is None:
            return
        n, age, heavy = drop
        bead = bead_colour(n)
        form = HEAVY_FORM if heavy else FORM_T
        fell = form + KB_FALL
        front = rows[-1][0]
        x0 = 1.1 + ((n * GOLDEN) % 1.0) * (kl.W - 2.2)
        wide = 1.6 if heavy else 1.0
        tint, spot, bar_spot = kl.tint, kl.spot, kl.bar_spot
        if age < form:                          # swells on the bar, quivers, lets go
            p = age / form
            w = smoothstep(p)
            if p > 0.75:
                w *= 1.0 + 0.5 * (p - 0.75) * sin(TAU * 9.0 * (age - form))
            glint = toward(bead, WHITE, KB_GLOSS + (KB_GLINT - KB_GLOSS) * smoothstep((p - 0.86) / 0.14))
            bar_spot(kb, x0, glint, 0.95 * w, (0.36 + 0.16 * p) * wide, tint)
        elif age < fell:                        # runs down the keys, gathering speed
            p = (age - form) / KB_FALL
            left = 1.0 - smoothstep(p / 0.45)
            bar_spot(kb, x0, toward(bead, WHITE, KB_GLINT * left), 0.95 * left, 0.52 * wide, tint)
            y = kl.BAR_Y + (front - kl.BAR_Y) * p ** KB_GRAVITY
            spot(kb, x0, y, toward(bead, WHITE, KB_GLOSS), smoothstep(p / 0.18), 0.55 * wide, 1.0, tint, True)
        else:
            tau = age - fell
            if tau < SPLASH_T * wide:           # splashes on the front row
                p = tau / (SPLASH_T * wide)
                glint = toward(bead, WHITE, KB_GLOSS + (KB_GLINT - KB_GLOSS) * sin(math.pi * p))
                spot(kb, x0, front, glint, 1.0, (0.55 + 0.9 * p) * wide, 1.0 - 0.45 * p, tint, True)
            else:                               # soaks in; twin rivulets run off along the row
                tau -= SPLASH_T * wide
                run = RUN_T * wide
                if tau < run:
                    p = tau / run
                    w = (1.0 - p) ** 1.2
                    spot(kb, x0, front, toward(bead, WHITE, KB_GLOSS * (1.0 - smoothstep(p / 0.25))), w, 1.45 * wide, 0.55, tint, True)
                    d = KB_RUN * wide * (1.0 - (1.0 - p) ** 2)
                    out = 0.85 * w * smoothstep(p / 0.15)
                    spot(kb, x0 - d, front, bead, out, 0.7, 0.42, tint, True)
                    spot(kb, x0 + d, front, bead, out, 0.7, 0.42, tint, True)
        most, lasts = KB_STREAK                 # the wet it leaves down the keys behind it
        since = age - form
        if 0.0 < since < KB_FALL + 4.0 * lasts:
            reach = 0.8 * wide
            for y, xs, slots in rows:
                passed = since - KB_FALL * ((y - kl.BAR_Y) / (front - kl.BAR_Y)) ** (1.0 / KB_GRAVITY)
                if passed > 0.0:
                    w = most * math.exp(-passed / lasts) * smoothstep(passed / 0.05)
                    if w > 0.012:
                        for i in range(bisect_left(xs, x0 - reach), bisect_right(xs, x0 + reach)):
                            tint(kb, slots[i], bead, w * (1.0 - abs(xs[i] - x0) / reach))

    # -- the pad: the desk's pool ---------------------------------------------------------------------
    def render_pad(self, frame, t, dt):
        s = frame.show
        pad, sin = frame.pad, math.sin
        breath = (0.80 + 0.20 * sin(TAU * s / 6.5)) * hush(s)
        turn, lap = TAU / 23.0 * s, 1.7 * s
        for led, pos, sway, phase, level in PAD_POOL:
            r, g, b = palette(pos + sway * sin(turn + phase))
            q = breath * level * (0.94 + 0.06 * sin(lap + 2.0 * phase))
            pad[led] = (r * q, g * q, b * q)
        waves = desk_landings(s, 2.6)
        for dial in frame.dials or ():          # a knob pressed drops a bead into it too
            if dial.pressed is not None and dial.pressed < 2.6:
                waves.append((None, dial.pressed, False))
        for n, age, heavy in waves:
            bead = self.ring_colour(s) if n is None else bead_colour(n)
            gloss = toward(bead, WHITE, 0.18)
            big = 1.25 if heavy else 1.0
            for start, led, rise, length, weight, glossy in PAD_WAVES:
                tau = age - start
                if 0.0 < tau < length * big:
                    pad[led] = toward(pad[led], gloss if glossy else bead, min(1.0, weight * big) * swell(tau, rise, length * big))
        pad[self.mm700.LOGO] = self.logo(s, 'pad')          # the hub's logo is the four's

    # -- the mouse: lying in the pool, it catches the wave ----------------------------------------------
    def render_mouse(self, frame, t, dt):
        ns = self.nightsword
        s = frame.show
        m, sin = frame.mouse, math.sin
        breath = (0.80 + 0.20 * sin(TAU * s / 6.5)) * hush(s)
        for i, pos in enumerate(MOUSE_T):
            r, g, b = palette(pos + 0.04 * sin(0.6 * s + 1.3 * i))
            m[i] = (r * breath, g * breath, b * breath)
        for n, age, heavy in desk_landings(s, 2.0):
            bead = bead_colour(n)
            gloss = toward(bead, WHITE, 0.22)
            for i, led in enumerate((ns.FRONT, ns.SCROLL, ns.LOGO, ns.REAR)):
                tau = age - MOUSE_WAVE - 0.07 * i      # the wave crosses it front to back
                if tau > 0.0:
                    w = smoothstep(tau / 0.12) * math.exp(-tau / (0.6 if heavy else 0.38))
                    stain = min(1.0, tau / 0.15) * max(0.0, 1.0 - tau / 1.6) ** 1.5 * 0.45
                    m[led] = toward(hue_lerp(m[led], bead, stain), gloss, 0.85 * w)
        m[ns.LOGO] = self.logo(s, 'mouse')                  # the palm's logo is the four's

    # -- the headset stand: a small fountain in step with the side column ----------------------------------
    def render_stand(self, frame, t, dt):
        st100 = self.st100
        s = frame.show
        st, cos = frame.stand, math.cos
        k = hush(s)
        drift = 0.05 * s
        lo, hi = STAND_POOL
        for led, a in self.stand_band:
            q = 0.5 + 0.5 * cos(TAU * ((a - drift) % 1.0))
            r, g, b = palette(lo + (hi - lo) * (1.0 - q))
            v = (0.78 + 0.22 * q) * k
            st[led] = (r * v, g * v, b * v)
        # its drops land on the band as the side column's land in the case's pool; each gathers on
        # the post's logo, which is the four logos' (logo_bead: the same bead, the same moments)
        n, at = heavy_near(s)
        drops = []
        if at - HEAVY_FORM - FALL_T <= s < at + 2.0 * (SPLASH_T + RUN_T) + 0.5:
            drops.append((n, s - (at - HEAVY_FORM - FALL_T), HEAVY_FORM))
        else:
            last = math.floor((s - LAND_MAIN + FORM_T + FALL_T) / SLOT)
            for m in (last, last - 1):
                landing = m * SLOT + LAND_MAIN
                if not rests(m, self.main.salt) and not makes_way(landing, True):
                    drops.append((m, s - (landing - FORM_T - FALL_T), FORM_T))
        for m, age, form in drops:
            if age < 0.0:
                continue
            bead = bead_colour(m)
            if age < form:                      # swells on the logo
                continue
            if age < form + FALL_T:             # its light runs down the post to the back of the band
                x = (age - form) / FALL_T
                x *= x
                st[st100.BACK] = toward(st[st100.BACK], toward(bead, WHITE, 0.264), smoothstep((x - 0.35) / 0.65))
            else:
                self._stand_drip(st, age - form - FALL_T, bead, form > FORM_T)
        st[st100.LOGO] = self.logo(s, 'stand')

    def _stand_drip(self, st, a, bead, heavy):
        """The band, a s after the bead hits its back: the crown, the twin rivulets round both
        sides and their wet trail, the crown where they meet at the front, the soak."""
        exp = math.exp
        tau = a - SPLASH_T
        if a < SPLASH_T:
            p = a / SPLASH_T
            blobs = ((0.0, 0.05 + 0.07 * p, 0.35 - 0.17 * p, 1.0),)
        elif tau < RUN_T:
            cf = smoothstep(tau / 0.12)
            blobs = ((0.0, 0.12, 0.18, 1.0 - cf), (0.25 - 0.25 * math.cos(math.pi * tau / RUN_T), STAND_SIGMA, 0.18, 1.0))
        elif tau < RUN_T + SPLASH_T:
            p = (tau - RUN_T) / SPLASH_T
            blobs = ((0.5, 0.055 + 0.065 * p, 0.18 + (0.22 - 0.30 * p) * smoothstep(6.0 * p), 1.0),)
        elif tau < 2 * RUN_T + SPLASH_T:
            p = (tau - RUN_T - SPLASH_T) / RUN_T
            blobs = ((0.5, 0.12, 0.10 * (1.0 - p), (1.0 - p) ** 1.2),)
        else:
            blobs = ()
        if heavy and a < 1.2:                  # the heavy one rings the whole band
            ring = toward(bead, WHITE, 0.25)
            w = 0.8 * smoothstep(a / 0.12) * exp(-a / 0.5)
            for led, _ in self.stand_band:
                st[led] = toward(st[led], ring, w)
        blobs = [(mid, 2.0 * sg * sg, toward(bead, WHITE, gl), w) for mid, sg, gl, w in blobs if w > 0.0]
        for led, ang in self.stand_band:
            d = min(ang, 1.0 - ang)
            c = st[led]
            reach = self.stand_reach[led]
            if reach < tau < reach + 1.5:       # the wet trail
                c = toward(c, bead, 0.7 * exp((reach - tau) / 0.28))
            for mid, s2, colour, w in blobs:
                c = toward(c, colour, w * exp(-(d - mid) ** 2 / s2))
            st[led] = c

    # -- the deck's keys: candy tiles a bead runs down -------------------------------------------------
    def render_deck(self, frame, t, dt):
        s = frame.show
        sin = math.sin
        breath = (0.94 + 0.06 * sin(TAU * s / 6.5)) * hush(s)
        want = {}
        for key, pos in DECK_POS.items():
            r, g, b = palette(pos + 0.04 * sin(0.6 * s + 0.9 * (key % 3)))
            want[key] = (r * breath, g * breath, b * breath)
        drop = desk_drop(s)
        if drop is not None:
            n, age, heavy = drop
            bead = bead_colour(n)
            top = int(hashf(n, 0xDEC) * 3)
            low = top + 6
            form = HEAVY_FORM if heavy else FORM_T
            fell = form + KB_FALL
            if age < form:                      # swells on a key of the top row, quivers, snaps
                p = age / form
                w = smoothstep(p)
                if p > 0.75:
                    w *= 1.0 + 0.5 * (p - 0.75) * sin(TAU * 9.0 * (age - form))
                want[top] = hue_lerp(want[top], toward(bead, WHITE, 0.18 + 0.6 * max(0.0, p - 0.86)), 0.92 * w)
            elif age < fell:                    # drains as it falls behind the shortcuts' row
                x = (age - form) / KB_FALL
                x *= x
                want[top] = hue_lerp(want[top], toward(bead, WHITE, 0.264), 0.92 * (1.0 - x) ** 1.5)
                want[low] = toward(want[low], toward(bead, WHITE, 0.18), smoothstep((x - 0.15) / 0.85))
            elif age < fell + SPLASH_T:         # splashes on the key below
                p = (age - fell) / SPLASH_T
                want[low] = toward(bead, WHITE, 0.18 * (1.0 - p) + 0.17 * sin(math.pi * p))
            else:                               # soaks in; rivulets run to its neighbours
                tau = age - fell - SPLASH_T
                if tau < RUN_T:
                    want[low] = hue_lerp(want[low], bead, (1.0 - tau / RUN_T) ** 1.2)
                if 0.05 < tau < RUN_T + 0.25:
                    w = 0.7 * swell(tau - 0.05, 0.25, RUN_T + 0.2)
                    for key in self.deck_neighbours(low):
                        if key != top:
                            want[key] = hue_lerp(want[key], bead, w)
        self.keys.show(frame, want, dt)

    # -- the knobs' rings: two little pools of the beads' colours ----------------------------------------
    def ring_colour(self, s):
        """The beads' colour of the moment, turning along the fade at each new slot."""
        n, a = divmod(s, SLOT)
        n = int(n)
        if a >= 0.3:
            return bead_colour(n)
        return hue_lerp(bead_colour(n - 1), bead_colour(n), smoothstep(a / 0.3))

    def render_rings(self, frame, t, dt, dials):
        s = frame.show
        rings, cos, exp = frame.rings, math.cos, math.exp
        breath = 0.84 + 0.16 * math.sin(TAU * s / 6.5)
        bead = self.ring_colour(s)
        gloss = toward(bead, WHITE, 0.18)
        for e, dial in enumerate(dials):
            crest = -0.07 * s if e == 0 else RING_FLOW * dial.whirl
            top, far = RING_POOL[e]
            last, self.ring_press[e] = self.ring_press[e], dial.pressed
            if dial.pressed is not None and (last is None or dial.pressed < last):
                self.ring_bead[e] = bead
            splash = self._ring_splash(dial, self.ring_bead[e] or bead)
            for j, a in enumerate(RING_ANGLE):
                q = 0.5 + 0.5 * cos(TAU * (a - crest))
                r, g, b = palette(far + (top - far) * q)
                v = breath * (0.74 + 0.22 * q)
                colour = (r * v, g * v, b * v)
                head, trail = dial.ride(a)
                if trail > 0.0:
                    colour = toward(colour, bead, 0.85 * trail)
                if head > 0.0:
                    colour = toward(colour, gloss, head)
                for mid, s2, tint, w in splash:
                    d = (a - mid + 0.5) % 1.0 - 0.5
                    colour = toward(colour, tint, w * exp(-d * d / s2))
                rings[4 * e + j] = colour

    def _ring_splash(self, dial, bead):
        """A press's splash round a ring: a crown under the finger, twin rivulets round both
        sides, a glint where they meet opposite, the soak: (centre, 2 sigma squared, colour,
        weight) in turns from the top."""
        tau = dial.pressed
        if tau is None:
            return ()
        if tau < SPLASH_T:
            p = tau / SPLASH_T
            blobs = ((0.0, 0.08 + 0.06 * p, 0.4 - 0.2 * p, 1.0),)
        elif tau < SPLASH_T + RUN_T:
            x = 0.25 - 0.25 * math.cos(math.pi * (tau - SPLASH_T) / RUN_T)
            blobs = ((x, 0.07, 0.18, 1.0), (-x, 0.07, 0.18, 1.0))
        elif tau < 2 * SPLASH_T + RUN_T:
            p = (tau - SPLASH_T - RUN_T) / SPLASH_T
            blobs = ((0.5, 0.08 + 0.05 * p, 0.45 * (1.0 - p), 1.0),)
        elif tau < 2 * SPLASH_T + 2 * RUN_T:
            p = (tau - 2 * SPLASH_T - RUN_T) / RUN_T
            blobs = ((0.5, 0.14, 0.1, (1.0 - p) ** 1.2),)
        else:
            return ()
        return [(dial.angle + mid, 2.0 * sg * sg, toward(bead, WHITE, gl), w) for mid, sg, gl, w in blobs]

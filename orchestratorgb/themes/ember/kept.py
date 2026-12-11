"""The ember theme: the scene `ember` is Ember2, anims.Ember
reworked. anims.Ember itself is not changed: this class stands on it.

The rework is on the fans, and on the deck keys that are a window onto them.
The sparks, the roar, crackle, the knobs, escaping embers, the mouse, the
headset stand, the mousepad and the dial rings are Ember's own (a press of a
knob also makes its column leap). Nothing here listens
to anything new."""
import math
import random

from .. import kb_looks
from ..anims import (DECK_GRID, DECK_KEYS, EMBER_AIR, EMBER_PALETTE, EMBER_ROAR_AT, EMBER_ROAR_MPS,
                     SCENES, TWO_PI, WHITE_HOT, Ember, ang_dist, flash, hashf, spark_color, toward)
from ...map.linkmap import COLUMNS, FANS, FAN_LEDS, ROWS, R_OUTER, X_SQUASH


class Ember2(Ember):
    """Ember with a fire that has a shape. Three things change, all on the fans:

    - the flames (_columns, _flames) are a body with an edge. Ember adds its
      three rising waves to a fixed fade, so every fan rolls gently round its
      own colour. Here the same kind of waves push the edge of the fire up and
      down instead: below it the column burns, gold at the foot through orange
      to red-orange at the tip, hottest on the blades; above it the fans are
      banked deep red, as in Ember. The edge stands about half way up, dances,
      leans to one side and the other, and every few seconds a tongue leaps
      into the top fan and falls back. A roar lifts the edge past the top, so
      the whole column burns, the tops red-orange and never gold;
    - the coal bed (_coals) is lumps of coal with a darker crust between them,
      each lump breathing as one on its own slow clock. A glow drifts across
      the bed all the time, and each breath of the bellows crosses it from
      the front intakes to the rear (BED_MPS) instead of swelling every coal at
      once: the coals flare as it reaches them, shimmer while it blows and cool
      slowly behind it. The same breath lifts the front column, then the side
      column, and reaches the flue last;
    - the flue (_flue) is two tongues of flame drawn round into it: each arm
      has a hot head and a tail that cools behind it, the back ring trails the
      front one and the blades glow as the arms go by, so it reads as a whirl
      with depth, still turning with the fans' draft and the right ring.

    The deck's four column keys follow these flames (render_deck)."""

    # -- the flames: a body with an edge ------------------------------------------
    # (cycles per case unit, cycles per second, weight): the finer a lick, the
    # faster it climbs (0.29, 0.35 and 0.43 case units a second), so the fire
    # never moves as one sheet
    LICKS = ((1.9, 0.55, 0.52), (3.4, 1.2, 0.30), (6.1, 2.6, 0.18))
    LICK_REACH = 0.26             # of the column's height: how far a crest lifts the edge
    LICK_GLOW = 0.15              # heat a crest adds wherever it passes, in the body and above it
    TIP = 0.52                    # the edge at rest: 0 the foot of the bottom fan, 1 the top of the top one
    TIP_BREATH = 0.14             # higher at a full breath,
    TIP_STOKE = 0.3               # for a knob turned hard,
    TIP_ROAR = 0.8                # and in a roar: past the top, so the whole column burns
    TIP_DANCE = ((0.31, 0.11), (0.73, 0.08), (1.27, 0.05))      # (per second, height): the edge's own dance
    SWAY = ((0.23, 0.5), (0.57, 0.3))   # (per second, share of a fan's half width): the flame leans
    POINT = 0.22                  # the edge is this much lower at a fan's side than under the tongue,
    HOLLOW = 0.07                 # and the body this much cooler there
    SOFT = 0.12                   # the edge's softness in column heights,
    SOFT_TOP = 0.8                # and how much softer it is at the top (a tip is fainter than a foot)
    CORE = (0.50, 0.30)           # heat in the body: at the top, and how much more at the foot
    CORE_DISC = 0.10              # more on the blades (inner rings): the flame's heart
    CORE_BACK = 0.04              # less on a QX's back ring: the far side of the flame
    BANK = (0.07, 0.36)           # heat above the edge: at the top, and how much more at the foot
    ROAR_HEAT = 0.05              # heat a roar adds to the body (up to ROAR_CAP): its lift is the edge's
    # the front column, the side column and the side column's back rings: (column,
    # phase of its dance); the back rings dance a moment behind the front ones
    LANES = ((0, 0.0), (1, 2.6), (1, 2.2))
    LEAP_TO = (0.88, 1.12)        # now and then a tongue leaps: the edge goes up into the top fan, or past it
    LEAP_SHAPE = (0.22, 1.1, 1.6)   # s up, s in all, how it falls back (flash)
    LEAP_RATE = 0.16              # leaps a second in each column when calm (x (1 + 2 b)),
    LEAP_GAP = 0.5                # never two in a column within this many s
    # the most one spark makes of an LED: its own 255 over the 30 % of the fire it
    # leaves showing (Ember._sparks paints with occlude 0.7). Sparks that cross on
    # one LED are held to it (_sparks)
    SPARK_TOP = 255.0 * 1.3

    # -- the coal bed: lumps of coal under a draft ----------------------------------
    # (heat, what the drifting glow adds, what a breath adds)
    CRUST = (0.30, 0.10, 0.08)    # between two coals
    HEART = (0.53, 0.34, 0.26)    # at a coal's heart
    DISC = (0.52, 0.26, 0.24)     # on the blades (inner rings): the bed's own heart
    DEEP = 0.05                   # a QX's back ring lies deeper in the bed: this much cooler
    OWN = 0.10                    # each coal's own slow breath (Ember's clocks, one to a lump)
    # the glow: two waves across the bed, (cycles per case unit front to rear and
    # top to bottom, cycles per second, weight), so it never crosses a fan square on
    GLOW = ((1.1, 0.5, 1 / 5.2, 0.3), (1.9, -0.9, 1 / 3.3, 0.2))
    GLOW_PACE = (0.8, 1.5)        # it drifts this much faster at a full breath, and in a roar
    BED_MPS = 0.35                # m/s: a breath crossing the bed (the roar blows through at EMBER_ROAR_MPS)
    BED_STEPS = 12                # places along the bed where the breath is worked out
    BED_CATCH = (0.18, 1.2)       # s: a coal flares this fast in a breath and cools this slowly after it
    SHIMMER = 0.05                # heat: a coal's quick shimmer while a breath blows on it,
    SHIMMER_HZ = (5.0, 9.0)       # each LED at its own rate
    SHIMMER_FROM = 0.03           # no shimmer in less breath than this

    # -- the flue: two tongues of flame drawn round into it ---------------------------
    ARM_RISE = 0.8                # rad: an arm comes up over this (1.5 LEDs, so it glides between them)
                                  # and cools away behind over the rest of the half turn
    # (heat between the arms, what an arm adds, rad it trails the front ring's) for
    # the front ring, the back ring, the front blades and the back blades; the blades
    # run ahead, as the inside of a whirl does
    FLUE_RINGS = ((0.14, 0.58, 0.0), (0.12, 0.50, 0.45), (0.30, 0.26, -0.9), (0.30, 0.14, -0.5))

    # s after the front intakes that a breath reaches the front column, the side
    # column and the flue, at the pace it crosses the bed
    COLUMN_LAG = (EMBER_AIR[14] * EMBER_ROAR_MPS / BED_MPS, EMBER_AIR[15] * EMBER_ROAR_MPS / BED_MPS)
    FLUE_LAG = EMBER_AIR[1] * EMBER_ROAR_MPS / BED_MPS

    FLAME = LUMPS = FLUE = ()     # every LED's fixed numbers, worked out once below the class

    def __init__(self):
        super().__init__()
        self.lph = [0.0] * len(self.LICKS)          # the licks' phases (rad)
        self.dph = [0.0] * (len(self.TIP_DANCE) + len(self.SWAY))   # the dance's and the sway's
        self.gph = [0.0] * len(self.GLOW)           # the glow's
        self.leaps = [[], []]     # each column's leaps: (s since it began, the height it reaches)
        self.tips = [self.TIP] * len(self.LANES)    # each lane's edge this frame, before any roar
        self.key_tips = [self.TIP, self.TIP]        # each column's edge as its deck keys follow it
        self.leans = [0.0] * len(self.LANES)
        self.breaths = [0.0] * len(self.LANES)
        # the bed: Ember's coals in the same order, each with its lump's numbers
        slow = EMBER_ROAR_MPS / self.BED_MPS
        lags = [lag * slow for lag in self.coal_lag]
        first, span = min(lags), max(lags) - min(lags)
        steps = self.BED_STEPS
        self.bed_lag = [first + span * (j + 0.5) / steps for j in range(steps)]
        self.bed_air = [0.0] * steps                # the breath each place holds
        clock = {c[0]: (c[2], c[3]) for c in self.coals}
        self.bed = []
        for (i, _, _, _, _), lag, (heat, glow, p1, p2, heart, own, breath, shimmer, rate, phase) in zip(
                self.coals, lags, self.LUMPS):
            place = min(steps - 1, int((lag - first) / span * steps))
            self.bed.append((i, heat, glow, p1, p2, *clock[heart], own, place, breath, shimmer, rate, phase))
        # its own stream, made after Ember's so theirs keep their seeds, and seeded
        # from the fans' stream like Ember's own: the fans still follow random.seed()
        self.leap_rng = random.Random()
        self.leap_rng.seed(random.getrandbits(64))

    def render(self, frame, t, dt):
        buf = frame.buf
        b = self.bellows(t)
        if self.t0 is None:
            self._first(t, dt)
        pokes = self._knobs(frame, dt)
        self._roar(t, b)
        R = self.R = self.roar_at(t)
        self._tongues(dt, R)
        self._columns(t, dt, pokes)
        self._flames(buf, R)
        self._coals(buf, t, dt, b, R)
        self._pops(buf, dt)
        self._crackle(buf, t, dt, b, R, pokes)
        self._flue(buf, t, dt, self.bellows(t - self.FLUE_LAG))
        self._sparks(frame, t, dt, b, R)
        self._escapes(frame, t, dt)

    def _first(self, t, dt):
        """The first frame: every phase takes up where t has it, as Ember's
        tongues do, and the bed already holds the breath that is crossing it."""
        super()._first(t, dt)
        at = TWO_PI * (t - dt)
        self.lph = [f * at % TWO_PI for _, f, _ in self.LICKS]
        self.dph = [f * at % TWO_PI for f, _ in self.TIP_DANCE + self.SWAY]
        self.gph = [f * at % TWO_PI for _, _, f, _ in self.GLOW]
        self.bed_air = [self.bellows(t - lag) for lag in self.bed_lag]

    def _tongues(self, dt, R):
        """Ember's tongues go on (the desk lights lick with them); the licks race
        up in a roar as they do, and the dance and the sway keep their own time."""
        super()._tongues(dt, R)
        step = TWO_PI * dt
        pace = step * (1.0 + self.ROAR_PACE * R)
        self.lph = [(p + f * pace) % TWO_PI for p, (_, f, _) in zip(self.lph, self.LICKS)]
        self.dph = [(p + f * step) % TWO_PI for p, (f, _) in zip(self.dph, self.TIP_DANCE + self.SWAY)]

    def _pops(self, buf, dt):
        """Ember's coal pops, as they are in its render()."""
        if random.random() < self.POP_RATE * dt:
            self.pops.setdefault(random.choice(self.coals)[0], 0.0)
        for i in list(self.pops):
            age = self.pops[i] = self.pops[i] + dt
            if age >= self.POP_T:
                del self.pops[i]
            else:
                buf[i] = toward(buf[i], WHITE_HOT, 0.85 * math.sin(math.pi * age / self.POP_T) ** 2)

    # -- the flames --------------------------------------------------------------
    def _columns(self, t, dt, pokes=()):
        """Where each lane's flame stands this frame: its edge before any roar
        (tips), its lean (leans) and the breath it holds (breaths); the deck's
        keys read them too. A column leaps now and then, more in a breath, to
        a height of its own each time, and all the way when its knob is
        pressed (the left one pokes the front column, as its sparks go)."""
        sin, rng, bellows = math.sin, self.leap_rng, self.bellows
        rise, length, power = self.LEAP_SHAPE
        breath, leap = [], []
        for col, lag in enumerate(self.COLUMN_LAG):
            b = bellows(t - lag)
            leaps = self.leaps[col] = [(age + dt, top) for age, top in self.leaps[col] if age + dt < length]
            due = rng.random() < self.LEAP_RATE * (1.0 + 2.0 * b) * dt
            if col in pokes:
                leaps.append((0.0, self.LEAP_TO[1]))
            elif due and not (leaps and leaps[-1][0] < self.LEAP_GAP):
                leaps.append((0.0, rng.uniform(*self.LEAP_TO)))
            breath.append(b)
            leap.append([(flash(age, rise, length, power), top) for age, top in leaps])
        d = self.dph
        (_, t0), (_, t1), (_, t2) = self.TIP_DANCE
        (_, s0), (_, s1) = self.SWAY
        rest = self.TIP + self.TIP_STOKE * self.stoke
        slow, tips, leans = [], [], []
        for col, k in self.LANES:
            edge = rest + self.TIP_BREATH * breath[col] + t0 * sin(d[0] + k)
            # a leap takes the edge from where it stands up to the leap's height and
            # back; it never pulls down an edge that a stoke already holds higher
            edge += max(0.0, max((w * (top - edge) for w, top in leap[col]), default=0.0))
            slow.append(edge)
            tips.append(edge + t1 * sin(d[1] + 1.7 * k) + t2 * sin(d[2] + 2.9 * k))
            leans.append(s0 * sin(d[3] + 1.3 * k) + s1 * sin(d[4] + 2.3 * k))
        self.tips, self.leans = tips, leans
        # a key takes few colour changes a second: it follows its column's edge
        # without the two quicker dances (the first two lanes are the columns)
        self.key_tips = slow[:2]
        self.breaths = [breath[col] for col, _ in self.LANES]

    def _flames(self, buf, R):
        """Each LED is as much in the fire as it is below the edge: (edge - its
        height) / softness through a curve that is 0.5 on the edge, steep
        there and long-tailed, so the fans above still glow with the dance.
        The licks lift the edge as their crests pass and add a little heat
        wherever they are, which is what climbs through the body."""
        pal, sin = EMBER_PALETTE, math.sin
        (_, _, a0), (_, _, a1), (_, _, a2) = self.LICKS
        w0, w1, w2 = self.lph
        lift = self.TIP_ROAR * R
        tips = [tip + lift for tip in self.tips]
        leans, breaths = self.leans, self.breaths
        reach, point, hollow = self.LICK_REACH, self.POINT, self.HOLLOW
        glow = self.LICK_GLOW * (1.0 + self.ROAR_LICK * R)
        add = self.STOKE_LIFT * self.stoke + self.ROAR_HEAT * R
        cap = self.ROAR_CAP
        for i, h, s, lane, p0, p1, p2, span, bank, sharp, swell in self.FLAME:
            n = a0 * sin(p0 + w0) + a1 * sin(p1 + w1) + a2 * sin(p2 + w2)
            x = s - leans[lane]
            x *= x
            q = (tips[lane] - point * x + reach * n - h) * sharp
            m = 0.5 + 0.5 * q / (1.0 + (q if q > 0.0 else -q))
            heat = bank + (span - hollow * x) * m + swell * breaths[lane] + glow * n
            if add > 0.0:                       # a roar or a stoke lifts it to the cap at most
                x = heat + add
                heat = x if x <= cap else heat if heat > cap else cap
            buf[i] = pal(heat)

    def _sparks(self, frame, t, dt, b, R):
        """Ember's sparks. Where two cross on one LED they are held to what one
        makes of it, keeping their hue: at full brightness that shows the
        same (the engine limits an overdriven colour the same way), but a
        pile of sparks does not grow far past 255 under that limit, which
        would make an LED step harder through a theme switch's fade than in either
        scene alone (this body is all at full red under them)."""
        super()._sparks(frame, t, dt, b, R)
        if len(self.sparks) < 2:
            return
        buf, top = frame.buf, self.SPARK_TOP
        for row in self.FLAME:
            r, g, bb = buf[row[0]]
            if r > top or g > top or bb > top:
                k = top / max(r, g, bb)
                buf[row[0]] = (r * k, g * k, bb * k)

    # -- the coal bed --------------------------------------------------------------
    def _coals(self, buf, t, dt, b, R):
        pal, sin = EMBER_PALETTE, math.sin
        gust = self._gust(dt, b, R)
        roar = self._coal_roar(t)
        air = self._bed_breath(t, dt)
        step = TWO_PI * (1.0 + self.GLOW_PACE[0] * b + self.GLOW_PACE[1] * R) * dt
        g1, g2 = self.gph = [(p + f * step) % TWO_PI for p, (_, _, f, _) in zip(self.gph, self.GLOW)]
        a1, a2 = self.GLOW[0][3], self.GLOW[1][3]
        phase, amp = gust if gust is not None else (0.0, 0.0)
        k, cap, still, coal_x = self.GUST_K, self.ROAR_CAP, self.SHIMMER_FROM, self.coal_x
        for n, (i, heat, glow, p1, p2, own_rate, own_phase, own, place, breath, shimmer, rate, phase_s) in enumerate(
                self.bed):
            g = 0.5 + a1 * sin(p1 - g1) + a2 * sin(p2 - g2)     # dwells dim, glows up
            e = air[place]
            h = heat + glow * g * g + own * sin(own_rate * t + own_phase) + breath * e
            if e > still:
                h += shimmer * e * sin(rate * t + phase_s)
            if amp:
                h += amp * sin(k * coal_x[n] - phase)
            if roar is not None:
                x = h + roar[n]
                h = x if x <= cap else h if h > cap else cap
            buf[i] = pal(h)

    def _bed_breath(self, t, dt):
        """The breath each place along the bed holds: the bellows as it gets
        there, caught quickly and let go slowly (BED_CATCH), as a coal blown on
        flares at once and takes its time to cool."""
        up, down = (1.0 - math.exp(-dt / s) for s in self.BED_CATCH)
        bellows, air = self.bellows, self.bed_air
        for j, lag in enumerate(self.bed_lag):
            b, e = bellows(t - lag), air[j]
            air[j] = e + (b - e) * (up if b > e else down)
        return air

    # -- the flue ----------------------------------------------------------------
    def _flue(self, buf, t, dt, b):
        """Two arms of flame, turning as Ember's do (with the fans' draft, the
        right ring's, faster with a breath, a roar or a stoke; b is the breath
        as it reaches the flue). Each is hottest at flue_spin, where Ember's
        arms are: it comes up over ARM_RISE ahead of that and cools away
        behind it, quickly at first and then slowly, until the other arm
        comes. Both ends are flat, so no LED steps as an arm goes by."""
        pal, cos, pi = EMBER_PALETTE, math.cos, math.pi
        Rf = self.roar_at(t, EMBER_AIR[1])
        self.flue = (self.flue + (self.FLUE_BREATH * b + self.FLUE_ROAR * Rf
                                  + self.FLUE_STOKE * self.stoke) * dt) % TWO_PI
        spin = self.flue_spin = (TWO_PI * self.FLUE_DRAFT * self.whirl + self.flue) % TWO_PI
        rise = self.ARM_RISE
        up, down = pi / rise, pi / (pi - rise)
        head = spin + rise
        lift = 0.12 * b + 0.25 * Rf
        for i, angle, heat, gain, sharp in self.FLUE:
            behind = (head - angle) % pi                    # rad behind where the nearer arm begins
            if not sharp:                                   # four LEDs cannot draw a head and a tail
                arm = 0.5 + 0.5 * cos(2.0 * (behind - rise))
            elif behind < rise:
                arm = 0.5 - 0.5 * cos(up * behind)
            else:
                arm = 0.5 + 0.5 * cos(down * (behind - rise))
                arm *= arm
            buf[i] = pal(heat + gain * arm + lift)

    # -- the deck keys: a window onto the fire ----------------------------------
    def render_kb(self, frame, t, dt):
        """The keyboard: the coals raked out across the desk (kb_looks.ember)."""
        kb_looks.ember(self, frame, t, dt)

    # Ember's window (KEY_WINDOW), looking at these flames: keys 0 and 1 are the
    # two columns' top fans, banked until a tongue leaps into them; 6 and 7 the
    # bottom fans, in the body of the fire; 8 the coal bed, flaring with the
    # breath as it reaches the middle of the bed; 2 the flue, as in Ember.
    def render_deck(self, frame, t, dt):
        pal, sin, cos = EMBER_PALETTE, math.sin, math.cos
        b = self.bellows(t)
        at = EMBER_ROAR_AT['keys']
        rows = (self.roar_at(t, at + self.KEY_ROW_S), self.roar_at(t, at))   # top row, bottom row
        (fy, _, a0), _, _ = self.LICKS
        lick = self.KEY_LICK * self.LICK_REACH * a0
        w0, cap, levels = self.lph[0], self.ROAR_CAP, self.KEY_LEVELS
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
                color = pal(min(0.56 + 0.15 * self.bed_air[self.BED_STEPS // 2] + g + 0.22 * R, cap))
                crack = max((flash(t - s, *self.KEY_CRACK[:2]) for s in self.bursts), default=0.0)
                if crack > 0.0:
                    color = toward(color, spark_color(self.CRACKLE_HEAT),
                                   self.KEY_CRACK[2] * round(crack * 3) / 3)
            else:
                lane = 1 if what == "side" else 0
                u = max(0.0, min(1.0, (y - 0.07) / 0.86))
                q = (self.key_tips[lane] + self.TIP_ROAR * R + lick * sin(TWO_PI * fy * y + 2.1 * lane + w0)
                     - (1.0 - u)) / (self.SOFT * (1.0 + self.SOFT_TOP * (1.0 - u)))
                bank = self.BANK[0] + self.BANK[1] * u ** 1.5
                h = (bank + (self.CORE[0] + self.CORE[1] * u - bank) * (0.5 + 0.5 * q / (1.0 + abs(q)))
                     + (0.05 + 0.12 * u) * self.breaths[lane] + g)
                x = h + self.ROAR_HEAT * R + stoke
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


def _rings(ch):
    """Fan ch's rings as (outer?, back?, its LEDs in order round it): a QX's
    front ring, back ring, front blade lights and back blade lights, in that
    order; an LX's ring and its blade lights."""
    rings = {}
    for led in FAN_LEDS[ch]:
        back = led.idx // 12 == 1 if led.outer else led.idx >= 30
        rings.setdefault((led.outer, back), []).append(led)
    return [(outer, back, leds) for (outer, back), leds in rings.items()]


def _flame_leds():
    """Ember2.FLAME: for each LED of the two columns, in Ember's flame order,
    (i, height 0 foot..1 top, across -1..1, lane, its phase in each lick, the
    body's heat above the bank's, the bank's, 1 / the edge's softness there,
    the bellows' lift)."""
    cls, rows = Ember2, []
    for col, name in enumerate(("front", "side")):
        for ch in COLUMNS[name]:
            back_leds = {led.i for _, back, ring in _rings(ch) if back for led in ring}
            for led in FAN_LEDS[ch]:
                u = max(0.0, min(1.0, (led.y - 0.07) / 0.86))       # 0 top, 1 bottom, as Ember has it
                h = 1.0 - u
                s = (led.x - FANS[ch][2]) / (R_OUTER * X_SQUASH)    # these fans are seen edge-on
                back = led.i in back_leds
                # each lick's crest tilts across the fan, the finer the more, and
                # comes a moment later to the back ring
                phases = [TWO_PI * fy * led.y + 2.1 * col + 1.2 * s * (j + 1) - (0.5 if back else 0.0)
                          for j, (fy, _, _) in enumerate(cls.LICKS)]
                core = (cls.CORE[0] + cls.CORE[1] * u + (0.0 if led.outer else cls.CORE_DISC)
                        - (cls.CORE_BACK if back else 0.0))
                bank = cls.BANK[0] + cls.BANK[1] * u ** 1.5
                rows.append((led.i, h, s, 2 if back else col, *phases, core - bank, bank,
                             1.0 / (cls.SOFT * (1.0 + cls.SOFT_TOP * h)), 0.05 + 0.12 * u))
    return tuple(rows)


def _coal_leds():
    """Ember2.LUMPS: for each LED of the coal bed, in Ember's coal order, (heat,
    glow gain, its phase in each glow wave, the LED at its lump's heart, own
    breath, breath gain, shimmer, shimmer rate, shimmer phase). Each ring is
    cut into lumps of coal: three or four round an outer ring, two on a QX's
    six front blade lights, one on the others, unevenly placed and sized from
    hashf, so the bed is the same bed every time. An LED's weight is 1 at its
    lump's heart and falls away into the crust between two lumps."""
    cls, rows = Ember2, []
    for ch in ROWS["cold"] + ROWS["floor"]:
        made = {}
        for r, (outer, back, ring) in enumerate(_rings(ch)):
            lumps = (3 + (hashf(ch, r) < 0.5)) if outer else 2 if len(ring) == 6 else 1
            turn = TWO_PI * hashf(ch, 10 + r)
            hearts = [turn + TWO_PI * (j + 0.5 * (hashf(ch, 20 + 7 * r + j) - 0.5)) / lumps for j in range(lumps)]
            widths = [(0.24 + 0.10 * hashf(ch, 40 + 7 * r + j)) * TWO_PI / lumps for j in range(lumps)]
            nearest = [min(ring, key=lambda l: ang_dist(l.angle, c)).i for c in hearts]
            for led in ring:
                w, heart = max((math.exp(-ang_dist(led.angle, c) ** 2 / (2.0 * wd * wd)), i)
                               for c, wd, i in zip(hearts, widths, nearest))
                if outer:
                    heat, glow, breath = (c + (hh - c) * w for c, hh in zip(cls.CRUST, cls.HEART))
                    own, shimmer = cls.OWN * w, cls.SHIMMER * w
                else:
                    heat, glow, breath = cls.DISC[0] + 0.06 * w, cls.DISC[1], cls.DISC[2]
                    own, shimmer = 0.5 * cls.OWN, 0.6 * cls.SHIMMER
                lag = 0.5 if back else 0.0          # the glow comes a moment later to the back ring
                p1, p2 = (TWO_PI * (kx * led.x + ky * led.y) + lag for kx, ky, _, _ in cls.GLOW)
                f0, f1 = cls.SHIMMER_HZ
                made[led.i] = (heat - (cls.DEEP if back else 0.0), glow, p1, p2, heart, own, breath, shimmer,
                               TWO_PI * (f0 + (f1 - f0) * hashf(led.i, 3)), TWO_PI * hashf(led.i, 4))
        rows += [made[led.i] for led in FAN_LEDS[ch]]
    return tuple(rows)


def _flue_leds():
    """Ember2.FLUE: for each LED of the rear fan, (i, its angle plus what its
    ring trails by, heat, arm gain, sharp?). Only the back blades' four LEDs
    are not sharp: two arms on four lights can only swell and ebb."""
    rows = []
    for (heat, gain, trail), (_, _, ring) in zip(Ember2.FLUE_RINGS, _rings(1)):
        rows += [(led.i, led.angle + trail, heat, gain, len(ring) > 4) for led in ring]
    return tuple(rows)


Ember2.FLAME, Ember2.LUMPS, Ember2.FLUE = _flame_leds(), _coal_leds(), _flue_leds()
SCENES['ember'] = Ember2

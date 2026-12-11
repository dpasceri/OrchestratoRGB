"""The firefly theme: the scene `firefly` is Firefly2, anims.Firefly
reworked. anims.Firefly itself is not changed: this class stands on it.

What is new is the night the fireflies live in, and the light they leave in
it. The swarm itself (its clocks, the waves, the trains, the penlight, the
clouds' and shooting stars' times) is anims.Firefly's, untouched."""
import heapq
import math
import random

from .. import kb_looks
from ...devices import st100
from ..anims import SCENES, FLY, SHEEN, STAR, Firefly, hashf, smoothstep, swell, toward, travel, window
from ..looks import RING_ANGLE
from ...map.linkmap import FANS, FAN_LEDS, make_palette
from ...devices.nightsword import FRONT, SCROLL, LOGO, REAR

TWO_PI = 2 * math.pi

# The night by case height, as looks.NIGHT_FIELD: a little deeper, and the
# grass a cooler green, so the fireflies are the one warm light in it.
NIGHT = make_palette([(0.00, (4, 10, 72)), (0.30, (3, 16, 62)), (0.44, (0, 34, 46)),
                      (0.62, (0, 52, 26)), (0.82, (3, 88, 16)), (1.00, (5, 104, 18))])
MOON_CH = 1
SKY_FANS, TREE_FANS = (14, 15), (16, 18)
MEADOW_FANS = (17, 13, 2, 4, 6, 5, 3)
MOON_DISC = (130.0, 154.0, 248.0)   # anims.MOON's periwinkle, as bright as a LED goes
CORONA = (42.0, 62.0, 200.0)        # the haze round it
DESK_MOON = (117.0, 139.0, 223.0)   # the moons on the mouse and the stand: MOON_DISC, a little softer
# moonlight where it lands, at the LED that faces the moon squarely
SKY_GLOW = (10.0, 34.0, 100.0)      # the sky toward the moon
TREE_RIM = (16.0, 74.0, 84.0)       # the crowns' lit edge
GRASS_RIM = (11.0, 42.0, 14.0)      # dew
SKY_SHARE = {14: (0.14, 0.34), 15: (0.35, 0.45)}    # fan -> (all of it, more toward the moon)
TREE_SHADE, GRASS_SHADE = 0.5, 0.7  # what is left of a fan's own colour on its far side
WIND = (14.0, 50.0, 8.0)            # a gust's crest in the grass (anims.SHEEN, cooler)
CREST = (8.0, 26.0, 10.0)           # the line of the crest catching the moon
MIST = (20.0, 80.0, 74.0)
MIST_Y, MIST_DEEP = 0.62, 0.12      # case height it lies at, and how deep (case units)
MIST_WAVE = TWO_PI / 0.3            # rad per case unit: wisps 0.3 apart
MIST_DARK = 0.35                    # of its light left with the moon covered
HOT = (215.0, 255.0, 40.0)          # a flash at its very middle, at its peak: FLY toward yellow, never white
HALO = (140.0, 248.0, 22.0)         # its light on the leaves round the firefly: a little greener than FLY
AFTER = ((30.0, 130.0, 24.0), (140.0, 240.0, 24.0))    # what it leaves there: as it fades out, when fresh
BOUNCE = (64.0, 200.0, 26.0)        # the swarm's light on whatever is near it
BOUNCE_REACH = 0.40                 # case units from fan to fan
FAR = (140.0, 235.0, 30.0)          # a firefly far off, through the mist
# The standing stars: fan -> {LED in the fan: magnitude 0..1}. Set by hand,
# so it is the same sky every night and no two bright ones sit side by side;
# fewer and fainter on the fan by the moon. A QX has two outer rings one
# behind the other (0-11, 12-23), a LED of each at the same place.
STARS = {14: {6: 1.0, 9: 0.55, 3: 0.4, 11: 0.22, 1: 0.18},
         15: {5: 0.8, 20: 0.5, 2: 0.36, 16: 0.24, 7: 0.2, 13: 0.16, 10: 0.12}}
# where a firefly drifts by with its light on: along the row under the glass,
# skimming the tops of its fans, or up and down the lower two fans of a column
# (from, to, the fans it passes)
DRIFT_PATHS = (((0.13, 0.90), (0.81, 0.90), (2, 4, 6)),
               ((0.12, 0.90), (0.12, 0.42), (17, 16)),
               ((0.55, 0.90), (0.55, 0.42), (13, 18)))


def _tables():
    """Each LED's share of the night, worked out once: the sky, the trees and
    the meadow, fan by fan."""
    mx, my = FANS[MOON_CH][2], FANS[MOON_CH][3]
    sky, trees, meadow = [], [], []
    for ch in SKY_FANS + TREE_FANS + MEADOW_FANS:
        _, _, cx, cy = FANS[ch]
        lean = math.atan2(mx - cx, cy - my)         # where the moon is, as Led.angle runs
        p1, p2 = TWO_PI * hashf(ch, 21), TWO_PI * hashf(ch, 22)
        rows = []
        for led in FAN_LEDS[ch]:
            c = math.cos(led.angle - lean)
            base = NIGHT(led.y)
            if ch in SKY_FANS:
                all_, more = SKY_SHARE[ch]
                g = all_ + more * ((0.5 + 0.5 * c) ** 1.5 if led.outer else 0.5)
                rows.append((led.i, base, tuple(x * g for x in SKY_GLOW)))
                continue
            mist = math.exp(-((led.y - MIST_Y) / MIST_DEEP) ** 2)
            mist = mist if mist > 0.04 else 0.0
            wisp = MIST_WAVE * led.y - 2.6 * led.x  # they rise, the side column a little behind
            if ch in TREE_FANS:
                # the far side of a crown is in its own shadow; the blades in between
                k = TREE_SHADE + (1.0 - TREE_SHADE) * (0.5 + 0.5 * c if led.outer else 0.4)
                # what looks down at the meadow catches the fireflies' light
                under = 0.25 + 0.75 * (0.5 - 0.5 * math.cos(led.angle)) ** 2
                rows.append((led.i, *(x * k for x in base), led.angle, 1.0 if led.outer else 0.25,
                             mist, wisp, under + mist))
            else:
                k = GRASS_SHADE + (1.0 - GRASS_SHADE) * (0.5 + 0.5 * c if led.outer else 0.55)
                # clumps round each fan, so the grass is not one flat green
                k *= 0.95 + 0.12 * math.sin(2 * led.angle + p1) + 0.08 * math.sin(3 * led.angle + p2)
                rim = max(0.0, c) ** 3 if led.outer else 0.2 * (0.5 + 0.5 * c) ** 2
                dew = TWO_PI * (0.25 + 0.6 * hashf(led.i, 23)) if rim > 0.08 and led.outer else 0.0
                rows.append((led.i, TWO_PI * 2.0 * led.x, *(x * k for x in base),
                             *(x * rim for x in GRASS_RIM), dew, TWO_PI * hashf(led.i, 24),
                             mist, wisp, 0.5 + mist))
        (sky if ch in SKY_FANS else trees if ch in TREE_FANS else meadow).append((ch, lean, tuple(rows)))
    return tuple(sky), tuple(trees), tuple(meadow)


SKY, TREES, MEADOW = _tables()
# how much of a flash on one fan lands on another: fan -> ((fan, share), ...)
BOUNCE_TO = {a: tuple((b, math.exp(-(math.hypot(FANS[a][2] - FANS[b][2], FANS[a][3] - FANS[b][3])
                                     / BOUNCE_REACH) ** 2))
                      for b in TREE_FANS + MEADOW_FANS if b != a)
             for a in FANS}
# the moon's LEDs: (index, x, on the corona, its share of the light, angle). A
# gibbous moon: the disc's lower left limb is in shadow.
MOON_LEDS = tuple((led.i, led.x, led.outer,
                   1.0 if led.outer else 0.74 + 0.26 * math.cos(led.angle - math.radians(55.0)), led.angle)
                  for led in FAN_LEDS[MOON_CH])
# the LEDs that have leaves or grass to keep a flash's light: not the sky's, not the moon's
LEAVES = frozenset(led.i for ch in TREE_FANS + MEADOW_FANS for led in FAN_LEDS[ch])
# the standing stars: (index, magnitude, its two shimmer rates in rad/s, their phases)
STARFIELD = tuple((FAN_LEDS[ch][k].i, mag, TWO_PI * (0.5 + 0.9 * hashf(ch, k)),
                   TWO_PI * (0.17 + 0.23 * hashf(ch, k + 40)),
                   TWO_PI * hashf(ch, k + 80), TWO_PI * hashf(ch, k + 120))
                  for ch, stars in STARS.items() for k, mag in stars.items())


def ember(color, held, most):
    """color with the light a flash left on it: `held` (0..1) of the flash,
    fading. It goes toward AFTER by most x held, and AFTER itself cools from
    its fresh colour to its faint one as held falls."""
    (r0, g0, b0), (r1, g1, b1) = AFTER
    w = most * held
    r, g, b = color
    return (r + (r0 + (r1 - r0) * held - r) * w, g + (g0 + (g1 - g0) * held - g) * w,
            b + (b0 + (b1 - b0) * held - b) * w)


class Firefly2(Firefly):
    """anims.Firefly's meadow under a real moon. The same swarm, clouds and
    shooting stars; what changed is the night round them and the light the
    fireflies leave in it:

    - The moon is as bright as the fan goes, a gibbous disc in a hazy corona,
      and its light lands on every fan from where it hangs: the sky is a
      deep blue, lighter toward it, and the trees' crowns and the dewy grass
      carry a lit edge on the side that faces it and are darker on the
      other. A cloud over the moon takes that light off the whole case, its
      shadow crossing from the side it drifts in from, the stars come out a
      little, and then it gives the light back.
    - The sky has standing stars of its own magnitudes that shimmer slowly
      (anims.Firefly's stars still swell up among them).
    - The crowns rock in the gusts that comb the grass, the dew on the grass
      glistens, and a gust is a bright crest with a dark trough behind it,
      the line of the crest catching the moon.
    - Mist lies between the trees and the meadow and rises through them in
      slow wisps, lit by the moon.
    - The night is cool and the fireflies are the one warm light in it. A
      flash is chartreuse where the firefly is, a shade hotter at its very
      middle and a little greener on the leaves round it, and it leaves its
      light where it sat: every LED of the trees and the grass holds what a
      flash gave it and lets it go over a second or two, cooling toward the
      grass's green, so a firefly's J stays drawn for a moment and a wave
      ebbs out of the meadow instead of stopping (a train's pulses still
      start and end dark: only its last one leaves its light). A flash
      lands on the fans next to it too, most on the mist and on the
      undersides of the crowns.
    - Further off, small fireflies (one LED each) keep their own clocks in
      the trees and the grass and take up the waves a moment late, as the
      desk's do: the swarm has depth.
    - Now and then, while the swarm is scattered, one firefly drifts by with
      its light on: a soft glow that glides along the row under the glass or
      up a column for a few seconds and leaves a short trail.

    The mouse and the stand wear the same night: the brighter moon, the
    cooler grass, and their fireflies leave their light behind in the same
    way. The mousepad, the dial rings and the deck keys are anims.Firefly's,
    on the new grass."""

    SHADOW = 0.85                 # of a cloud's depth taken off the moonlight everywhere
    SHADOW_BODY = 0.25            # and a quarter as much off the trees' and the grass's own colour
    SHADOW_LAG = 0.12             # of its crossing: how much sooner or later at the case's far end
    SKY_BREATH = (0.07, 23.0)     # the sky's glow swells this much, over this many s
    CORONA_DRIFT = (0.15, 26.0, 0.1, 41.0)   # haze: a lobe this strong round in this many s, twice
    STAR_LEVEL = 0.7              # the brightest standing star, toward STAR
    STAR_SHIMMER = 0.3            # of its light, either way
    STAR_OUT = 0.35               # more of them with the moon covered
    MIST_RISE = (0.52, 0.19)      # rad/s its two wisp trains climb at (y runs downward: + is up)
    SWAY = (0.3, 3.4)             # the crowns' lit edge rocks this far (rad) in a full gust, in this many s
    DEW = 0.3                     # of the grass's lit edge, either way, each LED on its own slow clock
    TROUGH = 0.3                  # of the grass's own colour gone in a full gust's trough
    # the light a flash leaves on the leaves
    HALO_SHARE = 0.34             # of the flash, on the leaves round the firefly
    HALO_SIGMA = 0.10             # case units: a fan's radius
    AFTER_HALO = 0.3              # of that, kept: the glow that stays is where the firefly sat
    AFTER_LEVEL = 0.8             # toward AFTER where the firefly sat, as it goes dark
    AFTER_S = 0.9                 # s: it ebbs away over (e-folding)
    BOUNCE_LEVEL = 0.10           # toward BOUNCE where a whole wave flashes next door
    # the far fireflies: fan -> how many live there
    FAR_HOMES = {16: 2, 18: 2, 17: 1, 13: 1, 2: 1, 4: 1, 6: 1, 5: 1, 3: 1}
    FAR_LEVEL = 0.7               # toward FAR at a flash's peak
    FAR_LAG = 0.25                # s more than REACT_S: they answer late
    FAR_HOP = 0.6                 # chance one moves along its fan before a flash
    # the drifting firefly (never while the swarm flashes together)
    DRIFT_FIRST = (3.0, 7.0)      # s after selecting before the first
    DRIFT_GAP = (6.0, 13.0)       # s from one's end to the next
    DRIFT_S = (2.4, 3.4)          # s it glows
    DRIFT_FLIGHT = (0.35, 0.5)    # of its path covered while it glows
    DRIFT_ROW = 0.5               # chance it takes the row under the glass (else a column)
    DRIFT_LEVEL = 0.6             # toward FLY at its middle, at its peak
    DRIFT_SIGMA = 0.08            # case units: softer than a flash
    DRIFT_BOB = (0.018, 1.4)      # case units up and down as it goes, this many times
    DRIFT_TRAIL = 0.6             # of its light held behind it (as a flash's is)

    MOUSE_SKY = (8.0, 28.0, 126.0)
    MOUSE_GRASS = NIGHT(0.92)
    PAD_GRASS = NIGHT(0.95)

    def __init__(self):
        super().__init__()
        self.after = {}           # Led.i -> the flash light it holds, 0..1 (_afterglow)
        for fly in self.flies:
            fly["wide"] = None    # its flash's halo, LED by LED (_wide)
        self.lit = dict.fromkeys(FANS, 0.0)         # fan -> the flashes on it now (for _bounce)
        rng = self.far_rng = random.Random()        # the far fireflies' own stream
        self.far = []
        for ch, count in self.FAR_HOMES.items():
            outer = [led for led in FAN_LEDS[ch] if led.outer]
            for _ in range(count):
                led = rng.choice(outer)
                self.far.append({"phase": rng.random(), "period": rng.uniform(*self.PERIOD),
                                 "flash": None, "n": 1, "outer": outer, "led": led})
        self.far_kicks = []       # heap of (due t, far firefly index, phase nudge)
        self.drift_rng = random.Random()            # the drifting firefly's own stream
        self.drifter = self.next_drifter = None
        # the desk's grass, on the new night (laid out as anims.Firefly lays it)
        self.stand_band = []
        for led, tuft in zip(st100.BAND, self.STAND_TUFTS):
            a = TWO_PI * st100.ANGLE[led]
            x, y = math.sin(a), -math.cos(a)
            grass = NIGHT(0.5 + 0.24 * (1.0 + y))
            self.stand_band.append((led, x, y, (grass[0] * tuft, grass[1] * tuft, grass[2] * tuft)))
        self.ring_grass = []
        for tufts in self.RING_TUFTS:
            ring = []
            for a, tuft in zip(RING_ANGLE, tufts):
                x, y = math.sin(TWO_PI * a), -math.cos(TWO_PI * a)
                grass = NIGHT(0.5 + 0.24 * (1.0 + y))
                ring.append((x, y, (grass[0] * tuft, grass[1] * tuft, grass[2] * tuft)))
            self.ring_grass.append(ring)
        self.mouse_after = [0.0] * 4                # the light its firefly left, per LED
        self.stand_after = [0.0] * st100.LED_COUNT

    def render(self, frame, t, dt):
        if self.t0 is None:
            self.t0 = t
        buf = frame.buf
        self._clouds(t)
        self._night(buf, t)
        self._standing_stars(buf, t)
        self._stars(buf, t)
        self._moon(buf, t)
        self._meteors(frame, t, dt)
        self._penlight(frame.dials, t)
        self._climax(dt)
        self._far_flies(buf, t, dt)
        self._afterglow(buf, dt)
        self._drifter(buf, t)
        self._fireflies(frame, t, dt)

    # -- moonlight ---------------------------------------------------------------
    def moonlight(self, t, x):
        """0..1: how much of the moon's light reaches case position x (0 the
        front, 1 the rear). A cloud takes it off, most as it is half way
        across the moon, sooner or later along the case as its shadow comes."""
        c = self.cloud(t)
        if c >= 1.0:
            return 1.0
        depth, _, way, _ = self.cloud_shape(c)
        c -= way * self.SHADOW_LAG * (x - FANS[MOON_CH][2])
        return 1.0 - self.SHADOW * depth * math.exp(-((c - 0.5) / 0.25) ** 2)

    def _bounce(self):
        """How much of the swarm's light lands on each fan from the others (as
        they flashed last frame), eased off so a whole wave does not drown
        the fan."""
        got = dict.fromkeys(TREE_FANS + MEADOW_FANS, 0.0)
        for fan, light in self.lit.items():
            if light > 0.02:
                for ch, share in BOUNCE_TO[fan]:
                    got[ch] += light * share
        return {ch: x / (1.0 + 0.5 * x) for ch, x in got.items()}

    def _night(self, buf, t):
        """The sky, the trees and the meadow, every LED of them: its own
        colour, the moon's light on it, the wind, the mist and the swarm's
        light from the fans next door."""
        sin, cos = math.sin, math.cos
        clear = self.cloud(t) >= 1.0
        swell_, period = self.SKY_BREATH
        for ch, _, rows in SKY:
            m = 1.0 if clear else self.moonlight(t, FANS[ch][2])
            m *= 1.0 + swell_ * sin(TWO_PI * t / period + ch)
            for i, (r, g, b), (lr, lg, lb) in rows:
                buf[i] = (r + lr * m, g + lg * m, b + lb * m)
        bounce = self._bounce()
        gust = self.gust(t)
        w1, w2 = self.MIST_RISE
        a1, a2 = w1 * t, w2 * t + 1.3
        mr, mg, mb = MIST
        br, bg, bb = BOUNCE
        tr, tg, tb = TREE_RIM
        most, sway_s = self.SWAY
        dusk = self.SHADOW_BODY
        for ch, lean, rows in TREES:
            m = 1.0 if clear else self.moonlight(t, FANS[ch][2])
            haze = MIST_DARK + (1.0 - MIST_DARK) * m
            lit = self.BOUNCE_LEVEL * bounce[ch]
            body = 1.0 - dusk * (1.0 - m)
            # the crowns rock in the gusts, and their lit edge with them
            lean += most * gust * (sin(TWO_PI * t / sway_s + ch)
                                   + 0.4 * sin(TWO_PI * t / (0.37 * sway_s) + 2.0 * ch))
            for i, r, g, b, angle, edge, mist, wisp, catch in rows:
                if body < 1.0:
                    r *= body
                    g *= body
                    b *= body
                c = cos(angle - lean)
                if c > 0.0:
                    k = edge * c * c * c * m
                    r += tr * k
                    g += tg * k
                    b += tb * k
                if mist:
                    d = mist * haze * (0.5 + 0.34 * sin(wisp + a1) + 0.16 * sin(0.6 * wisp + a2))
                    r += mr * d
                    g += mg * d
                    b += mb * d
                if lit > 0.004:
                    k = lit * catch
                    r += (br - r) * k
                    g += (bg - g) * k
                    b += (bb - b) * k
                buf[i] = (r, g, b)
        sr, sg, sb = WIND
        cr, cg, cb = CREST
        roll = 1.6 * t
        glint, lee = self.DEW, self.TROUGH * gust
        for ch, _, rows in MEADOW:
            m = 1.0 if clear else self.moonlight(t, FANS[ch][2])
            haze = MIST_DARK + (1.0 - MIST_DARK) * m
            lit = self.BOUNCE_LEVEL * bounce[ch]
            body = 1.0 - dusk * (1.0 - m)
            for i, xp, r, g, b, lr, lg, lb, dew, dp, mist, wisp, catch in rows:
                s = 0.5 + 0.5 * sin(xp - roll)      # crests roll front -> rear, as anims.Firefly's
                s3 = s * s * s
                w = gust * s3
                k = w * s3 * m                      # the crest's own line, catching the moon
                q = 1.0 - s
                q = (1.0 - lee * q * q * q) * body  # and its trough: the grass bent away
                e = m * (1.0 + glint * sin(dew * t + dp)) if dew else m     # dew glistens
                r = r * q + lr * e + sr * w + cr * k
                g = g * q + lg * e + sg * w + cg * k
                b = b * q + lb * e + sb * w + cb * k
                if mist:
                    d = mist * haze * (0.5 + 0.34 * sin(wisp + a1) + 0.16 * sin(0.6 * wisp + a2))
                    r += mr * d
                    g += mg * d
                    b += mb * d
                if lit > 0.004:
                    k = lit * catch
                    r += (br - r) * k
                    g += (bg - g) * k
                    b += (bb - b) * k
                buf[i] = (r, g, b)

    def _standing_stars(self, buf, t):
        sin, k = math.sin, self.STAR_SHIMMER
        top = self.STAR_LEVEL * (1.0 + self.STAR_OUT * (1.0 - self.moonlight(t, FANS[15][2])))
        if top > 1.0:
            top = 1.0
        sr, sg, sb = STAR
        for i, mag, f1, f2, p1, p2 in STARFIELD:
            w = top * mag * (1.0 - k + k * sin(f1 * t + p1) * sin(f2 * t + p2))
            r, g, b = buf[i]
            buf[i] = (r + (sr - r) * w, g + (sg - g) * w, b + (sb - b) * w)

    def _moon(self, buf, t):
        """The disc and its corona, then the cloud over them as anims.Firefly
        draws it: each LED dimmed as the cloud's body passes its x, the
        corona's LEDs just ahead of it lit by the moon first."""
        sin, exp = math.sin, math.exp
        s1, t1, s2, t2 = self.CORONA_DRIFT
        a1, a2 = TWO_PI * t / t1, TWO_PI * t / t2
        c = self.cloud(t)
        shade = c < 1.0
        if shade:
            depth, width, way, lining = self.cloud_shape(c)
            mx = FANS[MOON_CH][2]
            xc = mx - 0.07 + 0.14 * (c if way > 0 else 1.0 - c)
            lit = lining * exp(-((xc - mx) / 0.05) ** 2)
            lead = xc + way * 1.3 * width
        dr, dg, db = MOON_DISC
        hr, hg, hb = CORONA
        for i, x, outer, share, angle in MOON_LEDS:
            if outer:
                k = 1.0 + s1 * sin(angle - a1) + s2 * sin(2.0 * angle + a2)
                col = (hr * k, hg * k, hb * k)
            else:
                col = (dr * share, dg * share, db * share)
            if shade:
                if lit > 0.004 and outer:
                    col = toward(col, MOON_DISC, lit * exp(-((x - lead) / (0.6 * width)) ** 2))
                k = 1.0 - depth * exp(-((x - xc) / width) ** 2)
                col = (col[0] * k, col[1] * k, col[2] * k)
            buf[i] = col

    # -- the far fireflies ---------------------------------------------------------
    def _far_flies(self, buf, t, dt):
        """One LED each, on clocks of their own that the swarm's flashes nudge
        (they never nudge back), so they scatter with it and take up its
        waves and trains a moment late."""
        flies, kicks, rng = self.far, self.far_kicks, self.far_rng
        while kicks and kicks[0][0] <= t:
            _, k, nudge = heapq.heappop(kicks)
            ph = flies[k]["phase"]
            flies[k]["phase"] = max(0.0, ph - nudge * math.sin(TWO_PI * ph))
        level = self.FAR_LEVEL
        for fly in flies:
            fly["phase"] += dt / fly["period"]
            if fly["phase"] >= 1.0 and not self._lit(fly):
                if rng.random() < self.FAR_HOP:
                    fly["led"] = rng.choice(fly["outer"])
                fly["phase"], fly["n"] = 0.0, self._desk_n(t)
                fly["flash"] = t - self._on_beat(t, fly["n"])
            a = fly["flash"]
            if a is None:
                continue
            a = fly["flash"] = a + dt
            if a <= 0.0:
                continue
            if a >= self.train_len(fly["n"]):
                fly["flash"] = None
                continue
            i = fly["led"].i
            buf[i] = toward(buf[i], FAR, level * self.train(a, fly["n"], dt))

    # -- the light a flash leaves ----------------------------------------------------
    def _afterglow(self, buf, dt):
        """What the flashes before left behind, under the ones showing now:
        every LED with leaves or grass holds the most light a flash gave it
        (_flashes, _drifter) and lets it go slowly (AFTER_S), cooling toward
        the grass's green, so the leaf a firefly sat on glows on and its J
        stays drawn. The sky keeps none."""
        after, most = self.after, self.AFTER_LEVEL
        if not after:
            return
        (r0, g0, b0), (r1, g1, b1) = AFTER
        fade = math.exp(-dt / self.AFTER_S)
        for i in list(after):
            m = after[i] * fade
            if m < 0.02:
                del after[i]
                continue
            after[i] = m
            w = most * m
            r, g, b = buf[i]
            buf[i] = (r + (r0 + (r1 - r0) * m - r) * w, g + (g0 + (g1 - g0) * m - g) * w,
                      b + (b0 + (b1 - b0) * m - b) * w)

    def _last_pulse(self, a, n):
        """True once a flash `a` s on is in its last pulse. Only that one
        leaves its light behind, so a train stays dark between its pulses."""
        return n <= 1 or a >= (n - 1) * self.TRAIN_GAP

    # -- a firefly drifting by with its light on --------------------------------------
    def _drifter(self, buf, t):
        rng = self.drift_rng
        if self.next_drifter is None:
            self.next_drifter = t + rng.uniform(*self.DRIFT_FIRST)
        fly = self.drifter
        if fly is None:
            if t < self.next_drifter:
                return
            if self.coupling(t) >= 0.5 * self.KICK:     # the swarm is in step: it keeps out of the waves
                self.next_drifter = t + 1.0
                return
            a, b, fans = DRIFT_PATHS[0] if rng.random() < self.DRIFT_ROW else DRIFT_PATHS[rng.choice((1, 2))]
            span = rng.uniform(*self.DRIFT_FLIGHT)
            u0 = rng.uniform(0.0, 1.0 - span)
            u1 = u0 + span
            if rng.random() < 0.5:
                u0, u1 = u1, u0
            fly = self.drifter = {"t": t, "s": rng.uniform(*self.DRIFT_S),
                                  "from": (a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0),
                                  "to": (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1),
                                  "leds": [led for ch in fans for led in FAN_LEDS[ch]],
                                  "bob": rng.uniform(0.0, TWO_PI)}
        age, life = t - fly["t"], fly["s"]
        if age >= life:
            self.drifter = None
            self.next_drifter = t + rng.uniform(*self.DRIFT_GAP)
            return
        level = self.DRIFT_LEVEL * swell(age, 0.3 * life, life)
        if level < 0.004:
            return
        u = age / life
        glide = smoothstep(u)                           # it sets off gently and settles
        (x0, y0), (x1, y1) = fly["from"], fly["to"]
        rise, turns = self.DRIFT_BOB
        x = x0 + (x1 - x0) * glide
        y = y0 + (y1 - y0) * glide + rise * math.sin(TWO_PI * turns * u + fly["bob"])
        c = 1.0 / (2 * self.DRIFT_SIGMA ** 2)
        fr, fg, fb = FLY
        exp, after, trail = math.exp, self.after, self.DRIFT_TRAIL
        for led in fly["leds"]:
            w = level * exp(-((led.x - x) ** 2 + (led.y - y) ** 2) * c)
            if w < 0.01:
                continue
            i = led.i
            if trail * w > after.get(i, 0.0):
                after[i] = trail * w
            r, g, b = buf[i]
            buf[i] = (r + (fr - r) * w, g + (fg - g) * w, b + (fb - b) * w)

    # -- the swarm: anims.Firefly's, with the light it leaves ------------------------
    def _fireflies(self, frame, t, dt):
        """anims.Firefly._fireflies with two changes: a flash also nudges the
        far fireflies, and the swarm's light is drawn by _flashes."""
        flies = self.flies
        for fly in flies:
            fly["phase"] += dt / fly["period"]
        while self.kicks and self.kicks[0][0] <= t:
            _, j, nudge = heapq.heappop(self.kicks)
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
            fly["wide"] = self._wide(fly)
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
                late = t + self.REACT_S + self.FAR_LAG
                for k, other in enumerate(self.far):
                    led = other["led"]
                    d = math.hypot(led.x - fly["x"], led.y - fly["y"])
                    heapq.heappush(self.far_kicks, (late + d / self.REACH, k, eps))
        self._flashes(frame.buf, dt)

    def _wide(self, fly):
        """A flash's halo for each LED of its fan, worked out once as it
        starts: (index, x, y, on the blades, its share of the flash). The
        halo is a fan wide and the firefly moves a LED or so, so it stays
        round the perch. None for one that glides in from another fan: its
        halo goes with it (_flashes)."""
        if fly["from"] is not None:
            return None
        x, y, exp = fly["x"], fly["y"], math.exp
        share, c = self.HALO_SHARE, 1.0 / (2 * self.HALO_SIGMA ** 2)
        return [(led.i, led.x, led.y, not led.outer, share * exp(-((led.x - x) ** 2 + (led.y - y) ** 2) * c))
                for led in FAN_LEDS[fly["fan"]]]

    def _flashes(self, buf, dt):
        """Each flash, as anims.Firefly paints it (the same core, as wide and
        as bright) but for three things: its very middle is a shade hotter
        (HOT), the leaves round it take a greener light (HALO) and a little
        more of it, and the leaves keep what they got for _afterglow."""
        exp = math.exp
        after, lit = self.after, self.lit
        c1, c2 = 1.0 / (2 * 0.032 ** 2), 1.0 / (2 * self.HALO_SIGMA ** 2)
        fr, fg, fb = FLY
        hr, hg, hb = HALO
        xr, xg, xb = HOT[0] - fr, HOT[1] - fg, HOT[2] - fb
        share, kept = self.HALO_SHARE, self.AFTER_HALO
        for ch in lit:
            lit[ch] = 0.0
        for j, fly in enumerate(self.flies):
            a = fly["flash"]
            if a is None:
                continue
            a = fly["flash"] = a + dt
            n = self.fly_n[j]
            if a <= 0.0:
                continue
            if a >= self.train_len(n):
                fly["flash"] = None
                continue
            env = self.train(a, n, dt)
            lit[fly["fan"]] += env
            keeps = self._last_pulse(a, n)
            x, y = self._stroke(fly, a, n)
            wide = fly["wide"]
            if wide is None:                        # gliding in: its halo goes with it
                wide = [(led.i, led.x, led.y, not led.outer,
                         share * exp(-((led.x - x) ** 2 + (led.y - y) ** 2) * c2))
                        for led in (fly["leds"] if fly["from"] is not None else FAN_LEDS[fly["fan"]])]
            for i, lx, ly, blade, halo in wide:
                lx -= x
                ly -= y
                d2 = lx * lx + ly * ly
                if d2 < 0.0123:                     # within 3.5 widths of the core: more is under 0.003
                    core = exp(-d2 * c1)
                    if blade:                       # the blades carry the body of it
                        core *= 1.3
                        if core > 1.0:
                            core = 1.0
                    core *= env
                else:
                    core = 0.0
                halo *= env
                w = core + halo
                if w < 0.02:
                    continue
                if w > 1.0:
                    w = 1.0
                if keeps and i in LEAVES:
                    m = core + kept * halo
                    if m > after.get(i, 0.0):
                        after[i] = m if m < 1.0 else 1.0
                s = 1.6 * core
                if s > 1.0:                         # FLY at full, never past it
                    s = 1.0
                h = 1.6 * halo * (1.0 - s)          # the leaves' light, where the firefly's is not
                hot = 2.5 * core - 1.5              # its hot middle: the last 0.4 of the core
                if hot < 0.0:
                    hot = 0.0
                k = 1.0 - 0.85 * w
                r, g, b = buf[i]
                buf[i] = (r * k + (fr + xr * hot) * s + hr * h, g * k + (fg + xg * hot) * s + hg * h,
                          b * k + (fb + xb * hot) * s + hb * h)

    # -- the keyboard: the same night laid flat ---------------------------------------
    def render_kb(self, frame, t, dt):
        """The keyboard: the meadow from where you sit (kb_looks.firefly)."""
        kb_looks.firefly(self, frame, t, dt)

    # -- the mouse: anims.Firefly's, under the new moon ------------------------------
    def render_mouse(self, frame, t, dt):
        """As anims.Firefly.render_mouse: grass front and back, the wheel's
        sky and star, the moon on the palm, one firefly gliding back to
        front. The moon is the new one, and the firefly's light stays behind
        it on each LED it passed (mouse_after)."""
        if self.t0 is None:
            self.t0 = t
        m, sin, exp = frame.mouse, math.sin, math.exp
        gust = self.gust(t)
        for i, xp in ((FRONT, 0.0), (REAR, 1.2)):  # crests roll front -> back
            s = 0.5 + 0.5 * sin(xp - 1.6 * t)
            w = gust * s * s * s
            g = self.MOUSE_GRASS
            m[i] = (g[0] + SHEEN[0] * w, g[1] + SHEEN[1] * w, g[2] + SHEEN[2] * w)
        m[SCROLL] = self._wheel_star(t)
        self._wheel_meteor(m, t, dt)
        c = self.cloud(t)
        k = 1.0 - self.cloud_shape(c)[0] * exp(-((c - 0.5) / 0.25) ** 2) if c < 1.0 else 1.0
        m[LOGO] = (DESK_MOON[0] * k, DESK_MOON[1] * k, DESK_MOON[2] * k)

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
        env = x = 0.0
        keeps = False
        if fly["flash"] is not None:
            a = fly["flash"] = fly["flash"] + dt
            length = self.train_len(fly["n"])
            if a >= length:
                fly["flash"] = None
            elif a > 0.0:
                env = self.train(a, fly["n"], window('mouse', dt))
                x = REAR - 2.6 * (a / length) ** 1.4
                keeps = self._last_pulse(a, fly["n"])
        held, fade, most = self.mouse_after, exp(-dt / self.AFTER_S), self.AFTER_LEVEL
        for i in range(4):
            w = env * exp(-(i - x) ** 2 / (2 * 0.55 ** 2)) if env > 0.0 else 0.0
            h = held[i] = max(w if keeps else 0.0, held[i] * fade)
            if h > 0.02 or w > 0.0:
                m[i] = toward(ember(m[i], h, most), FLY, w)

    # -- the headset stand: anims.Firefly's, under the new moon -----------------------
    def render_stand(self, frame, t, dt):
        """As anims.Firefly.render_stand: the band is grass combed by the
        wind, the logo the moon, the cloud's shadow crosses both, and two
        fireflies glide round the base. The moon is the new one, and each
        firefly's light stays behind it on the band (stand_after)."""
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
        st[st100.LOGO] = (DESK_MOON[0] * k, DESK_MOON[1] * k, DESK_MOON[2] * k)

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
        lit = [0.0] * st100.LED_COUNT                       # each LED's share of the flashes now
        kept = [0.0] * st100.LED_COUNT                      # and what of it stays behind
        n = len(st100.BAND)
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
            env = self.train(a, fly["n"], dt)
            if fly["high"]:                                 # up past the moon: it leaves nothing there
                lit[st100.LOGO] = max(lit[st100.LOGO], 0.9 * env)
                continue
            keeps = self._last_pulse(a, fly["n"])
            at = n * (fly["at"] + fly["dir"] * self.STAND_GLIDE * (a / length) ** 1.4)   # in LEDs round the band
            for i, led in enumerate(st100.BAND):
                d = (i - at) % n
                if d > n / 2:
                    d -= n
                d *= d
                w = min(1.0, env * (exp(-d / 0.4) + 0.3 * exp(-d / 3.5)))
                lit[led] = max(lit[led], w)
                if keeps:
                    kept[led] = max(kept[led], w)
        held, fade, most = self.stand_after, exp(-dt / self.AFTER_S), self.AFTER_LEVEL
        for led, w in enumerate(lit):
            h = held[led] = max(kept[led], held[led] * fade)
            if h > 0.02 or w > 0.0:
                st[led] = toward(ember(st[led], h, most), FLY, w)


SCENES['firefly'] = Firefly2

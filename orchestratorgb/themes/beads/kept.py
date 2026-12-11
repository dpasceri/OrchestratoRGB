"""The beads theme: the scene `beads` is Beads2, anims.Beads
reworked. anims.Beads itself is not changed: this class stands on it.

Beads2 is Beads with its own colours, drips and timing, made more liquid:
the standing fade pours (Pour), the exhaust's cyclone winds inward, the
aurora is drawn along the fade, a drop leaves a wet trail and a stain, and
the desk does not pass through grey. The dial rings, the deck keys and
the LCD screen are Beads's."""
import math

from .. import kb_looks
from ..anims import (CYCLONE_RPS, SCENES, THEME_STATIC, TWO_PI, Beads, Theme, hue_lerp, ring_comet,
                     smoothstep, toward)
from ...map.linkmap import FAN_INNER, FAN_LEDS, FAN_OUTER, FANS, R_OUTER, palette

# The fade as a table, 1024 entries to a palette position, from FADE_LO to
# 1.25 (held at its two ends): the pour looks a colour up for every LED every
# frame, and a table is a third of the cost of palette().
FADE_LO, FADE_N = -0.25, 1024
FADE = [palette(k / FADE_N + FADE_LO) for k in range(int(1.5 * FADE_N) + 1)]


def _held(crown, knee=0.02):
    """FADE with nothing further up the fade than `crown`: positions above it
    ease onto it over about `knee` instead of stopping dead, so an LED whose
    swell would carry it past the crown slows into it and holds."""
    out = []
    for k in range(len(FADE)):
        pos = k / FADE_N + FADE_LO
        out.append(palette(crown + knee * math.log1p(math.exp((pos - crown) / knee))))
    return out


def _pour_leds(chs, ranges, across, flow, wave, ripple, spread=None, inner_lag=0.0, back_lag=0.0,
               turn=0.0, tables=(), poles=None):
    """Per LED of fans chs what Pour needs: (index, its place in FADE, the
    swell's reach in FADE entries, its phase in radians, the ripple's reach and
    phase, on an outer ring, the table it reads). ranges gives each fan's
    stretch of the fade; it is laid across the fan along `across` ('x' or
    'y'), all of it, or only `spread` palette positions of it about its
    middle. The swell (reach in palette positions, or None for Theme's
    breathing swing, half the fan's stretch; length in case units) and the
    ripple travel along `flow`. The inner rings and a QX's back rings run a
    little behind (in turns of the swell): they sit deeper in the fan. tables
    gives a fan a table of its own in place of FADE. With poles, an LED within
    reach of an end of the fade is moved less, in proportion (poles x its
    distance from that end), so the teal crown and the pink foot stay put."""
    (reach, length), (amp2, length2) = wave, ripple
    tables = dict(tables)
    leds = []
    for ch in chs:
        t0, t1 = ranges[ch]
        full = (t1 - t0) / 2 if reach is None else reach
        if spread is not None:
            t0, t1 = (t0 + t1 - spread) / 2, (t0 + t1 + spread) / 2
        for led in FAN_LEDS[ch]:
            centre = FANS[ch][2 if across == 'x' else 3]
            f = ((led.x if across == 'x' else led.y) - centre + R_OUTER) / (2 * R_OUTER)
            at = t0 + (t1 - t0) * f
            amp, small = full, amp2
            if poles is not None:
                near = poles * min(at, 1.0 - at)
                amp, small = min(amp, near), min(amp2, near)
            s = led.x if flow == 'x' else led.y
            lag = turn + (inner_lag if not led.outer else 0.0)
            if FANS[ch][1] == 'qx' and (12 <= led.idx < 24 or led.idx >= 30):
                lag += back_lag
            leds.append((led.i, (at - FADE_LO) * FADE_N, amp * FADE_N, TWO_PI * (s / length + lag),
                         small * FADE_N, TWO_PI * (s / length2 + 1.7 * lag), led.outer, tables.get(ch, FADE)))
    return leds


def _glints(chs, period, length, at, width, turn=0.0):
    """Per fan of chs for Pour's glints: (the swell's period, its phase at the
    top of the fan `at` rad on, [(index, weight)] for the LEDs at the top of
    its rim, `width` rad wide). length is the swell's, in case units, and turn
    its head start, in turns (as in _pour_leds)."""
    out = []
    for ch in chs:
        leds = []
        for led in FAN_OUTER[ch]:
            d = abs((led.angle + math.pi) % TWO_PI - math.pi)   # rad from the top of the rim
            if d < 2.5 * width:
                leds.append((led.i, math.exp(-d * d / (2 * width * width))))
        out.append((period, TWO_PI * ((FANS[ch][3] - R_OUTER) / length + turn) + at, leds))
    return out


class Pour:
    """The standing fade, poured: the same colours on the same fans (each fan
    keeps its stretch of the fade, Theme's), but never still. A slow swell
    travels down each column, and front to rear along the cold row and the
    floor, and drags the colour above a little way down with it, fast at its
    front and slow behind, like syrup; a second, smaller ripple of another
    length and pace keeps it from ever repeating. Every colour is a pure
    function of the LED's place and t, so it cannot pop.

    In Theme the front column and the floor are one flat colour a fan, breathing
    between the two ends of its stretch every 6 s. Here each is a fade of its
    own from top to bottom (front to rear on the floor), and the breath is
    the swell: it keeps the 6 s and all of the swing, but reaches the top of
    a fan first and the fan below 1.7 s later; as its slow back leaves, the
    fan settles almost flat for a moment before the next front. The side
    column and the cold row keep Theme's fade on their rims, with a small
    swell under the drips and the aurora that leaves the two ends of the
    fade where they are (the teal crown stays teal, the pink foot pink);
    their blade discs, one flat colour each in Theme, fade a little from top
    to bottom inside it.

    As the swell comes into a front fan the top of its rim glints: the light
    catching the syrup as it moves. It stays where it is and is gone again in
    a second (a gloss that travelled down the rim read as two pale dots). The
    side column's crown fan glints the same way with its own swell; the two
    fans under it have the drop's splash at the top of their rims instead.

    GROUPS: (the swell's period, the ripple's, the LEDs)."""
    SKEW = 0.5                      # the swell's front is this much steeper than its back (under 1)
    # in Theme the crown fan is never greener than the top of its stretch, an aqua
    # (the teal above it is the side column's): its swell holds there
    FRONT = _pour_leds((14, 16, 17), Theme.LX_SHIFT, 'y', 'y', (None, 1.10), (0.025, 0.47), spread=0.16,
                       inner_lag=0.07, tables={14: _held(Theme.LX_SHIFT[14][0])})
    SIDE = _pour_leds((15, 18, 13), Theme.QX_RANGE, 'y', 'y', (0.07, 1.10), (0.02, 0.55),
                      inner_lag=0.07, back_lag=0.035, turn=0.37, poles=0.7)
    COLD = _pour_leds((2, 4, 6), Theme.QX_RANGE, 'y', 'x', (0.05, 0.80), (0.02, 0.45),
                      inner_lag=0.07, back_lag=0.035, poles=0.7)
    # the floor carries the front column's swell on: it reaches the front floor
    # fan as it leaves the bottom front one, and runs on toward the rear
    FLOOR = _pour_leds((5, 3), Theme.LX_SHIFT, 'x', 'x', (None, 1.10), (0.025, 0.50), spread=0.08,
                       inner_lag=0.07, turn=0.73)
    PERIODS = {'front': (6.0, 10.3), 'side': (7.3, 11.9), 'cold': (8.9, 13.1), 'floor': (6.0, 9.1)}
    GROUPS = (PERIODS['front'] + (FRONT,), PERIODS['side'] + (SIDE,), PERIODS['floor'] + (FLOOR,))
    GLINT = 0.24                    # toward white at its fullest (never over 0.3)
    GLINT_AT = 0.5                  # rad into the swell at the top of the fan
    GLINT_CUT = 0.80                # cos of half its length in the swell's turn: 0.6 s each way in 6
    GLINT_WIDTH = 0.42              # rad round the rim from the top: the two top LEDs, a little of the next
    GLINTS = (_glints((14, 16, 17), PERIODS['front'][0], 1.10, GLINT_AT, GLINT_WIDTH)
              + _glints((15,), PERIODS['side'][0], 1.10, GLINT_AT, GLINT_WIDTH, turn=0.37))

    def render(self, frame, t, cold=True):
        """The fans' fade at t. cold False leaves the cold row to the scene
        (Beads2._silk draws its fade and the ribbon in one go)."""
        buf, sin, skew = frame.buf, math.sin, self.SKEW
        buf[:] = THEME_STATIC
        groups = self.GROUPS + ((self.PERIODS['cold'] + (self.COLD,),) if cold else ())
        for period, period2, leds in groups:
            a, a2 = TWO_PI * t / period, TWO_PI * t / period2
            for i, at, amp, phase, amp2, phase2, _, fade in leds:
                th = a - phase
                buf[i] = fade[int(at - amp * sin(th + skew * sin(th)) - amp2 * sin(a2 - phase2))]
        cut = self.GLINT_CUT
        for period, phase, leds in self.GLINTS:
            c = math.cos(TWO_PI * t / period - phase)
            if c > cut:
                c = (c - cut) / (1.0 - cut)
                c *= c * self.GLINT
                for i, w in leds:
                    r, g, b = buf[i]
                    w *= c
                    buf[i] = (r + (255.0 - r) * w, g + (255.0 - g) * w, b + (255.0 - b) * w)


def candy_guard(lights, held, floor, lift, ease):
    """Put the colour back into desk lights that a mix has thinned. A bead's
    colour arrives on a light, and leaves it, as a straight mix with the
    light's own; between two colours far apart in the fade (teal on the pink
    end, pink on the cyan end) the middle of that mix is a dim grey-lavender.
    Its hue is still the fade's between the two, so a light under `floor`
    saturation gets its channels pushed apart about the strongest one, up to
    `floor`, and up to `lift` more level (to 255 at most) for what the mix
    dimmed. A gloss (a bead toward white) is above the floor and is left
    alone. Next to grey itself there is no hue to keep, so under 0.15 the
    push fades out.

    held[i] is how far light i is being pushed (a share of floor); it follows
    what the light needs by `ease` a frame (1 - exp(-dt / s)). A bead that
    lands crosses the thin stretch in two or three frames, and pushed in full
    those frames step three times as hard; eased, a landing is left almost as
    it was and a slow soak, which is where the grey showed, gets it all."""
    for i, (r, g, b) in enumerate(lights):
        hi = r if r > g else g
        if b > hi:
            hi = b
        lo = r if r < g else g
        if b < lo:
            lo = b
        s = (hi - lo) / hi if hi > 0.0 else 1.0
        need = 0.0
        if s < floor:
            need = ((floor if s >= 0.15 else floor * s / 0.15) - s) / floor
            if need < 0.0:
                need = 0.0
        push = held[i] = held[i] + (need - held[i]) * ease
        if push > need:
            push = need
        if push <= 0.001:
            continue
        q = 1.0 + push * floor / s
        k = 1.0 + lift * push
        if hi * k > 255.0:                          # a desk light stays at 255 or below
            k = 255.0 / hi if hi < 255.0 else 1.0
        lights[i] = ((hi - (hi - r) * q) * k, (hi - (hi - g) * q) * k, (hi - (hi - b) * q) * k)


class _Ring:
    """A painter that keeps to one of a QX fan's two outer rings, the front
    one or the back one (ring_comet paints both)."""

    def __init__(self, painter, back):
        self.painter, self.back = painter, back

    def paint(self, frame, led, w, color, gain=1.0, occlude=1.0):
        if (led.idx >= 12) == self.back:
            self.painter.paint(frame, led, w, color, gain=gain, occlude=occlude)


# the cold row for Beads2._silk: Pour.COLD's numbers and the ribbon's, per LED
SILK_K = 11.0                 # the shimmer: rad per case unit along the row
SILK_LEDS = [(i, at, amp, phase, amp2, phase2, 9.0 * led.x, 15.0 * led.x, led.y,
              1.0 if led.outer else 1.35, SILK_K * led.x)
             for (i, at, amp, phase, amp2, phase2, _, _), led
             in zip(Pour.COLD, (l for ch in (2, 4, 6) for l in FAN_LEDS[ch]))]


class Beads2(Beads):
    """Beads, more liquid and with more depth. Every colour, the drip machine,
    the cradle, the gust and all the timing are Beads's own: its overlay runs
    as it is, and each part here is let in round it and has its switch.

    POUR: the fade is poured instead of standing still (Pour).
    VORTEX: the exhaust's cyclone has depth: its back ring runs a little
    behind the front one and the blade disc turns behind both, so the wheel
    winds inward like a whirlpool instead of sitting on a flat blue disc.
    SILK: the aurora's ribbon is drawn along the fade instead of added on top
    of it, so it is electric at its middle and falls away through royal blue
    and violet to the pink under it, never through lavender; it shimmers
    along its length and has a thin bright spine.
    WAKE: the twin rivulets leave a wet trail round the rim that soaks in.
    STAIN: the drop's colour blooms in the blade disc it lands on and
    dissolves back along the fade, like ink in water.
    BEAD_GLOSS: the bead is glossy all the way through its swell.
    DESK_CANDY: the mouse, the stand and the pad do not pass through grey
    where a bead's colour crosses theirs.

    Set one False and that part is gone; all False is Beads, light for light.
    Nothing here draws from a random stream."""

    POUR = True
    VORTEX = True
    SILK = True
    WAKE = True
    STAIN = True
    BEAD_GLOSS = True
    DESK_CANDY = True

    def __init__(self):
        super().__init__()
        self.pour = Pour()
        self.gust_front, self.gust_back = _Ring(self.candy, False), _Ring(self.candy, True)
        self.wakes = []                     # [fan, color, age, how far round the rivulets go]
        self.stains = []                    # [fan, color, age]
        # how far candy_guard is pushing each desk light (DESK_CANDY)
        self.guard = {'mouse': [0.0] * 4, 'stand': [0.0] * 9, 'pad': [0.0] * 3}
        # each outer LED of the two side fans a drop lands on, with its
        # distance from the top as a share of half the rim
        self.wake_leds = {ch: [(led, abs((led.angle + math.pi) % TWO_PI - math.pi) / math.pi)
                               for led in FAN_OUTER[ch]] for ch in (18, 13)}

    def render(self, frame, t, dt):
        if self.POUR:
            self.pour.render(frame, t, cold=not self.SILK)
        else:
            self.base.render(frame, t, dt)
        self.overlay(frame, t, dt)
        self.twinkles.render(frame, dt)

    def overlay(self, frame, t, dt):
        """Beads.overlay between what goes under the drops and what goes over
        the exhaust. The stains and the wet trails lie under the drop that
        made them, so they are painted first; nothing else in the overlay
        touches the two fans they are on before the drops do. A drop that
        lands or starts its run in this frame is seen by its change of phase,
        and its stain or trail starts from nothing on the next frame. The
        cyclone and the gust are the only things on the exhaust, so the
        vortex repaints that fan after them, and the gust goes over it."""
        if self.stains:
            self._stains(frame, dt)
        if self.wakes:
            self._wakes(frame, dt)
        was = [(d, d["phase"]) for d in self.drops]
        super().overlay(frame, t, dt)
        for d, phase in was:
            now = d["phase"]
            if now == phase:
                continue
            ch = d["chain"][d["i"]]
            if now == "splash" and self.STAIN:
                self.stains.append([ch, d["color"], 0.0])
            elif phase == "splash" and self.WAKE:           # run: all the way round; run_out: 0.8 of it
                self.wakes.append([ch, d["color"], 0.0, 1.0 if now == "run" else 0.8])
        if self.VORTEX:
            self._vortex(frame, t)
            if self.GUST:
                self._wound_gust(frame, t, dt)

    # -- the desk: no grey between a bead and the light it lands on (DESK_CANDY) --
    # The mouse, the stand and the pad are Beads's, every bead where and when
    # Beads has it. Only the thin moments are filled in (candy_guard): in Beads
    # the mouse's back as a teal bead soaks into its pink is grey for a third of a
    # second, and so are the stand's band under a rivulet's edge and the pad's
    # logo under a teal ring. The dial rings and the deck keys are untouched
    # (a press's glint on a ring is whiter than the floor on purpose).
    CANDY_SAT = 0.58              # the least saturation a light is left with (the whitest gloss is 0.60)
    CANDY_LIFT = 0.35             # level given back at grey's edge, as a share
    CANDY_EASE = 0.06             # s for the push to come in: a landing bead is through in 0.03

    def _guard(self, name, lights, dt):
        if self.DESK_CANDY:
            candy_guard(lights, self.guard[name], self.CANDY_SAT, self.CANDY_LIFT,
                        1.0 - math.exp(-dt / self.CANDY_EASE) if dt > 0.0 else 0.0)

    def render_kb(self, frame, t, dt):
        """The keyboard: drops gather on the bar and fall (kb_looks.beads)."""
        kb_looks.beads(self, frame, t, dt)

    def render_mouse(self, frame, t, dt):
        super().render_mouse(frame, t, dt)
        self._guard('mouse', frame.mouse, dt)

    def render_stand(self, frame, t, dt):
        super().render_stand(frame, t, dt)
        self._guard('stand', frame.stand, dt)

    def render_pad(self, frame, t, dt):
        super().render_pad(frame, t, dt)
        self._guard('pad', frame.pad, dt)

    # -- rear exhaust: the cyclone wound inward (VORTEX) -------------------------
    # cyclone()'s wheel on the front ring as it is. The back ring shows the
    # same wheel VORTEX_BACK rad behind, and the blade disc (the inner rings)
    # a calmer one further behind still, in the middle of the fade, so the
    # crest reads as the lip of a funnel with its arms trailing in to the hub.
    VORTEX_BACK = 0.45            # rad the back ring runs behind the front
    VORTEX_EYE = 1.35             # rad the blade disc runs behind
    VORTEX_FADE = (0.22, 0.80)    # the disc's stretch of the fade: under the crest, opposite it

    def _vortex(self, frame, t):
        head = (t * CYCLONE_RPS * TWO_PI) % TWO_PI
        buf, cos, pi = frame.buf, math.cos, math.pi
        back = self.VORTEX_BACK
        for led in FAN_OUTER[1]:                    # cyclone()'s paint, from the fan's own fade again
            rel = (led.angle - head + (back if led.idx >= 12 else 0.0)) % TWO_PI
            tt = 1.0 - abs(rel / pi - 1.0)
            buf[led.i] = THEME_STATIC[led.i]
            self.paint(frame, led, 1.0, palette(tt), gain=0.95 + 0.45 * cos(rel), occlude=0.85)
        lo, hi = self.VORTEX_FADE
        for led in FAN_INNER[1]:
            rel = (led.angle - head + self.VORTEX_EYE + (back if led.idx >= 30 else 0.0)) % TWO_PI
            r, g, b = palette(lo + (hi - lo) * (1.0 - abs(rel / pi - 1.0)))
            k = 0.98 + 0.14 * cos(rel)                  # 0.84 at its far side: in Beads the disc is full royal
            buf[led.i] = (r * k, g * k, b * k)

    # The gust's bead is wound with the wheel: on the back ring it runs
    # VORTEX_BACK behind too, so it leaves that ring's crest and melts back
    # into it as it does on the front one. It has to go over the vortex, so
    # Beads.overlay's own call paints nothing and overlay() paints it after.
    def _gust(self, frame, t, dt):
        if not self.VORTEX:
            super()._gust(frame, t, dt)

    def _wound_gust(self, frame, t, dt):
        """Beads._gust, a ring at a time."""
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
        head = t * CYCLONE_RPS * TWO_PI + TWO_PI * smoothstep(q)
        lo, hi = self.GUST_TAIL
        for ring, lag in ((self.gust_front, 0.0), (self.gust_back, self.VORTEX_BACK)):
            ring_comet(ring, frame, 1, head - lag, self.GUST_BEAD,
                       gain=self.GUST_GAIN, width=self.GUST_WIDTH, tail=lo + (hi - lo) * ahead / 1.5,
                       speed=TWO_PI * (CYCLONE_RPS + ahead / self.GUST_T), dt=dt, occlude=1.0,
                       wmul=smoothstep(q / 0.12) * smoothstep((1.0 - q) / 0.2))

    # -- cold-intake row: the aurora along the fade (SILK) ------------------------
    # _aurora's ribbon, on the same line and as thick, but mixed along the
    # fade instead of added to it: each LED's place in the fade is pulled
    # toward the ribbon's cold end by the ribbon's weight there. Azure added to
    # the pink under it gave periwinkle with lavender edges; pulled along the
    # fade, the ribbon is pure azure at its middle and its edges run through
    # royal blue and violet into the pink, every colour of the fade in one
    # cross-section and all of them saturated. The violet under-fold is a
    # second, weaker pull beside it. The ribbon's own colour runs along its
    # length between its azure and the fade's electric cyan (a slow wave going
    # the other way to the ribbon's; no further up the fade, where the teal
    # stop makes every small move a big step), and its very middle is a little
    # glossy, more where it is cyan: a neon tube's bright spine. Still a pure
    # function of (x, y, t). Draws the row's fade (Pour.COLD) too, so with
    # POUR off it still pours here.
    SILK_MAIN = 0.16              # the ribbon's place in the fade (Beads's aur_main), an azure
    SILK_CYAN = 0.06              # how far up the fade the shimmer takes it: to the electric cyan stop
    SILK_W = 1.7                  # rad/s, toward the front
    SILK_FULL = 1.6               # the ribbon is all its own colour from this share of its weight (1 / 1.6)
    SILK_ECHO = (0.55, 0.6)       # the under-fold: its place in the fade, its pull
    SILK_SPINE = (0.10, 0.12)     # toward white along its middle: always, and more where it is cyan

    def _aurora(self, frame, t):
        if self.SILK:
            self._silk(frame, t)
        else:
            super()._aurora(frame, t)

    def _silk(self, frame, t):
        buf, sin, exp, fade, skew = frame.buf, math.sin, math.exp, FADE, Pour.SKEW
        period, period2 = Pour.PERIODS['cold']
        a, a2 = TWO_PI * t / period, TWO_PI * t / period2
        wx, wy, ws = 0.9 * t, 0.6 * t, self.SILK_W * t          # _aurora's ribbon; the shimmer
        y0, d_main, d_echo = self.AUR_Y, 2 * self.AUR_SIG ** 2, 2 * 0.02 ** 2
        main, cyan = (self.SILK_MAIN - FADE_LO) * FADE_N, self.SILK_CYAN * FADE_N
        echo, echo_pull = (self.SILK_ECHO[0] - FADE_LO) * FADE_N, self.SILK_ECHO[1]
        full, (spine, spine_cyan) = self.SILK_FULL, self.SILK_SPINE
        for i, at, amp, phase, amp2, phase2, x9, x15, y, body, xs in SILK_LEDS:
            th = a - phase
            pos = at - amp * sin(th + skew * sin(th)) - amp2 * sin(a2 - phase2)
            d = y - (y0 + 0.045 * sin(x9 - wx) + 0.025 * sin(x15 + wy))
            w = exp(-(d + 0.035) ** 2 / d_echo)
            if w > 0.004:
                pos += (echo - pos) * echo_pull * w
            w = exp(-d * d / d_main) * body
            if w > 0.004:
                m = 0.5 + 0.5 * sin(xs + ws)
                m *= m
                pull = w * full
                pos += (main - cyan * m - pos) * (pull if pull < 1.0 else 1.0)
                if w > 0.7:
                    g = (w - 0.7) / 0.3 if w < 1.0 else 1.0
                    g *= g * (spine + spine_cyan * m)
                    r, gr, b = fade[int(pos)]
                    buf[i] = (r + (255.0 - r) * g, gr + (255.0 - gr) * g, b + (255.0 - b) * g)
                    continue
            buf[i] = fade[int(pos)]

    # -- cold-intake row: the pink drop on the new ribbon (SILK) -------------------
    # Beads._surges, but the drop mixes into the row by hue (Candy) instead of
    # being added to it: pink added to the ribbon's azure is near white, and
    # SILK's ribbon is purer azure. Mixed by hue the drop is glossy pink at
    # its middle and violet then blue at its edge, where it parts the ribbon.
    SURGE_CANDY = 0.25            # its gloss, toward white (the ribbon's spine is 0.22 at most)

    def _surges(self, frame, t, dt):
        if not self.SILK:
            return super()._surges(frame, t, dt)
        sin, exp = math.sin, math.exp
        wx, wy = 0.9 * t, 0.6 * t
        y0, d_main = self.AUR_Y, 2 * self.SURGE_THICK ** 2
        spread = math.hypot(self.SURGE_SIG, 0.29 * self.SURGE_V * dt)
        peak, s2 = self.SURGE_SIG / spread, 2 * spread * spread
        keep = []
        for sg in self.surges:
            sg[0] += dt
            age, drop = sg
            if age >= self.SURGE_LIFE:
                continue
            keep.append(sg)
            color = hue_lerp(drop, self.MOUSE_BEADS[1], self.SURGE_PINK * smoothstep(age / self.SURGE_TURN))
            color = toward(color, (255.0, 255.0, 255.0), self.SURGE_CANDY)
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
                self.candy.paint(frame, led, w * along * env, color)
        self.surges = keep

    # -- side column: the rivulets' wet trail (WAKE) ------------------------------
    # Each rim LED the twin rivulets have run past keeps a film of the drop's
    # colour that soaks away in WAKE_T, so they draw two closing arcs down the
    # fan instead of two dots. A wake is its own object: it outlives the run
    # into the next bead's swell, so nothing is cut off at the hand-over.
    WAKE_T = 0.30                 # s
    WAKE_LEVEL = 0.55

    def _wakes(self, frame, dt):
        keep, exp, acos, run = [], math.exp, math.acos, self.RUN_T
        for wk in self.wakes:
            wk[2] += dt
            ch, color, age, reach = wk
            if age >= run + 5.0 * self.WAKE_T:
                continue
            keep.append(wk)
            for led, d in self.wake_leds[ch]:
                if d >= reach:
                    continue
                since = age - run * acos(1.0 - 2.0 * d / reach) / math.pi
                if since > 0.0:
                    self.paint(frame, led, self.WAKE_LEVEL * smoothstep(since / 0.08) * exp(-since / self.WAKE_T),
                               color, gain=1.2, occlude=0.6)
        self.wakes = keep

    # -- side column: the drop blooms in the disc (STAIN) -------------------------
    # The blade disc the drop lands on takes its colour as it was at the
    # impact and lets it go over STAIN_T, mixed by hue along the fade (Candy),
    # so azure in the violet disc dissolves through blue, never through grey.
    STAIN_T = 2.2                 # s
    STAIN_RISE = 0.22             # s
    STAIN_LEVEL = 0.6

    def _stains(self, frame, dt):
        keep = []
        for st in self.stains:
            st[2] += dt
            ch, color, age = st
            if age >= self.STAIN_T:
                continue
            keep.append(st)
            if age < self.STAIN_RISE:
                w = smoothstep(age / self.STAIN_RISE)
            else:
                w = (1.0 - (age - self.STAIN_RISE) / (self.STAIN_T - self.STAIN_RISE)) ** 1.6
            for led in FAN_INNER[ch]:
                self.candy.paint(frame, led, self.STAIN_LEVEL * w, color)
        self.stains = keep

    # -- side column: a glossy bead (BEAD_GLOSS) -----------------------------------
    # Beads's bead is its plain colour until it glints at the snap. Here it
    # takes a gloss as it swells, so it reads as a wet bead on the rim from
    # the start, and the snap's glint grows out of that gloss to the same
    # CANDY_GLINT, so what the fall takes over is unchanged.
    BEAD_GLOSS_LEVEL = 0.14       # toward white once it has swollen

    def _candy_form(self, p, age, color):
        quiver, bead = super()._candy_form(p, age, color)
        if self.BEAD_GLOSS:
            gloss = self.BEAD_GLOSS_LEVEL * smoothstep(p)
            if p > 0.86:
                gloss += (self.CANDY_GLINT - gloss) * smoothstep((p - 0.86) / 0.14)
            bead = toward(color, (255.0, 255.0, 255.0), gloss)
        return quiver, bead


SCENES['beads'] = Beads2

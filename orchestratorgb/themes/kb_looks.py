"""The keyboard's own picture in each theme: what `render_kb` paints.

The canvas is small and odd, so every look is drawn from where the lights
are, not from a picture scaled down:

- 87 keys, black caps with the light coming through the legends. They are a
  loose grid of glowing marks, about 15 across and 6 deep: wide slow fields
  read as colour, one key standing out reads at once, and anything finer than
  a key does not exist.
- The bar along the top edge: seven lights that melt into each other, the
  CORSAIR logo in the middle one. It cannot show a point, only a soft
  stretch of light about a seventh of the keyboard wide, and it moves
  smoothly when the light is handed from one block to the next.

Rules every look keeps (AGENTS.md):
nothing reacts to sound or to what is typed (the app cannot see keys and
must not); a look is worked out from the time handed in and its scene's
state, never added up from one call to the next, so it can be drawn
whenever it is asked; a thing that appears slides in or swells, it never
switches on; light is laid over what is under it instead of piling up to
white; and the legends stay readable, so no key is ever left fully dark.

Not every look shows the same keyboard on two engines. For the new looks'
keyboards (drawn from the show time: themes/ember/look.py hands `ember` the show
time, themes/beads/look.py and themes/firefly/look.py draw their own with the pieces here),
everything is a function of the time handed in, so two engines show the same
picture. The kept beads' is a function of the time too, but the engine hands
it its own time since it started, so two engines show it out of step by
the gap between their starts. The kept ember's and firefly's are not: there
`ember` reads the roar the scene rolled its dice for, and `firefly` the
scene's clouds, shooting stars and flashes, and a kept scene rolls its dice
at each start, so two engines would show two keyboards
(tests/test_prop_looks.py). One engine draws the one keyboard,
so nothing shows it; a look written for a master and its slaves must not lean
on a kept scene's state.

Positions are in key widths: x from the left edge of Esc to the right edge
of Pause (0 to KB_WIDTH), y from the top of the F row down to the bottom of
the space bar's row (0 to KB_HEIGHT). The bar sits at y = BAR_Y."""
import math
from bisect import bisect_left, bisect_right

from ..devices import galleon
from .anims import (EMBER_ROAR_AT, EMBER_ROAR_MPS, FIREFLY_METEOR, flash, hashf, hue_lerp,
                    smoothstep, spark_color, toward)
from ..map.linkmap import palette as candy

W, H = galleon.KB_WIDTH, galleon.KB_HEIGHT
BAR_Y = -0.9                    # the bar's place above the F row, in key widths
KEY_M = 0.01905                 # a key width in metres
KEYS = tuple(sorted((galleon.KEY_INDEX[name], x, y) for name, (x, y) in galleon.KEY_POS.items()
                    if name in galleon.KEY_INDEX))
BAR_PITCH = W / len(galleon.BAR_SLOTS)
BAR = tuple((slot, BAR_PITCH * (i + 0.5)) for i, slot in enumerate(galleon.BAR_SLOTS))
LOGO = galleon.BAR_SLOTS[len(galleon.BAR_SLOTS) // 2]
TAU = 2 * math.pi
# the keys row by row, each row left to right: (y, its x's, its slots)
ROWS = tuple((y, tuple(x for x, _ in row), tuple(slot for _, slot in row))
             for y, row in sorted((y, sorted((x, slot) for slot, x, yy in KEYS if yy == y))
                                  for y in {y for _, _, y in KEYS}))
# a long key has one light in its middle that stands for all of it: how far
# past a normal key each cap reaches either side, row by row as ROWS
_WIDE = {galleon.KEY_INDEX[name]: (width - 1.0) / 2.0 for _, row in galleon._ROWS
         for name, width in row if name in galleon.KEY_INDEX}
_CAPS = tuple((tuple(_WIDE[slot] for slot in slots), max(_WIDE[slot] for slot in slots))
              for _, _, slots in ROWS)


def lay(kb, slot, colour, cover):
    """Lay light over one slot: what is under it is dimmed by how much it is
    covered, so two lights on one key never add up to white."""
    if cover > 1.0:
        cover = 1.0
    c = kb[slot]
    q = 1.0 - cover
    kb[slot] = (c[0] * q + colour[0] * cover, c[1] * q + colour[1] * cover, c[2] * q + colour[2] * cover)


def spot(kb, x0, y0, colour, gain=1.0, wide=0.75, tall=0.75, blend=lay, caps=False):
    """A soft round light on the keys, centred on (x0, y0), `wide` by `tall`
    key widths to where it has fallen to 60 %. Off the keys' edge it simply
    is not there, so a thing can slide on and off the board. blend is how
    it meets what is under it (lay, or tint for colours far apart). With
    caps, a long key counts from its whole cap, not from its one light: a
    thing anywhere over the space bar lights the space bar."""
    if gain <= 0.004:
        return
    ix, iy = 0.5 / (wide * wide), 0.5 / (tall * tall)
    lo, hi = x0 - 3.04 * wide, x0 + 3.04 * wide
    exp = math.exp
    for (y, xs, slots), (past, most) in zip(ROWS, _CAPS):
        wy = (y - y0) * (y - y0) * iy
        if wy < 4.6:
            if caps:
                for i in range(bisect_left(xs, lo - most), bisect_right(xs, hi + most)):
                    dx = abs(xs[i] - x0) - past[i]
                    w = dx * dx * ix + wy if dx > 0.0 else wy
                    if w < 4.6:
                        blend(kb, slots[i], colour, gain * exp(-w))
            else:
                for i in range(bisect_left(xs, lo), bisect_right(xs, hi)):
                    w = (xs[i] - x0) * (xs[i] - x0) * ix + wy
                    if w < 4.6:
                        blend(kb, slots[i], colour, gain * exp(-w))


def bar_spot(kb, x0, colour, gain=1.0, wide=1.0, blend=lay):
    """A stretch of light on the bar centred on x0, `wide` blocks to where it
    has fallen to 60 %. Narrower than a block cannot be shown."""
    if gain <= 0.004:
        return
    i2 = 0.5 / (wide * BAR_PITCH) ** 2
    for slot, x in BAR:
        w = (x - x0) * (x - x0) * i2
        if w < 4.6:
            blend(kb, slot, colour, gain * math.exp(-w))


_NEAREST = {}


def key_near(x, y):
    """The middle of the key nearest (x, y), to the half key: a point of
    light belongs on a key, not in the gaps between the blocks of keys."""
    cell = (int(x * 2.0 + 0.5), int(y * 2.0 + 0.5))
    at = _NEAREST.get(cell)
    if at is None:
        cx, cy = cell[0] / 2.0, cell[1] / 2.0
        _, at = _NEAREST[cell] = min(((kx - cx) ** 2 + (ky - cy) ** 2, (kx, ky)) for _, kx, ky in KEYS)
    else:
        at = at[1]
    return at


def tint(kb, slot, colour, cover):
    """As lay, round the colour wheel: for a bead over a colour far from its
    own, which a straight mix would turn grey on the way."""
    if cover > 0.02:
        kb[slot] = hue_lerp(kb[slot], colour, cover)


# ---------------------------------------------------------------------------
# ember: the coals raked out across the desk
# ---------------------------------------------------------------------------
# Every key is a lump of coal on its own slow clock, as the lumps of the
# case's coal bed are. The bed is banked and dull at the back (the F row) and
# hot toward the hand. The bellows' breath crosses it from the case's side,
# a coal pops gold now and then, and from most pops a spark lifts off and
# flies up the board. The bar is the back log: banked red, a glow creeping
# along it, catching for a moment where a spark lands. The logo is the knot
# in it that never quite goes out.
_EMBER = tuple(spark_color(i / 200.0) for i in range(281))      # heat 0 .. 1.4
EMBER_BED = (0.15, 0.50)        # a coal's heat at rest: back row, front row
EMBER_DRIFT = ((0.085, 5.2, 12.0), (0.055, 3.3, -17.0))   # the glow crossing the bed: heat, s, keys per wave
EMBER_LUMP = 0.065              # a lump's own breathing, on its 4.5 to 14 s clock
EMBER_AIR = 0.27                # what the bellows adds, full breath
EMBER_AIR_S = KEY_M / 0.35      # s per key: the breath crosses the bed at the case's 0.35 m/s
EMBER_ROAR = 0.30               # what a roar adds, up to the theme's cap
EMBER_ROAR_S = KEY_M / EMBER_ROAR_MPS
# pops: (s from one to the next on this lane), four lanes that never fall in step
EMBER_POPS = (2.3, 2.9, 3.7, 4.3)
EMBER_POP = (0.18, 1.35, 0.50)  # s it flares over, s in all, heat it adds
EMBER_GOLD = 1.0                # the most a coal shows: gold; only a spark is hotter
EMBER_POP_NEAR = 0.16           # of that, to the coals touching it
EMBER_SPARK_FROM = 3            # the first this many lanes throw a spark from each pop
EMBER_BAR = (0.20, 0.10, 9.5)   # the log at rest, the glow creeping along it, s per pass
EMBER_BAR_AIR, EMBER_BAR_CAP = 0.24, 0.62       # the breath on the log; it stays red-orange, never gold
EMBER_KNOT = 0.44               # the logo's heat at rest
EMBER_CATCH = (0.34, 1.1)       # heat a landed spark leaves on the log, s it lasts
EMBER_SPARK_LIFE = (0.75, 0.6)  # s a spark lives: least, and up to this much more
EMBER_SPAN = 0.6 * EMBER_POP[0] + sum(EMBER_SPARK_LIFE) + EMBER_CATCH[1]    # s from a pop to the last of it

_COALS = tuple((slot, x, y, int(x + 0.5),
                TAU / (4.5 + 9.5 * hashf(slot, 1)), TAU * hashf(slot, 2),
                TAU / (4.5 + 9.5 * hashf(slot, 3)), TAU * hashf(slot, 4))
               for slot, x, y in KEYS)
_COAL_AT = {slot: i for i, (slot, *_) in enumerate(_COALS)}
# where pops happen: every coal, the front rows more often (they are the hot ones)
_POP_KEYS = tuple(i for i, (_, _, y, *_) in enumerate(_COALS) for _ in range(1 + int(y / 2.2)))
_NEAR = tuple(tuple(j for j, (_, x2, y2, *_) in enumerate(_COALS)
                    if j != i and (x2 - x) ** 2 + (y2 - y) ** 2 < 1.6)
              for i, (_, x, y, *_) in enumerate(_COALS))
_COLS = int(W) + 2


def ember(scene, frame, t, dt):
    kb, sin = frame.kb, math.sin
    bellows, roar_at, cap = scene.bellows, scene.roar_at, scene.ROAR_CAP
    at = EMBER_ROAR_AT['keys']
    # what reaches each column of keys now: the breath and the roar come from
    # the case's side, the right, and take their time to the far end
    air = [bellows(t - (W - c) * EMBER_AIR_S) for c in range(_COLS)]
    roar = [roar_at(t, at + (W - c) * EMBER_ROAR_S) for c in range(_COLS)]
    (a1, s1, k1), (a2, s2, k2) = EMBER_DRIFT
    drift = [a1 * sin(TAU * (t / s1 - c / k1)) + a2 * sin(TAU * (t / s2 - c / k2)) for c in range(_COLS)]
    low, high = EMBER_BED
    heat = [low + (high - low) * y / H + drift[c] + EMBER_LUMP * (sin(r1 * t + q1) + 0.7 * sin(r2 * t + q2))
            + EMBER_AIR * air[c] for _, _, y, c, r1, q1, r2, q2 in _COALS]

    rise, length, most = EMBER_POP
    sparks = []
    for lane, period in enumerate(EMBER_POPS):
        u = t / period + 0.37 * lane
        turn = math.floor(u)
        for n in (turn - 1, turn):          # a pop's spark outlives its turn: the one before may still fly
            age = (u - n) * period - hashf(n, 10 + lane) * (period - length)
            if age <= 0.0 or age > EMBER_SPAN:
                continue
            i = _POP_KEYS[int(hashf(n, 20 + lane) * len(_POP_KEYS))]
            if age < length:
                w = most * flash(age, rise, length) * (0.75 + 0.25 * hashf(n, 30 + lane))
                heat[i] += w
                for j in _NEAR[i]:
                    heat[j] += EMBER_POP_NEAR * w
            if lane < EMBER_SPARK_FROM:
                sparks.append((n, lane, age - 0.6 * rise, i))

    for i, (slot, _, _, c, *_) in enumerate(_COALS):
        h = heat[i]
        x = h + EMBER_ROAR * roar[c]
        if x > cap:                         # a roar lifts a coal to the cap, never past it
            x = cap if h < cap else h if h < EMBER_GOLD else EMBER_GOLD
        kb[slot] = _EMBER[int(x * 200.0)] if x > 0.0 else _EMBER[0]

    # the back log
    rest, creep, lap = EMBER_BAR
    catch, held = EMBER_CATCH
    log = {}
    for slot, x in BAR:
        c = int(x + 0.5)
        h = (rest + creep * (0.5 + 0.5 * sin(TAU * (t / lap - x / W))) + EMBER_BAR_AIR * air[c]
             + EMBER_ROAR * roar[c])
        log[slot] = h if h < EMBER_BAR_CAP else EMBER_BAR_CAP
    log[LOGO] = min(0.80, EMBER_KNOT + 0.05 * sin(TAU * t / 6.1) + 0.26 * air[_COLS // 2] + 0.2 * roar[_COLS // 2])

    # sparks: off the coal that popped, up the board and out over the log
    for n, lane, age, i in sparks:
        life = EMBER_SPARK_LIFE[0] + EMBER_SPARK_LIFE[1] * hashf(n, 40 + lane)
        _, x0, y0, *_ = _COALS[i]
        reach = (y0 - BAR_Y) * (0.6 + 0.55 * hashf(n, 50 + lane))   # some die on the way, some clear the log
        lean = (hashf(n, 60 + lane) - 0.5) * 3.2
        if 0.0 < age < life:
            p = age / life
            q = 1.0 - (1.0 - p) ** 1.8      # quick off the coal, slowing as it climbs
            x = x0 + lean * q + 0.25 * sin(9.0 * age + n)
            y = y0 - reach * q
            glow = smoothstep(age / 0.12) * (1.0 - smoothstep((p - 0.55) / 0.45))
            spot(kb, x, y, _EMBER[int((1.28 - 0.55 * p) * 200.0)], 0.95 * glow, 0.5, 0.7)
        landed = age - life * (1.0 - (1.0 - min(1.0, (y0 + 0.2) / reach)) ** (1.0 / 1.8)) if reach > y0 + 0.2 else -1.0
        if 0.0 < landed < held:             # it reached the log: the log catches there for a moment
            w = catch * flash(landed, 0.12, held)
            xs = x0 + lean * min(1.0, (y0 + 0.2) / reach)
            for slot, x in BAR:
                d = (x - xs) / BAR_PITCH
                if -1.6 < d < 1.6:
                    log[slot] += w * math.exp(-1.2 * d * d)
    for slot, h in log.items():
        kb[slot] = _EMBER[int(min(h, 1.0) * 200.0)]


# ---------------------------------------------------------------------------
# beads: drops gather on the bar and fall
# ---------------------------------------------------------------------------
# The keys wear the theme's fade, teal at the back to pink at the hand,
# poured: slow swells carry it down the rows. The bar is the eave. On the
# desk's own drip clock a bead swells on it, quivers and lets go, runs down
# the keys, splashes on the front row and runs off both ways along it, in
# the bead's colour. Two beads to each of the desk's slots, half a slot
# apart, each somewhere new.
_CANDY = tuple(candy(i / 255.0) for i in range(256))
BEADS_LEVEL = 0.60              # the fade under the beads: kept down so a bead is the brightest thing
BEADS_BREATH = 0.07             # with the mouse's breath, every 6.5 s
BEADS_POUR = ((0.085, 7.3, 9.0), (0.045, 11.9, 6.0))    # the swells: of the fade, s, keys per wave
BEADS_SWAY = 0.03               # and a sway along the rows
# The fade starts at the bead's own teal, not at its green end. A bead is
# blended round the colour wheel (tint), the short way: from teal on, the
# short way to pink is through the fade's own blue and violet. From the green
# end pink is half the wheel away, and the short way flips to yellow and red
# (seen on the keyboard: F keys under a pink bead went yellow, orange, red and
# jumped to violet in one frame, 14 jumps over 100 in ten minutes).
BEADS_TOP = 0.06
BEADS_BAR = 0.085               # the eave's place on the fade: the bead's own teal
BEADS_LAGS = (0.9, 2.7)         # s behind the mouse's bead: the desk drips in turn, never all at once
BEADS_FALL = 0.52               # s from the bar to the front row (the theme's fall, for six rows)
BEADS_GRAVITY = 1.7             # how it gathers speed on the way down
BEADS_GLOSS, BEADS_GLINT = 0.12, 0.28   # a bead toward white: all along, and at most (as it lets go, as it splashes)
BEADS_RUN = 4.4                 # keys a rivulet runs along the front row
BEADS_STREAK = (0.42, 0.22)     # the wet it leaves down the keys: how much, s it lasts
_WHITE = (255.0, 255.0, 255.0)
_GOLDEN = 0.6180339887
_CANDY_TOP = int(255.0 * BEADS_TOP)


def beads(scene, frame, t, dt):
    kb, sin = frame.kb, math.sin
    level = BEADS_LEVEL * (1.0 - BEADS_BREATH + BEADS_BREATH * sin(TAU * t / 6.5))
    (a1, s1, k1), (a2, s2, k2) = BEADS_POUR
    sway = 0.6 * t
    for y, xs, slots in ROWS:
        pos = y / H - a1 * sin(TAU * (t / s1 - y / k1)) - a2 * sin(TAU * (t / s2 - y / k2) + 1.3)
        for x, slot in zip(xs, slots):
            i = int(255.0 * (pos + BEADS_SWAY * sin(sway + 0.45 * x)))
            r, g, b = _CANDY[_CANDY_TOP if i < _CANDY_TOP else 255 if i > 255 else i]
            kb[slot] = (r * level, g * level, b * level)
    crest = 0.5 + 0.5 * sin(TAU * (t / s1 - BAR_Y / k1))       # a swell setting out from the eave
    eave = level * (0.92 + 0.22 * crest * crest)
    for slot, x in BAR:
        r, g, b = _CANDY[int(255.0 * (BEADS_BAR + 0.025 * sin(sway + 0.45 * x)))]
        kb[slot] = (r * eave, g * eave, b * eave)

    # One bead's life. Each moment takes over exactly what the one before
    # left (its place, size, strength and gloss), so nothing steps between them.
    form, splash, run = scene.FORM_T, scene.SPLASH_T, scene.RUN_T
    fell = form + BEADS_FALL
    front = ROWS[-1][0]
    extra = BEADS_GLINT - BEADS_GLOSS
    for which, lag in enumerate(BEADS_LAGS):
        n, a = divmod(t - lag, scene.MOUSE_DRIP)
        n = int(n)
        bead = scene.MOUSE_BEADS[n % 2]
        x0 = 1.1 + (((2 * n + which) * _GOLDEN) % 1.0) * (W - 2.2)     # each well away from the last
        if a < form:                        # swells on the eave, quivers, lets go
            p = a / form
            w = smoothstep(p)
            if p > 0.75:
                w *= 1.0 + 0.5 * (p - 0.75) * sin(TAU * 9.0 * (a - form))
            glint = toward(bead, _WHITE, BEADS_GLOSS + extra * smoothstep((p - 0.86) / 0.14))
            bar_spot(kb, x0, glint, 0.95 * w, 0.36 + 0.16 * p, tint)
        elif a < fell:                      # the eave lets it go; it runs down the keys, gathering speed
            p = (a - form) / BEADS_FALL
            left = 1.0 - smoothstep(p / 0.45)
            bar_spot(kb, x0, toward(bead, _WHITE, BEADS_GLINT * left), 0.95 * left, 0.52, tint)
            y = BAR_Y + (front - BAR_Y) * p ** BEADS_GRAVITY
            spot(kb, x0, y, toward(bead, _WHITE, BEADS_GLOSS), smoothstep(p / 0.18), 0.55, 1.0, tint, True)
        else:
            tau = a - fell
            if tau < splash:                # splashes on the front row
                p = tau / splash
                glint = toward(bead, _WHITE, BEADS_GLOSS + extra * sin(math.pi * p))
                spot(kb, x0, front, glint, 1.0, 0.55 + 0.9 * p, 1.0 - 0.45 * p, tint, True)
            else:                           # soaks in where it landed; twin rivulets run off along the row
                tau -= splash
                if tau < run:
                    p = tau / run
                    w = (1.0 - p) ** 1.2
                    glint = toward(bead, _WHITE, BEADS_GLOSS * (1.0 - smoothstep(p / 0.25)))
                    spot(kb, x0, front, glint, w, 1.45, 0.55, tint, True)
                    d = BEADS_RUN * (1.0 - (1.0 - p) ** 2)
                    out = 0.85 * w * smoothstep(p / 0.15)       # they grow out of the pool, they do not start on it
                    spot(kb, x0 - d, front, bead, out, 0.7, 0.42, tint, True)
                    spot(kb, x0 + d, front, bead, out, 0.7, 0.42, tint, True)
        # the wet it leaves down the keys behind it
        most, lasts = BEADS_STREAK
        since = a - form
        if 0.0 < since < BEADS_FALL + 4.0 * lasts:
            for y, xs, slots in ROWS:
                passed = since - BEADS_FALL * ((y - BAR_Y) / (front - BAR_Y)) ** (1.0 / BEADS_GRAVITY)
                if passed > 0.0:
                    w = most * math.exp(-passed / lasts) * smoothstep(passed / 0.05)
                    if w > 0.012:
                        for i in range(bisect_left(xs, x0 - 0.8), bisect_right(xs, x0 + 0.8)):
                            tint(kb, slots[i], bead, w * (1.0 - abs(xs[i] - x0) / 0.8))


# ---------------------------------------------------------------------------
# firefly: the meadow, from where you sit
# ---------------------------------------------------------------------------
# The keyboard is the theme's night laid flat: the bar is the sky, the moon
# in it where the logo is; the F row is the tree line, catching the moon;
# the rows below are grass, greener toward the hand, the wind's crests
# combing through it. The swarm's own flashes show in the grass, each
# firefly keeping to its patch, a little after its fan and from the case's
# side first, so when the swarm falls into step the meadow does too. A cloud
# over the moon dims the moon and drags its shadow across the keys, and when
# a shooting star crosses the case it crosses the bar.
FIREFLY_ROWS = (0.44, 0.60, 0.71, 0.81, 0.90, 1.0)     # each row's place in the theme's night, F row first
FIREFLY_LEVEL = 0.7             # the grass and the trees under the fireflies: kept down, it is night
FIREFLY_WIND = (0.5, 0.42, 1.6)         # the crests: rad per key along a row, per row, rad per s
FIREFLY_NEAR = (0.55, 1.45)             # how much the grass moves: back row, front row
FIREFLY_REACH = 0.42                    # s a fan's flash takes to show here
FIREFLY_RIPPLE = KEY_M / 1.4            # s per key from the case's side (the desk's 1.4 m/s)
FIREFLY_PATCH = (4.6, 1.5)              # keys a firefly strays in its patch, along and across
FIREFLY_GLIDE = 0.9                     # keys a second it drifts while lit
FIREFLY_AFTER = (0.34, 0.9)             # the light it leaves: how much, s it fades over
FIREFLY_SKY = (1.0, 0.55, 0.25, 0.10)   # the moon's glow in the sky: by blocks from the moon
FIREFLY_SHADOW = (0.45, 3.4)            # a cloud's shadow on the keys: how deep, keys wide
FIREFLY_STAR = (0.07, 0.62, 0.95)       # a shooting star on the bar: s it flares, s it crosses in, its light
# where each fan's fireflies live on the keys: the trees' at the back, the meadow's in the grass
_PATCH = {16: (4.2, 1.6), 18: (13.6, 1.4), 17: (1.9, 3.6), 13: (15.9, 3.3), 2: (4.6, 5.2), 4: (8.9, 4.3),
          6: (13.2, 5.3), 5: (11.0, 3.0), 3: (6.9, 3.1), 14: (9.0, 0.6), 15: (15.0, 0.6), 1: (2.6, 0.6)}
_night = None


def _firefly_colours():
    """firefly.kept's own colours, fetched on first use (it imports this module)."""
    global _night
    from .firefly import kept as f
    rows = tuple(tuple(v * FIREFLY_LEVEL for v in f.NIGHT(p)) for p in FIREFLY_ROWS)
    _night = (rows, f.NIGHT(0.0), f.SKY_GLOW, f.DESK_MOON, f.TREE_RIM, f.WIND, f.HOT, f.HALO, f.AFTER)
    return _night


def firefly(scene, frame, t, dt):
    kb, sin, exp = frame.kb, math.sin, math.exp
    rows, sky, sky_glow, moon, rim, wind, hot, halo, after = _night or _firefly_colours()
    gust = scene.gust(t)
    c = scene.cloud(t)
    shade = c < 1.0
    depth, _, way, _ = scene.cloud_shape(c)
    veil = 1.0 - depth * exp(-((c - 0.5) / 0.25) ** 2) if shade else 1.0     # what the cloud leaves of the moon
    deep, width = FIREFLY_SHADOW
    xs0 = (W + 4.0 * width) * (c if way > 0 else 1.0 - c) - 2.0 * width    # its shadow crossing the board
    dim = deep * depth / 0.7 if shade else 0.0
    kx, ky, rate = FIREFLY_WIND
    back, near = FIREFLY_NEAR
    for (y, xs, slots), (r, g, b) in zip(ROWS, rows):
        move = (back + (near - back) * y / H) * gust
        phase = ky * y - rate * t
        trees = y < 1.0                     # the tree line: no grass to comb, the moon on its crowns
        for x, slot in zip(xs, slots):
            k = 1.0 - dim * exp(-((x - xs0) / width) ** 2) if shade else 1.0
            if trees:
                w = 0.55 * veil * exp(-((x - W / 2) / 5.0) ** 2)
                kb[slot] = ((r + rim[0] * w) * k, (g + rim[1] * w) * k, (b + rim[2] * w) * k)
            else:
                s = 0.5 + 0.5 * sin(kx * x + phase)
                w = move * s * s * s
                kb[slot] = ((r + wind[0] * w) * k, (g + wind[1] * w) * k, (b + wind[2] * w) * k)

    # the sky: darker toward its ends, the moon where the logo is
    mid = len(BAR) // 2
    for i, (slot, x) in enumerate(BAR):
        w = FIREFLY_SKY[abs(i - mid)] * veil
        k = 1.0 - 0.6 * dim * exp(-((x - xs0) / width) ** 2) if shade else 1.0
        kb[slot] = ((sky[0] + sky_glow[0] * w) * k, (sky[1] + sky_glow[1] * w) * k, (sky[2] + sky_glow[2] * w) * k)
    kb[LOGO] = (moon[0] * veil, moon[1] * veil, moon[2] * veil)
    due = scene._meteor_echo('keys')
    if due is not None:
        flare, cross, most = FIREFLY_STAR
        age = t - due
        if 0.0 < age < cross + 0.3:
            ahead = scene.last_meteor[1][0] == scene.METEOR_FANS[0]
            p = age / cross
            x = (p if ahead else 1.0 - p) * (W + 2.0 * BAR_PITCH) - BAR_PITCH
            bar_spot(kb, x, FIREFLY_METEOR, most * flash(age, flare, cross + 0.3), 0.6)

    # the swarm, as its light shows in the grass
    stray_x, stray_y = FIREFLY_PATCH
    left, lasts = FIREFLY_AFTER
    train, train_len = scene.train, scene.train_len
    for start, fan, n in scene.flashes:
        k = int(start * 1000.0) * 64 + fan     # a wave's flashes start together: the fan tells them apart
        x0, y0 = _PATCH.get(fan, (W / 2, 3.0))
        x, y = key_near(x0 + (hashf(k, 1) - 0.5) * stray_x, y0 + (hashf(k, 2) - 0.5) * stray_y)
        a = t - start - FIREFLY_REACH - (W - x) * FIREFLY_RIPPLE
        if a <= 0.0:
            continue
        length = train_len(n)
        if a > length + 3.0 * lasts:
            continue
        x += FIREFLY_GLIDE * (1.0 if hashf(k, 3) < 0.5 else -1.0) * min(a, length)
        glow = left * (1.0 - exp(-a / 0.2)) * (1.0 if a < length else exp(-(a - length) / lasts))
        fresh = 1.0 if a < length else exp(-(a - length) / (0.5 * lasts))
        spot(kb, x, y, toward(after[0], after[1], fresh), glow, 0.5, 0.5)
        if a < length:
            env = train(a, n, dt)
            if env > 0.004:
                spot(kb, x, y, halo, 0.42 * env, 0.66, 0.66)
                spot(kb, x, y, hot, env, 0.34, 0.34)

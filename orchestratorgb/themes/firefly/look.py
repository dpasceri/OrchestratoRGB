"""The firefly theme on everything that is lit: both PCs and the desk.

One summer night over the whole setup. Each tower is a grove at the edge of a meadow
under its own moon, and the desk is the grass at the owner's hands. Fireflies live
everywhere, most of them low in the grass, fewer in the trees, one now and then up in
the sky; each blinks on a clock of its own. Slowly each grove falls into step with
itself, until its flashes roll through the case as waves; then the two groves answer
each other, half a beat apart, back and forth across the room, and pull together until
every firefly in the room, on both towers and on the desk, flashes at once, in trains
of quick pulses with the dark held between them. Then they drift apart again.

- **The timetable rule** (docs/MULTI_MACHINE.md): everything meant to fall at the same
  moment on both PCs is worked out from the show time alone, here, by the functions
  under "The night's clock". Falling into step is the first way of "Things that react
  to each other": each firefly's lateness shrinks along smooth curves of the show time
  (`coupling`), so both PCs' fireflies fall into step together with nothing carried
  on the beat. No dice, no memory, no clock of its own: the look of chance is hashf.
- **Look** is the theme on a mapped machine (rig.py): its lights are known by their
  places, and everything is worked out from where a light is, so a fan the owner maps
  again, or another machine in another case, is lit sensibly at once. A machine's
  cooler is its moon when it has one (its screen shows the moon's face,
  orchestratorgb/themes/firefly/cooler_pictures/; its ring of 24 is the halo; the side its light shines
  through is the bright limb); a machine without one has its moon on the fan highest
  at the rear. A graphics card's three fans are three fireflies close to the glass, its
  logos glow-worms.
- **Scene** is the theme on this PC: its twelve fans are lit by the same Look (their
  places where the 3D page stands them, by its saved layout, each light at the engine's
  angle round its ring, linkmap.py's: this_lights), and the desk lights are the
  near meadow, all of it on the same clock. A press of a knob is a penlight the
  meadow answers; a turn rustles the grass round the knob and startles fireflies up.
  Those two are this PC's own business: the other PC cannot hear the knobs.

The moon, the clouds over it, the wind, the stars and the shooting stars are the same
night on both PCs: a cloud crosses both moons at the same moment and the moonlight
leaves both towers together; a gust combs both meadows; a shooting star falls on one
tower or the other, never both.

The cooler's screen (orchestratorgb/themes/firefly/cooler_pictures/, drawn by tools/cooler_screen_firefly.py
from the wallpaper's own moon, the screen saver's themes/firefly/screensaver; which picture shows when
is orchestratorgb/themes/firefly/cooler_screen.py): the wallpaper's five-day crescent, big and still. The
lights' own clouds and veils cross it in step with this file's cloud(t). Thin wisps of the
screen's own drift past between them. A shooting star crosses it when one passes over this
tower. On a change of theme the moon brightens with the lights.
"""
import math
import zlib

from ..looks import FIREFLY_PALETTE, flash, hashf, hue_lerp, make_palette, smoothstep
from ...map.kinds import PLAIN

TWO_PI = 2.0 * math.pi
RINGED = ('qx', 'lx', *PLAIN)       # the map's kinds of fan with a ring of lights round their blades: a plain fan's is one
FAN_KINDS = (*RINGED, 'rx')         # ... and every kind of fan, the RX's lights being on its blades
UP = (0.0, 1.0, 0.0)

# -- colours ---------------------------------------------------------------------------------
# The night by depth below the top of a case (0 the sky, 1 the meadow floor): kept's
# cool night, so the fireflies are the one warm light in it.
NIGHT = make_palette([(0.00, (4, 10, 72)), (0.30, (3, 16, 62)), (0.44, (0, 34, 46)),
                      (0.62, (0, 52, 26)), (0.82, (3, 88, 16)), (1.00, (5, 104, 18))])
FLY = (175.0, 255.0, 20.0)          # a flash: chartreuse
HOT = (215.0, 255.0, 40.0)          # its very middle at its peak: toward yellow, never white
HALO = (140.0, 248.0, 22.0)         # its light on the leaves round it
AFTER = ((30.0, 130.0, 24.0), (140.0, 240.0, 24.0))    # what it leaves there: fading out, fresh
FAR = (140.0, 235.0, 30.0)          # a firefly far off
MOON_DISC = (130.0, 154.0, 248.0)   # the moon, as bright as a light goes, periwinkle
CORONA = (42.0, 62.0, 200.0)        # the haze round it
HALO_RING = (58.0, 80.0, 220.0)     # the cooler's ring round its screen: the halo hugging the disc
SKY_GLOW = (10.0, 34.0, 100.0)      # the sky toward the moon
TREE_RIM = (16.0, 74.0, 84.0)       # the crowns' moonlit edge
GRASS_RIM = (11.0, 42.0, 14.0)      # dew catching the moon
WIND = (14.0, 50.0, 8.0)            # a gust's crest in the grass
MIST = (20.0, 80.0, 74.0)           # the mist between the trees and the meadow
STAR = (120.0, 145.0, 255.0)
METEOR = (140.0, 165.0, 255.0)      # a shooting star: STAR toward white, never white
WORM = (40.0, 92.0, 6.0)            # a glow-worm at rest: a dim FLY

# -- the night's clock: pure functions of the show time ----------------------------------------
P0 = 3.4                    # s: the swarm's beat once it is in step (its own clocks run 2.9 to 4.1)
CYCLE = 100.0               # s: one gathering, scattered to whole and apart again, about
SPREAD = 0.46               # cycles: how far a firefly's own clock strays either way of the beat
STRAY_S = (45.0, 95.0)      # s: how slowly it strays (the shortest and longest)
WAVE_MPS = 0.6              # m/s a wave rolls through a grove once it is in step
APART = 0.25                # cycles each grove is from the beat while the two answer each other
FLASH_T = 0.6               # s: the soft flash
TRAIN_GAP, TRAIN_PULSE, TRAIN_RISE = 0.30, 0.20, 0.09      # a train's pulses: apart, long, rising
TRAIN_MAX = 3
AFTER_S = 0.9               # s: what a flash leaves on the leaves ebbs away over (e-folding)
AFTER_LEVEL = 0.8           # toward AFTER where the firefly sat, as it goes dark
DARK = 0.35                 # of the night's own light held back at the peak: the dark between bursts

# Where in a gathering (u, 0 to 1 of it) each thing rises and falls: (start, length).
IN_UP, IN_DOWN = (0.24, 0.12), (0.84, 0.10)         # each grove with itself
ALL_UP, ALL_DOWN = (0.44, 0.10), (0.80, 0.06)       # the groves with each other, and the desk
PEAK_UP, PEAK_DOWN = (0.58, 0.05), (0.72, 0.06)     # the trains, in the middle of the whole


def story(t):
    """(which gathering, how far into it 0..1) at show time t. Its length strays
    a little from CYCLE, slowly, so no two are alike and it never repeats."""
    phi = (t / CYCLE + 0.06 * math.sin(TWO_PI * t / (3.3 * CYCLE))
           + 0.04 * math.sin(TWO_PI * t / (5.9 * CYCLE) + 1.0))
    k = math.floor(phi)
    return k, phi - k


def _span(u, up, down):
    return smoothstep((u - up[0]) / up[1]) - smoothstep((u - down[0]) / down[1])


def coupling(t):
    """(each grove in step with itself, the groves in step with each other, the
    trains) at show time t, each 0..1: the curves the whole theme falls into step
    along. The trains' strength is the gathering's own (hashf), so some peak in
    trains of three and some only in twos."""
    k, u = story(t)
    strength = 0.62 + 0.38 * hashf(k, 101)
    return _span(u, IN_UP, IN_DOWN), _span(u, ALL_UP, ALL_DOWN), strength * _span(u, PEAK_UP, PEAK_DOWN)


def pulses(beat):
    """How many pulses a flash in the swarm's beat number `beat` has: one, or a
    train of two or three at the peak (its strength as that beat began)."""
    return 1 + int(round((TRAIN_MAX - 1) * coupling(beat * P0)[2]))


def stray(t, period, offset):
    """A firefly's own clock, as how far it is from the beat: -SPREAD..SPREAD
    cycles, running ahead and then behind, never all the way round (a near
    triangle, so that scattered fireflies are spread evenly round the beat; the
    fireflies work it out in Look.phase and Scene.desk_flash, from Fly.rate and
    Fly.turn, in one line)."""
    return STRAY * math.asin(0.98 * math.sin(TWO_PI * (t / period + offset)))


STRAY = SPREAD / 1.3704614844166591       # stray()'s scale: SPREAD over asin(0.98)


def gust(t):
    """0.1..1: the wind combing the grass, in slow irregular gusts (anims.Firefly's)."""
    return 0.55 + 0.45 * math.sin(TWO_PI * t / 17.0) * math.sin(TWO_PI * t / 7.3 + 0.4)


_GA, _GB = TWO_PI / 17.0, TWO_PI / 7.3


def blown(t):
    """How far the wind has turned a crest round a tuft by show time t, in rad:
    0.7 rad/s and 1.8 more in a full gust, summed (the integral of gust, worked
    out), so a crest running round the stand or across the deck needs no memory."""
    a, b = _GA - _GB, _GA + _GB
    lull = 0.55 * t + 0.225 * (math.sin(a * t - 0.4) / a - math.sin(b * t + 0.4) / b)
    return 0.7 * t + 1.8 * lull


CLOUD_SLOT = 26.0           # s: at most one cloud or veil in each


def cloud(t):
    """The cloud over the moon at show time t: None, or (how far across 0..1,
    how much it dims now, how wide in moon radii, which way, its lit edge).
    One time in four a thin veil instead; never the same twice."""
    i = math.floor(t / CLOUD_SLOT)
    if hashf(i, 31) >= 0.78:
        return None
    veil = hashf(i, 32) < 0.25
    dur = (10.0 + 6.0 * hashf(i, 34)) if veil else (6.0 + 4.0 * hashf(i, 34))
    start = i * CLOUD_SLOT + 2.0 + 8.0 * hashf(i, 33)
    c = (t - start) / dur
    if not 0.0 <= c < 1.0:
        return None
    depth = (0.2 + 0.15 * hashf(i, 35)) if veil else (0.45 + 0.35 * hashf(i, 35))
    width = (0.55 + 0.25 * hashf(i, 37)) if veil else (0.25 + 0.2 * hashf(i, 37))
    fade = smoothstep(c / 0.15) * smoothstep((1.0 - c) / 0.15)
    return c, depth * fade, width, -1.0 if hashf(i, 36) < 0.25 else 1.0, 0.35 * depth / 0.8 * fade


def moonlight(t):
    """0..1: how much of the moon's light reaches the night (a cloud takes it off,
    most as it is half way across)."""
    cl = cloud(t)
    if cl is None:
        return 1.0
    c, depth = cl[0], cl[1]
    return 1.0 - 0.85 * depth * math.exp(-((c - 0.5) / 0.25) ** 2)


STAR_SLOT = 22.0            # s: at most one shooting star in each
STAR_FLY = 0.62             # s it takes to cross a tower's sky


def shooting_star(t):
    """The shooting star at show time t: None, or (s since it started, on this PC
    (True) or on the machines that follow it, front to rear (1) or back (-1)).
    About one every 26 s, on one tower at a time, never while the swarm flashes
    in trains."""
    now = math.floor(t / STAR_SLOT)
    for i in (now, now - 1):
        if hashf(i, 42) >= 0.85:
            continue
        start = i * STAR_SLOT + 2.0 + 18.0 * hashf(i, 41)
        age = t - start
        if 0.0 <= age < STAR_FLY + 0.4 and coupling(start - 1.0)[2] < 0.02 and coupling(start + 1.0)[2] < 0.02:
            return age, hashf(i, 43) < 0.5, 1.0 if hashf(i, 44) < 0.6 else -1.0
    return None


def glow(p):
    """The soft flash, 0..1..0 as p goes 0 -> 1 over FLASH_T (anims.Firefly's)."""
    return smoothstep(p / 0.18) if p < 0.18 else (1.0 - (p - 0.18) / 0.82) ** 2.2


def _pulse(age):
    if age <= 0.0 or age >= TRAIN_PULSE:
        return 0.0
    if age < TRAIN_RISE:
        q = age / TRAIN_RISE
        return q * q * (3.0 - 2.0 * q)
    return (1.0 - (age - TRAIN_RISE) / (TRAIN_PULSE - TRAIN_RISE)) ** 2


def train(a, n):
    """A flash of n pulses, `a` s on: 0..1 (n = 1: the soft flash)."""
    if n <= 1:
        return glow(a / FLASH_T) if 0.0 < a < FLASH_T else 0.0
    i = int(a / TRAIN_GAP)
    return sum(_pulse(a - k * TRAIN_GAP) for k in (i - 1, i) if 0 <= k < n)


def train_len(n):
    return FLASH_T if n <= 1 else TRAIN_GAP * (n - 1) + TRAIN_PULSE


# What a flash leaves behind, `a` s after it began: the most it gave, ebbing (only a
# train's last pulse leaves its light, so a train stays dark between its pulses).
# Tables at HELD_STEP s, worked out once.
HELD_STEP = 0.005
HELD_END = 5.0


def _held_table(n):
    last = 0.0 if n <= 1 else TRAIN_GAP * (n - 1)
    fade, kept, out = math.exp(-HELD_STEP / AFTER_S), 0.0, []
    for k in range(int(HELD_END / HELD_STEP) + 2):
        a = k * HELD_STEP
        kept *= fade
        if a >= last:
            kept = max(kept, train(a, n))
        out.append(kept)
    return tuple(out)


HELD = {n: _held_table(n) for n in range(1, TRAIN_MAX + 1)}
HELD_LAST = len(HELD[1]) - 1


def held(a, n):
    """What a flash of n pulses `a` s ago left on the leaves: 0..1."""
    if a <= 0.0 or a >= HELD_END:
        return 0.0
    return HELD[n][int(a / HELD_STEP)]


def _crc(name):
    return zlib.crc32(str(name).encode('utf-8'))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-9 else (0.0, 0.0, 0.0)


def _dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


class Fly:
    """One firefly: who it is (its number, for hashf), where it lives (its home in
    the case's millimetres, None for one with no place), how it strays, and where
    its light lands: `spots`, its perches, each (its light as it climbs: (place in
    its device, (share at each height of the J)), ...; and what it leaves: (place,
    share), ...)."""
    __slots__ = ('id', 'home', 'period', 'offset', 'late', 'spots', 'device', 'kind', 'mix', 'level', 'rate', 'turn')

    def __init__(self, id_, home, device, kind='swarm', late=0.0):
        self.id, self.home, self.device, self.kind = id_, home, device, kind
        self.period = STRAY_S[0] + (STRAY_S[1] - STRAY_S[0]) * hashf(id_, 1)
        self.offset = hashf(id_, 2)
        self.rate, self.turn = TWO_PI / self.period, TWO_PI * self.offset     # stray()'s, in radians
        self.late = late        # cycles behind its grove, besides the wave
        self.spots = ()
        self.mix = (id_ * 2654435761) & 0xFFFFFFFF
        self.level = 1.0

    def perch(self, beat):
        """Which of its perches it flashes from in beat number `beat`: hopping
        about its fan from one flash to the next, the same on every machine."""
        n = len(self.spots)
        return 0 if n < 2 else (((beat * 0x9E3779B1) ^ self.mix) >> 13) % n


class Look:
    """The firefly theme on a mapped machine (rig.py): Look(lights).frame(t, devices).

    `leader` is for this PC's own fans (Scene): the leader's grove and the others
    answer each other half a beat apart until they fall into step. A machine that
    follows the beat is never the leader."""

    CORE_SIGMA = 19.0       # mm: a flash's own light, about one light either side
    HALO_SHARE = 0.34       # of a flash on the leaves of its fan
    BOUNCE = 0.10           # of a flash on the fans next to it
    BOUNCE_MM = 260.0       # how far that reaches
    CLIMB = (0.0, 3.5, 7.0, 10.5, 14.0)     # mm: the J's climb, at which its light is worked out
    FAR_LEVEL = 0.7
    FAR_LATE = 0.25         # s more than the swarm: the far ones answer late
    LANTERN_LEVEL = 0.85    # a card fan's flash: the whole ring
    MIST_AT, MIST_DEEP = 0.40, 0.12     # the mist's height (0 floor, 1 top) and depth
    SWAY = 0.3              # rad the crowns' moonlit edge rocks in a full gust
    NEAR_MOON = 230.0       # mm: the sky reaches down this near the moon

    def __init__(self, lights, leader=False):
        self.lights = tuple(lights)
        self.leader = bool(leader)
        self._build()

    # -- what does not move ------------------------------------------------------------------
    def _build(self):
        lights = self.lights
        order, members = [], {}
        for i, light in enumerate(lights):
            if light.device not in members:
                members[light.device] = []
                order.append(light.device)
            members[light.device].append(i)
        self.order, self.members = tuple(order), {name: tuple(idx) for name, idx in members.items()}
        self.size = {name: len(idx) for name, idx in self.members.items()}
        kinds = {name: lights[members[name][0]].kind for name in order}
        placed = [name for name in order if all(lights[i].at is not None for i in members[name])]
        centre, normal, radius = {}, {}, {}
        for name in placed:
            pts = [lights[i].at for i in members[name]]
            c = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
            centre[name], radius[name] = c, max(_dist(p, c) for p in pts) or 1.0
            n = (0.0, 0.0, 1.0)
            for a in range(len(pts)):
                n2 = _cross(_sub(pts[a], c), _sub(pts[(a + max(1, len(pts) // 4)) % len(pts)], c))
                if _dot(n2, n2) > 1.0:
                    n = _unit(n2)
                    break
            normal[name] = n
        self.centre, self.normal, self.radius, self.kinds = centre, normal, radius, kinds
        fans = [name for name in placed if kinds[name] in (*FAN_KINDS, 'titan', 'cap')]
        ys = [centre[name][1] for name in fans] or [0.0, 1.0]
        self.lo, self.span = min(ys), (max(ys) - min(ys)) or 1.0
        xs = [centre[name][0] for name in fans] or [0.0, 1.0]
        self.front, self.rear = max(xs), min(xs)
        self.phase_of = {name: TWO_PI * hashf(_crc(name), 5) for name in order}

        # the moon: the cooler, or the fan highest at the rear that faces sideways
        cooler = [name for name in placed if kinds[name] in ('cap', 'titan')]
        if cooler:
            moon = cooler
        else:
            sideways = [name for name in placed if kinds[name] in RINGED and abs(normal[name][1]) < 0.7]

            def score(name):
                return ((centre[name][1] - self.lo) / self.span
                        + 0.6 * (self.front - centre[name][0]) / ((self.front - self.rear) or 1.0))
            moon = [max(sideways, key=score)] if sideways else []
        self.moon = tuple(moon)
        if moon:
            mc = tuple(sum(centre[name][k] for name in moon) / len(moon) for k in range(3))
            mn = normal[moon[0]]
        else:
            mc, mn = (self.rear, self.lo + 1.2 * self.span, 0.0), (0.0, 0.0, 1.0)
        self.moon_at = mc
        # the moon's right, as it is seen through the glass (+Z): the case's front in
        # the moon's own plane, or toward the glass for a moon that faces the front or back
        front = (1.0, 0.0, 0.0)
        right = _unit(_sub(front, tuple(mn[k] * _dot(front, mn) for k in range(3)))) if abs(mn[0]) < 0.9 else (0.0, 0.0, 1.0)
        mr = max((radius[name] for name in moon), default=50.0)

        upper, lower, moon_rows, stars, sky_lights, twins = {}, {}, {}, [], {}, {}
        for name in order:
            idx, kind = self.members[name], kinds[name]
            seen, twin = {}, []
            if name in centre:
                for pos, i in enumerate(idx):
                    key = tuple(round(v * 2.0) for v in lights[i].at)
                    if key in seen:
                        twin.append((pos, seen[key]))
                    else:
                        seen[key] = pos
                # a ring on the other face that sits on the blades right behind the lit face's
                # (a QX's four behind its six) shows what the nearest of those shows
                inner = 0.6 * radius[name]
                front = [pos for pos, i in enumerate(idx) if lights[i].face > 0 and _dist(lights[i].at, centre[name]) < inner]
                done = {pos for pos, _ in twin}
                for pos, i in enumerate(idx):
                    if pos not in done and lights[i].face < 0 and front and _dist(lights[i].at, centre[name]) < inner:
                        twin.append((pos, min(front, key=lambda q: _dist(lights[idx[q]].at, lights[i].at))))
            twins[name] = tuple(twin)
            copied = {pos for pos, _ in twin}
            if name in self.moon:
                ring = []
                for pos, i in enumerate(idx):
                    if pos in copied:
                        continue
                    d = _sub(lights[i].at, mc)
                    x, yv = _dot(d, right) / mr, _dot(d, UP) / mr
                    ang = math.atan2(x, yv)                         # clockwise from up, seen from the front
                    lit = 0.74 + 0.26 * math.cos(ang - math.radians(55.0))      # a gibbous moon, lit on the right
                    if kind == 'titan':
                        part = 'limb'
                    elif kind == 'cap':
                        part = 'ring'
                    else:
                        part = 'disc' if _dist(lights[i].at, centre[name]) < 0.6 * radius[name] else 'corona'
                    ring.append((pos, part, x, ang, lit))
                moon_rows[name] = tuple(ring)
                if kind in RINGED:                  # a shooting star burns out over the moon's corona
                    c = centre[name]
                    sky_lights[name] = tuple((pos, lights[idx[pos]].at,
                                              0.8 * smoothstep((lights[idx[pos]].at[1] - c[1]) / (0.7 * radius[name]) + 0.15))
                                             for pos, part, *_ in ring if part == 'corona')
                continue
            if name not in centre:
                base = NIGHT(0.9)
                lower[name] = tuple((pos, base[0], base[1], base[2], 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.7, 0.0,
                                     0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0) for pos in range(len(idx)))
                upper[name] = ()
                continue
            c, n = centre[name], normal[name]
            toward = _sub(mc, c)
            toward = _unit(_sub(toward, tuple(n[k] * _dot(toward, n) for k in range(3))))     # in the fan's own plane
            side = _unit(_cross(n, toward)) if _dot(toward, toward) > 0.5 else (0.0, 0.0, 0.0)
            ph1, ph2 = TWO_PI * hashf(_crc(name), 21), TWO_PI * hashf(_crc(name), 22)
            up_rows, low_rows, sk = [], [], []
            for pos, i in enumerate(idx):
                if pos in copied:
                    continue
                p = lights[i].at
                h = min(1.0, max(0.0, (p[1] - self.lo) / self.span))
                radial = _sub(p, c)
                rr = math.sqrt(_dot(radial, radial))
                ru = _unit(radial) if rr > 2.0 else (0.0, 0.0, 0.0)
                outer = rr > 0.6 * radius[name] and kind != 'rx'       # an RX's lights are on its blades
                cm, sm = _dot(ru, toward), _dot(ru, side)
                near = smoothstep((self.NEAR_MOON - _dist(p, mc)) / 90.0) if moon else 0.0
                sky = max(smoothstep((h - 0.72) / 0.12), near)
                tree = max(0.0, 1.0 - abs(h - 0.55) / 0.22) * (1.0 - sky)
                meadow = min(1.0, max(0.0, (0.5 - h) / 0.2)) * (1.0 - sky)
                base = NIGHT((1.0 - h) * (1.0 - near))
                shade = 0.5 + 0.5 * (0.5 + 0.5 * cm) if outer else 0.75
                ang = math.atan2(sm, cm)
                clump = 0.95 + 0.12 * math.sin(2 * ang + ph1) + 0.08 * math.sin(3 * ang + ph2)
                k = (shade * (1.0 - sky) + sky) * (1.0 + (clump - 1.0) * meadow)
                g = sky * (0.14 + 0.34 * ((0.5 + 0.5 * cm) ** 1.5 if outer else 0.5))
                grass = (max(0.0, cm) ** 3 if outer else 0.2 * (0.5 + 0.5 * cm) ** 2) * meadow
                rim = (SKY_GLOW[0] * g + GRASS_RIM[0] * grass, SKY_GLOW[1] * g + GRASS_RIM[1] * grass,
                       SKY_GLOW[2] * g + GRASS_RIM[2] * grass)
                down = 0.5 - 0.5 * _dot(ru, UP)
                catch = (0.3 + 0.7 * down * down) * tree + (0.6 if outer else 0.85) * meadow
                mist = math.exp(-((h - self.MIST_AT) / self.MIST_DEEP) ** 2) * (1.0 - sky)
                mist = mist if mist > 0.05 else 0.0
                head = (pos, base[0] * k, base[1] * k, base[2] * k, rim[0], rim[1], rim[2],
                        (1.0 if outer else 0.25) * tree, cm, sm, catch, mist)
                if meadow > 0.0:
                    x_wind = TWO_PI * 2.0 * (self.front - p[0]) / 620.0      # two crests a case length
                    seed = _crc(name) + i
                    dew = TWO_PI * (0.25 + 0.6 * hashf(seed, 23)) if grass > 0.08 and outer else 0.0
                    low_rows.append(head + (WIND[0] * meadow, WIND[1] * meadow, WIND[2] * meadow, 0.3 * meadow,
                                            math.sin(x_wind), math.cos(x_wind), dew, TWO_PI * hashf(seed, 24)))
                else:
                    up_rows.append(head + (sky,))
                if sky > 0.6 and outer and near < 0.5:
                    stars.append((hashf(_crc(name) + i, 25), name, pos))
                if sky > 0.3:
                    flat = abs(n[1]) > 0.7
                    sk.append((pos, p, 1.0 if flat else smoothstep((p[1] - c[1]) / (0.7 * radius[name]) + 0.15)))
            upper[name], lower[name] = tuple(up_rows), tuple(low_rows)
            if sk:
                sky_lights[name] = tuple(sk)
        self.upper, self.lower, self.moon_rows, self.sky_lights, self.twins = upper, lower, moon_rows, sky_lights, twins
        stars.sort()
        self.star_of = {}
        for seed, name, pos in stars[:max(3, len(stars) // 8)]:
            q = int(seed * 1e9)
            self.star_of.setdefault(name, []).append(
                (pos, 0.25 + 0.75 * hashf(q, 26), TWO_PI * (0.5 + 0.9 * hashf(q, 27)), TWO_PI * (0.17 + 0.23 * hashf(q, 28)),
                 TWO_PI * hashf(q, 29), TWO_PI * hashf(q, 30)))
        self._flies()

    def _flies(self):
        """Where the fireflies live: by height, mostly low over the grass, fewer by
        the trees, a few up high, none on the moon; one far off on every fan but
        the sky's; a graphics card's fans each one close to the glass."""
        lights, kinds, centre = self.lights, self.kinds, self.centre
        steps = len(self.CLIMB)
        flies = []
        for name in self.order:
            kind, idx = kinds[name], self.members[name]
            if name in self.moon:
                continue
            if kind == 'aorus':
                for part in range(min(3, len(idx))):
                    fly = Fly(_crc(name) * 16 + part, None, name, 'lantern', 0.12)
                    fly.spots = ((((part, (1.0,) * steps),), ((part, 1.0),)),)
                    fly.level = self.LANTERN_LEVEL
                    flies.append(fly)
                continue
            if name not in centre:
                for j in range(max(1, len(idx) // 12)):
                    fly = Fly(_crc(name) * 16 + j, None, name)
                    at = (j * 12 + 5) % len(idx)
                    near = tuple((q, math.exp(-((q - at) / 1.2) ** 2)) for q in range(len(idx)) if abs(q - at) < 4)
                    fly.spots = ((tuple((q, (w,) * steps) for q, w in near), near),)
                    flies.append(fly)
                continue
            if kind not in FAN_KINDS:
                continue
            c = centre[name]
            h = (c[1] - self.lo) / self.span
            seed = _crc(name)
            many = (2 if h < 0.45 else (2 if hashf(seed, 3) < 0.5 else 1) if h < 0.7
                    else 1 if h < 0.88 else (1 if hashf(seed, 3) < 0.35 else 0))
            blades = [_dist(lights[i].at, c) < 0.6 * self.radius[name] or kind == 'rx' for i in idx]
            copied = {pos for pos, _ in self.twins[name]}
            for j in range(many):
                fly = Fly(seed * 16 + j, c, name)
                spots = []
                for s in range(4):
                    at = lights[idx[int(hashf(fly.id, 10 + s) * len(idx))]].at
                    home = tuple(c[k] + (at[k] - c[k]) * 0.85 for k in range(3))
                    shares = {}
                    for step, dy in enumerate(self.CLIMB):
                        p = (home[0], home[1] + dy, home[2])
                        for pos, i in enumerate(idx):
                            if pos in copied:
                                continue
                            v = math.exp(-_dist(lights[i].at, p) ** 2 / (2 * self.CORE_SIGMA ** 2))
                            if blades[pos]:
                                v = min(1.0, v * 1.3)       # the blades carry the body of it
                            if v > 0.02:
                                shares.setdefault(pos, [0.0] * steps)[step] = v
                    climb = tuple((pos, tuple(v)) for pos, v in sorted(shares.items()))
                    spots.append((climb, tuple((pos, v[-1]) for pos, v in climb if v[-1] > 0.02)))
                fly.spots = tuple(spots)
                flies.append(fly)
            if h < 0.88:
                fly = Fly(seed * 16 + 9, c, name, 'far', self.FAR_LATE / P0)
                outer = [pos for pos in range(len(idx)) if not blades[pos] and pos not in copied] or list(range(len(idx)))
                one = outer[int(hashf(fly.id, 4) * len(outer))]
                fly.spots = ((((one, (1.0,) * steps),), ()),)
                fly.level = self.FAR_LEVEL
                flies.append(fly)
        self.flies = tuple(flies)
        # the swarm's light on each fan: its own fireflies' halo, and a little of the fans' next to it
        halo = {}
        for name in self.order:
            if name not in centre or name in self.moon or kinds[name] not in FAN_KINDS:
                continue
            got = []
            for f, fly in enumerate(flies):
                if fly.kind != 'swarm' or fly.home is None:
                    continue
                if fly.device == name:
                    got.append((f, self.HALO_SHARE))
                else:
                    w = self.BOUNCE * math.exp(-(_dist(centre[fly.device], centre[name]) / self.BOUNCE_MM) ** 2)
                    if w > 0.004:
                        got.append((f, w))
            halo[name] = tuple(got)
        self.halo = halo
        self.flies_of = {name: tuple(f for f, fly in enumerate(flies) if fly.device == name) for name in self.order}
        self.need = {name: tuple(sorted(set(self.flies_of[name]) | {f for f, _ in halo.get(name, ())}))
                     for name in self.order}
        homes = [fly.home for fly in flies if fly.home is not None]
        lo3 = tuple(min(p[k] for p in homes) for k in range(3)) if homes else (0.0, 0.0, 0.0)
        hi3 = tuple(max(p[k] for p in homes) for k in range(3)) if homes else (0.0, 0.0, 0.0)
        self.box = (tuple((a + b) / 2 for a, b in zip(lo3, hi3)), tuple((b - a) / 2 for a, b in zip(lo3, hi3)))

    # -- what moves ----------------------------------------------------------------------------
    def origin(self, t):
        """Where this grove's waves start at show time t: a point that wanders the
        case slowly, so each wave starts near where the last one did."""
        (cx, cy, cz), (ex, ey, ez) = self.box
        s = 1.7 if self.leader else 0.0
        return (cx + 0.9 * ex * math.sin(TWO_PI * t / 37.0 + s),
                cy + 0.9 * ey * math.sin(TWO_PI * t / 53.0 + 1.3 + s),
                cz + 0.9 * ez * math.sin(TWO_PI * t / 61.0 + 2.1 + s))

    def shared(self, t):
        """Everything at show time t that every light of the machine shares."""
        s_in, s_all, peak = coupling(t)
        apart = APART * (1.0 - s_all) * (1.0 if self.leader else -1.0)
        return {'t': t, 's_in': s_in, 's_all': s_all, 'peak': peak, 'beat': t / P0 + apart,
                'origin': self.origin(t), 'moon': moonlight(t), 'cloud': cloud(t), 'gust': gust(t),
                'star': shooting_star(t), 'pulses': {}}

    def phase(self, fly, sh):
        """Where a firefly is in its own clock at the shared moment, in cycles."""
        s_in = sh['s_in']
        th = sh['beat'] - fly.late * (1.0 - sh['peak'])        # at the peak even the late ones flash with the rest
        if s_in < 1.0:
            th += (1.0 - s_in) * STRAY * math.asin(0.98 * math.sin(fly.rate * sh['t'] + fly.turn))
        if s_in > 0.0 and fly.home is not None:
            o, p = sh['origin'], fly.home
            lag = math.sqrt((p[0] - o[0]) ** 2 + (p[1] - o[1]) ** 2 + (p[2] - o[2]) ** 2)
            th -= s_in * (1.0 - sh['peak']) * lag / (1000.0 * WAVE_MPS * P0)
        return th

    def flash_of(self, fly, sh):
        """A firefly at the shared moment: (its flash now 0..1, the light this
        flash has left 0..1, the light the one before left, its perch now, its
        perch before, how far through its flash 0..1)."""
        th = self.phase(fly, sh)
        k = math.floor(th)
        a = (th - k) * P0
        cache = sh['pulses']
        n = cache.get(k)
        if n is None:
            n = cache[k] = pulses(k)
        if n == 1:
            p = a / FLASH_T
            env = 0.0 if p >= 1.0 else (smoothstep(p / 0.18) if p < 0.18 else (1.0 - (p - 0.18) / 0.82) ** 2.2)
        else:
            env = train(a, n)
            p = a / (TRAIN_GAP * (n - 1) + TRAIN_PULSE)
        q = int(a / HELD_STEP)
        kept = HELD[n][q]
        q += int(P0 / HELD_STEP)
        if q < HELD_LAST:
            m = cache.get(k - 1)
            if m is None:
                m = cache[k - 1] = pulses(k - 1)
            before = HELD[m][q]
        else:
            before = 0.0
        spots = len(fly.spots)
        if spots < 2:
            return env, kept, before, 0, 0, p if p < 1.0 else 1.0
        mix = fly.mix
        return (env, kept, before, (((k * 0x9E3779B1) ^ mix) >> 13) % spots,
                ((((k - 1) * 0x9E3779B1) ^ mix) >> 13) % spots, p if p < 1.0 else 1.0)

    def states(self, names, sh):
        """flash_of for every firefly the devices `names` show: {firefly: ...}."""
        state, flies, need = {}, self.flies, self.need
        for name in names:
            for f in need[name]:
                if f not in state:
                    state[f] = self.flash_of(flies[f], sh)
        return state

    def frame(self, t, devices=None):
        """The colours at show time t of the lights of `devices` (None: all), in the
        order of the lights, at full brightness: each held to 255 by scaling the
        whole colour (engine.pack_colors' limit), since follow.py clamps each part on
        its own and an overdriven flash would turn toward white there."""
        sh = self.shared(t)
        names = self.order if devices is None else [name for name in self.order if name in devices]
        state = self.states(names, sh)
        out = []
        for name in names:
            for c in self.device(name, sh, state):
                r, g, b = c
                if r > 255.0 or g > 255.0 or b > 255.0:
                    m = r if r > g else g
                    if b > m:
                        m = b
                    s = 255.0 / m
                    # held at 255 itself: m * (255 / m) can come out a hair over
                    # (255.00000000000003, found by tests/test_prop_looks.py)
                    c = (min(255.0, r * s), min(255.0, g * s), min(255.0, b * s))
                out.append(c)
        return out

    def device(self, name, sh, state, extra=None):
        """One device's colours at the shared moment, as a list in its own order;
        `state` holds its fireflies' flashes (states), `extra` more flashes over
        them ({firefly: ((flash, kept, perch, how far through), ...)})."""
        if name in self.moon_rows:
            col = self._moon(name, sh)
            if sh['star'] is not None and name in self.sky_lights:
                self._meteor(name, col, sh)
            return col
        col = self._night(name, sh, state)
        if self.kinds[name] == 'aorus':
            self._card(name, col, sh, state, extra)
            return col
        stars = self.star_of.get(name)
        if stars:
            self._stars(stars, col, sh)
        if sh['star'] is not None and name in self.sky_lights:
            self._meteor(name, col, sh)
        self._swarm(name, col, state, extra)
        for pos, src in self.twins[name]:
            col[pos] = col[src]
        return col

    def _night(self, name, sh, state):
        """The sky, the trees and the meadow, every light of a device: its own colour,
        the moon's light on it, the wind, the mist, and the swarm's light."""
        t, m, g = sh['t'], sh['moon'], sh['gust']
        body = (1.0 - 0.25 * (1.0 - m)) * (1.0 - DARK * sh['peak'])
        halo = 0.0
        for f, w in self.halo.get(name, ()):
            env = state[f][0]
            if env > 0.0:
                halo += w * env
        halo = halo / (1.0 + 0.5 * halo)
        lit = halo > 0.004
        lean = self.SWAY * g * (math.sin(TWO_PI * t / 3.4 + self.phase_of[name]) + 0.4 * math.sin(TWO_PI * t / 1.26 + 2.0))
        cl, sl = math.cos(lean), math.sin(lean)
        mist = (0.5 + 0.34 * math.sin(0.52 * t) + 0.16 * math.sin(0.19 * t + 1.3)) * (0.35 + 0.65 * m) * 0.6
        tr, tg, tb = TREE_RIM
        mr, mg, mb = MIST
        hr, hg, hb = HALO[0] * 1.6, HALO[1] * 1.6, HALO[2] * 1.6
        col = [None] * self.size[name]
        for (pos, r, gg, b, rr, rg, rb, tree, cm, sm, catch, mistw, keep) in self.upper[name]:
            q = body + (1.0 - body) * keep
            r = r * q + rr * m
            gg = gg * q + rg * m
            b = b * q + rb * m
            if tree:
                c = cm * cl + sm * sl
                if c > 0.0:
                    k = tree * c * c * c * m
                    r += tr * k
                    gg += tg * k
                    b += tb * k
            if mistw:
                d = mistw * mist
                r += mr * d
                gg += mg * d
                b += mb * d
            if lit and catch:
                k = halo * catch
                q = 1.0 - 0.85 * k
                r = r * q + hr * k
                gg = gg * q + hg * k
                b = b * q + hb * k
            col[pos] = (r, gg, b)
        low = self.lower[name]
        if low:
            roll = 1.6 * t
            cr, sr = math.cos(roll), math.sin(roll)
            sin = math.sin
            for (pos, r, gg, b, rr, rg, rb, tree, cm, sm, catch, mistw, wr, wg, wb, lee, sx, cx, dew, dp) in low:
                e = m * (1.0 + 0.3 * sin(dew * t + dp)) if dew else m       # dew glistens
                s = 0.5 + 0.5 * (sx * cr - cx * sr)         # the crests roll front to rear
                w = g * s * s * s
                q = 1.0 - s
                q = (1.0 - g * lee * q * q * q) * body      # and the trough behind: the grass bent away
                r = r * q + rr * e + wr * w
                gg = gg * q + rg * e + wg * w
                b = b * q + rb * e + wb * w
                if tree:
                    c = cm * cl + sm * sl
                    if c > 0.0:
                        k = tree * c * c * c * m
                        r += tr * k
                        gg += tg * k
                        b += tb * k
                if mistw:
                    d = mistw * mist
                    r += mr * d
                    gg += mg * d
                    b += mb * d
                if lit and catch:
                    k = halo * catch
                    q = 1.0 - 0.85 * k
                    r = r * q + hr * k
                    gg = gg * q + hg * k
                    b = b * q + hb * k
                col[pos] = (r, gg, b)
        return col

    def _moon(self, name, sh):
        """The moon: on a fan the disc on its blades and the corona round it; on a
        cooler its ring the halo round the screen and its side the bright limb.
        A cloud's body dims each light as it passes, its edge lit by the moon first."""
        t, cl = sh['t'], sh['cloud']
        a1, a2 = TWO_PI * t / 26.0, TWO_PI * t / 41.0
        if cl is not None:
            c, depth, width, way, lining = cl
            xc = -1.4 + 2.8 * (c if way > 0 else 1.0 - c)
            lit = lining * math.exp(-(xc / 0.5) ** 2)
            lead = xc + way * 1.3 * width
        col = [None] * self.size[name]
        for pos, part, x, ang, share in self.moon_rows[name]:
            if part == 'disc':
                rgb = (MOON_DISC[0] * share, MOON_DISC[1] * share, MOON_DISC[2] * share)
            elif part == 'limb':
                k = 0.82 + 0.18 * share
                rgb = (MOON_DISC[0] * k, MOON_DISC[1] * k, MOON_DISC[2] * k)
            else:
                k = 1.0 + 0.15 * math.sin(ang - a1) + 0.1 * math.sin(2.0 * ang + a2)
                base = HALO_RING if part == 'ring' else CORONA
                rgb = (base[0] * k, base[1] * k, base[2] * k)
            if cl is not None:
                if lit > 0.004 and part != 'disc' and part != 'limb':
                    w = lit * math.exp(-((x - lead) / (0.6 * width)) ** 2)
                    rgb = (rgb[0] + (MOON_DISC[0] - rgb[0]) * w, rgb[1] + (MOON_DISC[1] - rgb[1]) * w,
                           rgb[2] + (MOON_DISC[2] - rgb[2]) * w)
                k = 1.0 - depth * math.exp(-((x - xc) / width) ** 2)
                rgb = (rgb[0] * k, rgb[1] * k, rgb[2] * k)
            col[pos] = rgb
        for pos, src in self.twins[name]:
            col[pos] = col[src]
        return col

    @staticmethod
    def _stars(stars, col, sh):
        t = sh['t']
        top = min(1.0, 0.7 * (1.0 + 0.35 * (1.0 - sh['moon'])))     # more of them with the moon covered
        sr, sg, sb = STAR
        for pos, mag, f1, f2, p1, p2 in stars:
            w = top * mag * (0.7 + 0.3 * math.sin(f1 * t + p1) * math.sin(f2 * t + p2))
            r, g, b = col[pos]
            col[pos] = (r + (sr - r) * w, g + (sg - g) * w, b + (sb - b) * w)

    def _meteor(self, name, col, sh):
        """A shooting star across the top of the case, when it is this tower's."""
        age, here, way = sh['star']
        if here != self.leader:
            return
        life = smoothstep(age / 0.05) * (1.0 - smoothstep((age - STAR_FLY + 0.1) / 0.3))
        if life <= 0.003:
            return
        span = self.front - self.rear + 260.0
        head = (self.front + 80.0 - span * age / STAR_FLY) if way > 0 else (self.rear - 180.0 + span * age / STAR_FLY)
        mr, mg, mb = METEOR
        top = self.lo + 0.7 * self.span
        for pos, p, show in self.sky_lights[name]:
            past = (p[0] - head) * way                # mm the head has gone past this light
            w = math.exp(-(past / 45.0) ** 2) if past > -60.0 else 0.0
            if past > 0.0:
                w = max(w, 0.55 * math.exp(-past / 140.0))        # its tail
            w *= life * show * smoothstep((p[1] - top) / (0.25 * self.span))
            if w > 0.003:
                r, g, b = col[pos]
                k = min(1.0, w)
                q = 1.0 - 0.8 * k
                col[pos] = (r * q + mr * k, g * q + mg * k, b * q + mb * k)

    def _swarm(self, name, col, state, extra):
        """The fireflies' own light on a device: each flash where it perches, its J
        climbing as it fades, and the light it leaves on the leaves, each laid over
        what is under it; and over them `extra`, a penlight's answers ({firefly:
        ((flash, kept, perch, how far through), ...)}), each from a perch of its own."""
        flies = self.flies
        for f in self.flies_of[name]:
            env, kept, before, spot, last, p = state[f]
            fly = flies[f]
            if before > 0.012 and fly.kind == 'swarm':
                self._left(col, fly.spots[last][1], before)      # what the flash before left where it sat
            if env > 0.003 or kept > 0.012:
                self._flash(col, fly, spot, env, kept, p)
            if extra is not None and f in extra:
                for env, kept, spot, p in extra[f]:
                    if env > 0.003 or kept > 0.012:
                        self._flash(col, fly, spot, env, kept, p)

    @staticmethod
    def _left(col, leave, held_):
        (a0r, a0g, a0b), (a1r, a1g, a1b) = AFTER
        for pos, w in leave:
            h = w * held_
            if h > 0.02:
                r, g, b = col[pos]
                v = AFTER_LEVEL * h
                col[pos] = (r + (a0r + (a1r - a0r) * h - r) * v, g + (a0g + (a1g - a0g) * h - g) * v,
                            b + (a0b + (a1b - a0b) * h - b) * v)

    def _flash(self, col, fly, spot, env, kept, p):
        """One flash of a firefly from one of its perches: its light `env`, what it
        has left `kept`, `p` of the way through it."""
        level = fly.level
        climb, leave = fly.spots[spot]
        # Dark again: only what it left, where its J ended. Until the J has ended (p 1) what
        # it leaves is still drawn along the J, as while it was lit, so nothing steps when
        # its light goes out; a far firefly (it has no `leave`) leaves nothing, lit or not.
        if env <= 0.003 and (p >= 1.0 or not leave):
            if leave:
                self._left(col, leave, kept * level)
            return
        if not leave:
            kept = 0.0
        fr, fg, fb = FLY
        xr, xg, xb = HOT[0] - fr, HOT[1] - fg, HOT[2] - fb
        (a0r, a0g, a0b), (a1r, a1g, a1b) = AFTER
        top = len(self.CLIMB) - 1
        y = 0.0 if p < 0.3 else ((p - 0.3) / 0.7) ** 1.2 * top     # the J: it holds, then climbs as it fades
        j = int(y)
        if j >= top:
            j = top - 1
        q = y - j
        for pos, w in climb:
            v = (w[j] + (w[j + 1] - w[j]) * q) * level
            r, g, b = col[pos]
            h = v * kept
            if h > 0.02:
                if h > 1.0:
                    h = 1.0
                u = AFTER_LEVEL * h
                r += (a0r + (a1r - a0r) * h - r) * u
                g += (a0g + (a1g - a0g) * h - g) * u
                b += (a0b + (a1b - a0b) * h - b) * u
            c = v * env
            if c > 0.003:
                if c > 1.0:
                    c = 1.0
                s = 1.6 * c
                if s > 1.0:
                    s = 1.0
                hot = 2.5 * c - 1.5                 # its hot middle: the last 0.4 of the core
                if hot < 0.0:
                    hot = 0.0
                k = 1.0 - 0.85 * c
                r = r * k + (fr + xr * hot) * s
                g = g * k + (fg + xg * hot) * s
                b = b * k + (fb + xb * hot) * s
            col[pos] = (r, g, b)

    def _card(self, name, col, sh, state, extra):
        """A graphics card: its three fans three fireflies close to the glass, each
        ring one light, its logos glow-worms breathing in the grass."""
        t = sh['t']
        base = NIGHT(0.86)
        body = (1.0 - 0.25 * (1.0 - sh['moon'])) * (1.0 - DARK * sh['peak']) * 0.8
        for part in range(len(col)):
            if part >= 3:
                k = 0.75 + 0.25 * math.sin(TWO_PI * t / 4.7 + part)
                col[part] = (WORM[0] * k, WORM[1] * k, WORM[2] * k)
            else:
                col[part] = (base[0] * body, base[1] * body, base[2] * body)
        (a0r, a0g, a0b), (a1r, a1g, a1b) = AFTER
        for f in self.flies_of[name]:
            env, kept, before = state[f][:3]
            if extra is not None and f in extra:
                for e, h, *_ in extra[f]:
                    env, kept = max(env, e), max(kept, h)
            fly = self.flies[f]                     # (a card fan is one light: an answer needs no perch of its own)
            pos = fly.spots[0][0][0][0]
            r, g, b = col[pos]
            h = min(1.0, max(kept, before))
            if h > 0.02:
                w = 0.6 * AFTER_LEVEL * h
                r += (a0r + (a1r - a0r) * h - r) * w
                g += (a0g + (a1g - a0g) * h - g) * w
                b += (a0b + (a1b - a0b) * h - b) * w
            c = fly.level * env
            if c > 0.003:
                k = 1.0 - 0.85 * c
                r, g, b = r * k + FLY[0] * c, g * k + FLY[1] * c, b * k + FLY[2] * c
            col[pos] = (r, g, b)


# -- this PC ---------------------------------------------------------------------------------

# Where this PC's fans and their lights are, in the case's millimetres. Each fan stands where
# the 3D page stands it, by the saved layout (fan-layout.json in the state folder, set on the
# page's mapper: a position in layout units and a turn in degrees, Euler XYZ as three.js turns
# it; case-fans.js layoutToCase and setCaseFanPose), read from where the page reads it, so a fan
# moved on the mapper moves here at the next theme switch. Each light sits round its ring at
# the ENGINE's angle, linkmap.py's (the ring datum measured on real fans, 120 degrees
# clockwise from the fan's up seen from its lit face and half a step on, the same on all twelve
# fans), which every kept theme is painted on. The page draws
# its lights at that angle only on the fans fan-layout.js calibrates (LED_FACE_DATUM: fan-2,
# fan-15, fan-18, 120 each, "the engine's ring datum"); on the other nine it draws them turned,
# which is the page's to mend, not the theme's. A QX's back rings are at their front rings'
# angles (linkmap's order, as the kept themes have them), so a light of a back ring sits
# right behind the one of the front ring with its number. LAYOUT_MM, LAYOUT_ORIGIN and PAGE_TURN
# are what is used when the layout cannot be read (tests/test_rig_firefly.py holds them alike).
LAYOUT_MM, LAYOUT_ORIGIN = 65.0, (0.0, 260.0, 0.0)     # case-fans.js MM_PER_LAYOUT_UNIT, CASE_LAYOUT_ORIGIN
# Each fan's turn on the stage, for when there is no saved layout: (rotation in degrees, Euler XYZ);
# the middles are looks.FAN_MM.
PAGE_TURN = {1: (0, 90, 0), 14: (0, 90, 0), 16: (0, 90, 0), 17: (0, 90, 0), 2: (0, 0, 0), 4: (0, 0, 0), 6: (0, 0, 0),
             13: (0, 0, 0), 15: (0, 0, 0), 18: (0, 0, 0), 3: (-90, 0, 0), 5: (-90, 0, 0)}


def saved_layout(path=None):
    """The page's saved layout of this PC's fans ({'fan-1': (middle in case mm, rotation in
    degrees)}, ...), or None when it is not there or not whole."""
    import json
    from pathlib import Path
    from ...map.linkmap import STRAND_ORDER
    if path is None:
        from ...engine.state import STATE_DIR
        path = STATE_DIR / 'fan-layout.json'
    try:
        held = json.loads(Path(path).read_text(encoding='utf-8'))
        fans = held['fans'] if held.get('version') == 2 else None
        out = {}
        for ch in STRAND_ORDER:
            pose = fans[f'fan-{ch}']
            p, r = [float(v) for v in pose['position']], [float(v) for v in pose['rotation']]
            if len(p) != 3 or len(r) != 3 or not all(math.isfinite(v) and abs(v) <= 10000 for v in p + r):
                return None
            out[f'fan-{ch}'] = (tuple(v * LAYOUT_MM + o for v, o in zip(p, LAYOUT_ORIGIN)), tuple(r))
        return out
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _turned(rotation):
    """A fan's own right (+X) and up (+Y) in the case, after the page's Euler XYZ turn."""
    a, b, c = (math.radians(v) for v in rotation)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    # three.js 'XYZ': Rx Ry Rz; its first two columns
    right = (cb * cc, ca * sc + sa * sb * cc, sa * sc - ca * sb * cc)
    up = (-cb * sc, ca * cc - sa * sb * sc, sa * cc + ca * sb * sc)
    return right, up


def this_lights(layout=None):
    """This PC's twelve fans as a mapped machine's lights (rig.Light), in the order of
    the hub's strand (Led.i), each light where it is in the case's millimetres (+X front,
    +Y up, +Z the glass side): each fan where the saved layout stands it and turned as it
    turns it (`layout`, saved_layout(); looks.FAN_MM and PAGE_TURN when there is none),
    each light round its ring at linkmap's angle (Led.angle, the engine's ring datum) in
    the fan's own plane, its right and up as its lit face is seen. The QX140s and the front
    LX140s are 140 across, the floor's two LX-R 120 (case-fans.js CASE_MOUNTS)."""
    from ...map.linkmap import FAN_LEDS, FANS, STRAND_ORDER
    from ..looks import FAN_MM
    from ..rig import Light
    if layout is None:
        layout = saved_layout()
    if layout is None:
        layout = {f'fan-{ch}': (FAN_MM[ch], PAGE_TURN[ch]) for ch in STRAND_ORDER}
    size = {ch: (120.0 if ch in (3, 5) else 140.0) for ch in FANS}
    out = []
    for ch in STRAND_ORDER:
        name, kind = f'fan-{ch}', FANS[ch][1]
        c, rotation = layout[name]
        u, v = _turned(rotation)
        k = size[ch] / 120.0
        segs = ((0, 12, 54.0, 1), (12, 12, 54.0, -1), (24, 6, 18.3, 1), (30, 4, 18.3, -1)) if kind == 'qx' \
            else ((0, 12, 55.4, 1), (12, 6, 18.3, 1))
        for led in FAN_LEDS[ch]:
            for ring, (start, count, radius, face) in enumerate(segs):
                if start <= led.idx < start + count:
                    break
            r = radius * k
            s, co = math.sin(led.angle), math.cos(led.angle)
            at = tuple(round(c[q] + r * (s * u[q] + co * v[q]), 3) for q in range(3))
            out.append(Light(name, kind, ring, led.idx - start, at, face))
    return tuple(out)


_THIS = {}          # this PC's grove, made once for each layout: a Look keeps nothing between frames, so every Scene shares it


def this_look():
    """Look(this_lights(), leader=True), made the first time it is asked for (about
    8 ms) and shared after, so a theme switch on the frame thread costs no more. Made
    again when the page's saved layout has changed since (a fan moved on the mapper)."""
    try:
        from ...engine.state import STATE_DIR
        st = (STATE_DIR / 'fan-layout.json').stat()
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp = None
    if _THIS.get('stamp', ()) != stamp or 'look' not in _THIS:
        _THIS.clear()
        _THIS.update(look=Look(this_lights(), leader=True), stamp=stamp)
    return _THIS['look']


class Scene:
    """The firefly theme on this PC, for the engine (anims.py's interface):
    render(frame, t, dt) for the fans and render_<light> for the desk.

    The fans are this PC's grove, lit by Look(this_lights(), leader=True). The
    desk is the near meadow at the owner's hands, on the same clock (frame.show):
    the keyboard's keys are the grass, its bar the far tree line under the sky's
    glow with fireflies glinting in it far off; the mouse a firefly on a leaf by
    the hand, its flash gliding back to front over a dewdrop; the stand a tuft of
    grass with a firefly down in the grass round its foot; the mousepad the
    meadow's edge, lit by the swarm's light as it flashes; the dial rings tufts
    round the knobs, a firefly in each; the deck's keys a dark patch of meadow
    three fireflies hop about. Every one of them is in this grove's step, a beat
    behind the case, and at the peak in its trains with the rest.

    The four Corsair logos (the keyboard's bar, the mouse's palm, the stand's
    post, the pad's hub) are one voice, the same colour at the same moment
    (logo): one firefly in four places that keeps the beat, flashing with this
    grove, with the other grove too while the two answer each other, and in the
    trains at the peak (baked into the theme's own music, with no clock of their
    own).

    The knobs: a press is a penlight the meadow answers, the desk first and then
    the case (the light comes back at DESK_MPS); a turn rustles the grass round
    the knob, startles fireflies up out of it and one rides under the finger;
    the right ring's wind blows as hard as the fans are set to. They are this
    PC's own: the other PC cannot hear them, and an answer never moves a
    firefly's clock, so the groves stay in step."""

    palette = staticmethod(FIREFLY_PALETTE)     # what the deck's screen, the strip and the board take
    RAM = ((0x00, 0x8C, 0x28), (0x9C, 0xFF, 0x10))        # leaf, firefly (the RAM keeps anims.Firefly's)

    DESK_LATE = 0.10        # cycles the desk's fireflies flash after the case's: a beat behind
    DESK_MPS = 1.4          # m/s: a penlight's answer comes back from the meadow
    ANSWER_REACT = 0.3      # s before the nearest answers
    ANSWER_KEEP = 7.0       # s a press is remembered for its answers
    ANSWER_MOST = 4         # answers drawn at once at the most (the newest): a knob pressed again and again
    KB_LEVEL = 0.7          # the keyboard's grass, kept down: it is night
    KB_ROWS = (0.44, 0.60, 0.71, 0.81, 0.90, 1.0)       # each row's place in the night: the F row the tree line
    KB_PATCH = ((2.2, 3.4), (5.4, 2.0), (8.4, 4.3), (11.0, 2.2), (13.4, 3.8), (15.8, 2.6))
    KB_STRAY = (4.6, 1.5)   # keys a key firefly strays in its patch, along and across
    KB_GLIDE = 0.9          # keys a second it drifts while lit
    KB_FAR = (3.1, 9.1, 15.0)           # the bar's far fireflies, in key widths along it
    RING_WIND = (0.7, 1.8)  # rad/s round a ring, and more in a full gust
    KEY_GRASS = ((0.0, 24.0, 14.0), (8.0, 30.0, 6.0))   # the deck keys by row: under the LCD, above the theme keys
    KEY_SHEEN = (0.0, 15.0, 0.0)
    KEY_RISE = 0.15         # s a key's soft flash rises (the case's: 0.11): the deck's painter keeps up
    KEY_BLINK = (0.16, 0.40, 2.0)       # a key's blink in a train: s rising, s long (the deck takes 60 writes a second, so a blink that falls in 0.24 s keeps its steps small)
    PAD_TAUS = ((0.16, 0.24), (0.09, 0.12))     # s: the swarm's light smoothed twice on its way to the rim, the end
    # The logos' flash rises a little slower than the case's, the same on all four: the pad takes 40 frames a second
    LOGO_FLASH = (0.14, FLASH_T, 2.2)   # the soft flash: s rising (the case's: 0.11), s long, how it falls
    LOGO_BLINK = (0.12, 0.27, 2.0)      # a pulse of a train: s rising (the case's: 0.09), s long (0.20), how it falls
    LOGO_LATE = 0.03        # s: what a flash leaves comes up that much later, with the logo's own top

    def __init__(self):
        from ...devices import mm700, st100
        from ..anims import DECK_KEYS, KeyPainter
        from ..looks import PLACES, RING_ANGLE, travel
        from ...devices.nightsword import FRONT, LOGO, REAR, SCROLL
        self._st100, self._mm700, self._travel = st100, mm700, travel
        self._mouse = (FRONT, SCROLL, LOGO, REAR)
        self._ring_angle = RING_ANGLE
        self.look = this_look()
        self.spans = {}
        for i, light in enumerate(self.look.lights):
            a, b = self.spans.get(light.device, (i, i))
            self.spans[light.device] = (min(a, i), max(b, i) + 1)
        # the desk's fireflies, each in the grove's step a beat behind: (place it is
        # answered from, its firefly)
        desk = {}
        for name, n, where in (('kb', 6, 'keys'), ('mouse', 1, 'mouse'), ('stand', 2, 'stand'),
                               ('rings', 2, 'rings'), ('deck', 3, 'keys')):
            desk[name] = tuple(Fly(_crc('desk-' + name) * 16 + j, None, name, 'desk',
                                   self.DESK_LATE + 0.05 * hashf(_crc(name) + j, 6)) for j in range(n))
        self.desk = desk
        self.kb_far = tuple(Fly(_crc('desk-bar') * 16 + j, None, 'kb', 'far', self.DESK_LATE + 0.08)
                            for j in range(len(self.KB_FAR)))
        # how long a penlight's light takes to each firefly of the case, and to the desk's
        self.reach = tuple(self.ANSWER_REACT + travel('rings', fly.home) / self.DESK_MPS if fly.home is not None else 9.0
                           for fly in self.look.flies)
        self.desk_reach = {name: self.ANSWER_REACT + travel('rings', place) / self.DESK_MPS
                           for name, place in (('kb', 'keys'), ('mouse', 'mouse'), ('stand', 'stand'),
                                               ('rings', 'rings'), ('deck', 'keys'), ('pad', 'pad-right'))}
        self.presses = []       # show times of the knobs' presses lately: this PC's own
        self.keys = KeyPainter()
        self.deck_keys = DECK_KEYS
        self.ring_wind = [0.0, 1.9]
        self.flickers = []      # [age, ring, angle, life]: fireflies startled up out of a ring
        self._perches = {}      # (key firefly, beat) -> its perch on the keys
        self._pad_lit = ([0.0, 0.0], [0.0, 0.0])      # the swarm's light on its way to the pad's rim and its end
        self._sh = None

    # -- the clock, shared by the fans and the desk within one frame ---------------------------
    def shared(self, show):
        sh = self._sh
        if sh is None or sh['t'] != show:
            sh = self._sh = self.look.shared(show)
        return sh

    def desk_flash(self, fly, sh):
        """A desk firefly at the shared moment: (flash, kept, before, its beat, how
        far through its flash), on the leader's clock a beat behind."""
        s_in = sh['s_in']
        th = sh['beat'] - fly.late * (1.0 - sh['peak'])
        if s_in < 1.0:
            th += (1.0 - s_in) * STRAY * math.asin(0.98 * math.sin(fly.rate * sh['t'] + fly.turn))
        k = math.floor(th)
        a = (th - k) * P0
        cache = sh['pulses']
        n = cache.get(k)
        if n is None:
            n = cache[k] = pulses(k)
        m = cache.get(k - 1)
        if m is None:
            m = cache[k - 1] = pulses(k - 1)
        return train(a, n), held(a, n), held(a + P0, m), k, min(1.0, a / train_len(n)), a, n

    def answers(self, show, reach):
        """The penlight's answers that have come `reach` s after the latest presses, at
        show time `show`: [(flash, kept, which press as a number for its perch, s since
        it came)], the newest first, every one whose light still shows (ANSWER_MOST at
        the most), so a press soon after another never wipes what the first one's answer
        left. An answer is a soft flash of its own, from a perch of its own: it never
        moves a firefly's clock."""
        out = []
        for tp in reversed(self.presses):
            a = show - tp - reach
            if 0.0 < a < HELD_END:
                out.append((train(a, 1), held(a, 1), -1 - int(round(tp * 100.0)) % 1000003, a))
                if len(out) == self.ANSWER_MOST:
                    break
        return out

    # -- the four Corsair logos: one voice ---------------------------------------------------------
    def logo(self, sh):
        """The one colour of the four Corsair logos (the keyboard's bar, the mouse's palm,
        the stand's post, the pad's hub) at the shared moment: one firefly in four places,
        which keeps the beat the swarm strays from. It flashes on this grove's own beat
        (shared's `beat`) with nothing added, no straying, no lateness and no wave to wait
        for: alone while the swarm is scattered, and as this grove falls into step its wave
        rolls out from the logos' flash. As the groves find their step (s_in) it flashes on
        the other grove's beat too, so while the two towers answer each other across the
        room the logos on the desk between them flash with each; the two flashes close up
        as the groves pull together, are one when the room is whole, and at the peak are
        the trains every firefly flashes in. Between flashes a glow-worm's glow (WORM),
        dimmed as the night is (a cloud over the moon, the dark between a train's pulses),
        never out. This tower's shooting star glints on all four as it does on the mouse's
        wheel, and a penlight is answered by all four at once. Worked out from the show
        time alone (and this PC's presses), so the four agree however often each is drawn;
        the same numbers go to all four."""
        col = sh.get('logo')
        if col is not None:
            return col
        cache = sh['pulses']
        env = kept = 0.0
        # this grove's beat, and the other grove's as far as the groves are in step with themselves
        for th, share in ((sh['beat'], 1.0), (sh['t'] / P0 - APART * (1.0 - sh['s_all']), sh['s_in'])):
            k = math.floor(th)
            a = (th - k) * P0
            n = cache.get(k)
            if n is None:
                n = cache[k] = pulses(k)
            m = cache.get(k - 1)
            if m is None:
                m = cache[k - 1] = pulses(k - 1)
            if n > 1:           # a train: each pulse begun with the case's
                i = int(a / TRAIN_GAP)
                e = sum(flash(a - j * TRAIN_GAP, *self.LOGO_BLINK) for j in (i - 1, i) if 0 <= j < n)
            else:
                e = flash(a, *self.LOGO_FLASH)
            env = max(env, share * e)
            kept = max(kept, share * held(a - self.LOGO_LATE, n), share * held(a + P0 - self.LOGO_LATE, m))
        if self.presses:
            for *_, a in self.answers(sh['t'], self.desk_reach['kb']):       # each a soft flash of its own, as the beat's
                env, kept = max(env, flash(a, *self.LOGO_FLASH)), max(kept, held(a - self.LOGO_LATE, 1))
        q = (1.0 - 0.25 * (1.0 - sh['moon'])) * (1.0 - DARK * sh['peak'])       # the night's own light (Look._night)
        r, g, b = WORM[0] * q, WORM[1] * q, WORM[2] * q
        h = min(1.0, kept)                          # what the flash left, as on the leaves
        u = AFTER_LEVEL * h
        r += (AFTER[0][0] + (AFTER[1][0] - AFTER[0][0]) * h - r) * u
        g += (AFTER[0][1] + (AFTER[1][1] - AFTER[0][1]) * h - g) * u
        b += (AFTER[0][2] + (AFTER[1][2] - AFTER[0][2]) * h - b) * u
        col = (r + (HOT[0] - r) * env, g + (HOT[1] - g) * env, b + (HOT[2] - b) * env)     # a logo is one light: all of it the flash's hot middle
        star = sh['star']
        if star is not None and star[1]:
            # (rising over 0.28 s: round the hue wheel one channel moves fast, and the pad takes 40 frames a second)
            w = 0.85 * smoothstep((star[0] - 0.3) / 0.28) * (1.0 - smoothstep((star[0] - 0.6) / 0.35))
            if w > 0.0:
                col = hue_lerp(col, METEOR, w)      # green to blue-white round the wheel, never through grey
        sh['logo'] = col
        return col

    # -- the fans --------------------------------------------------------------------------------
    def render(self, frame, t, dt):
        show = frame.show
        sh = self.shared(show)
        for dial in frame.dials:
            if dial.pressed == 0.0:             # 0.0 on the frame of the press
                self.presses.append(show)
        if self.presses and show - self.presses[0] > self.ANSWER_KEEP:
            self.presses = [tp for tp in self.presses if show - tp <= self.ANSWER_KEEP]
        look = self.look
        state = look.states(look.order, sh)
        extra = None
        if self.presses:
            extra = {}
            for f, reach in enumerate(self.reach):
                got = self.answers(show, reach)
                if got:
                    extra[f] = tuple((env, kept, look.flies[f].perch(press), min(1.0, a / FLASH_T)) for env, kept, press, a in got)
        buf = frame.buf
        for name in look.order:
            a, b = self.spans[name]
            buf[a:b] = look.device(name, sh, state, extra)

    # -- the desk: the near meadow ---------------------------------------------------------------
    def desk_states(self, sh):
        """Every desk firefly's flash at the shared moment, worked out once a frame:
        {name: (each of its fireflies' desk_flash)}; the penlight's answers there in desk_answers."""
        got = getattr(self, '_ds', None)
        if got is not None and got[0] == sh['t']:
            return got[1]
        show, out, answers = sh['t'], {}, {}
        for name, flies in self.desk.items():
            answers[name] = self.answers(show, self.desk_reach[name]) if self.presses else []
            out[name] = tuple(self.desk_flash(fly, sh) for fly in flies)
        self._ds = (show, out, answers)
        return out

    def desk_answers(self, sh):
        """The penlight's answers at each desk light now (Scene.answers): {name: [...]}."""
        self.desk_states(sh)
        return self._ds[2]

    def render_kb(self, frame, t, dt):
        """The keyboard: the grass at the hands, the F row the tree line catching the
        moon, the wind's crests combing the rows; the bar the far tree line under
        the sky's glow, with fireflies glinting far off in it; seven fireflies in
        the grass, each keeping to its patch, in the grove's step. The logo in the
        bar's middle is the four logos' one voice (logo), laid last."""
        from ..kb_looks import BAR, BAR_PITCH, LOGO, ROWS, W, bar_spot, spot
        kb = frame.kb
        sh = self.shared(frame.show)
        show, m, g = sh['t'], sh['moon'], sh['gust']
        body = 1.0 - DARK * sh['peak']
        cl = sh['cloud']
        if cl is not None:
            c, depth, _, way, _ = cl
            veil = 1.0 - depth * math.exp(-((c - 0.5) / 0.25) ** 2)
            xs0 = (W + 13.6) * (c if way > 0 else 1.0 - c) - 6.8          # its shadow crossing the board
            dim = 0.45 * depth / 0.7
        else:
            veil, dim, xs0 = 1.0, 0.0, 0.0
        rows = getattr(self, '_kb_rows', None)
        if rows is None:
            rows = self._kb_rows = tuple(tuple(v * self.KB_LEVEL for v in NIGHT(p)) for p in self.KB_ROWS)
        tr, tg, tb = TREE_RIM
        wr, wg, wb = WIND
        exp, sin = math.exp, math.sin
        for (y, xs, slots), (r, g0, b) in zip(ROWS, rows):
            move = (0.55 + 0.9 * y / 6.5) * g
            phase = 0.42 * y - 1.6 * show
            trees = y < 1.0
            rq, gq, bq = (r, g0, b) if trees else (r * body, g0 * body, b * body)
            for x, slot in zip(xs, slots):
                k = 1.0 - dim * exp(-((x - xs0) / 3.4) ** 2) if dim else 1.0
                if trees:
                    w = 0.55 * veil * exp(-((x - W / 2) / 5.0) ** 2)
                    kb[slot] = ((rq + tr * w) * k, (gq + tg * w) * k, (bq + tb * w) * k)
                else:
                    s = 0.5 + 0.5 * sin(0.5 * x + phase)
                    w = move * s * s * s
                    kb[slot] = ((rq + wr * w) * k, (gq + wg * w) * k, (bq + wb * w) * k)
        # the bar: the far tree line, the sky's glow over it brightest in the middle
        sky = NIGHT(0.34)
        mid = len(BAR) // 2
        for i, (slot, x) in enumerate(BAR):
            w = (1.0, 0.6, 0.3, 0.12)[abs(i - mid)] * veil
            k = 1.0 - 0.6 * dim * exp(-((x - xs0) / 3.4) ** 2) if dim else 1.0
            kb[slot] = ((sky[0] + SKY_GLOW[0] * w) * k, (sky[1] + SKY_GLOW[1] * w) * k, (sky[2] + SKY_GLOW[2] * w) * k)
        for fly, x in zip(self.kb_far, self.KB_FAR):
            env, kept, *_ = self.desk_flash(fly, sh)
            if env > 0.004:
                bar_spot(kb, x, FAR, 0.6 * env, 0.55)
        star = sh['star']
        if star is not None and star[1]:
            age = star[0] - 0.3                     # the case's star, crossing the bar a moment later
            if 0.0 < age < 0.95:
                p = age / 0.62
                x = (p if star[2] > 0 else 1.0 - p) * (W + 2.0 * BAR_PITCH) - BAR_PITCH
                life = smoothstep(age / 0.07) * (1.0 - smoothstep((age - 0.62) / 0.3))
                bar_spot(kb, x, METEOR, 0.95 * life, 0.6)
        # the swarm in the grass, and over it a penlight's answer, each flash from a perch of its own
        ans = self.desk_answers(sh)['kb']
        for fly, patch, (env, kept, before, k, p, a, n) in zip(self.desk['kb'], self.KB_PATCH, self.desk_states(sh)['kb']):
            if before > 0.05:
                x, y, way = self.kb_perch(fly, patch, k - 1)
                last = sh['pulses'].get(k - 1) or pulses(k - 1)
                spot(kb, x + self.KB_GLIDE * way * train_len(last), y, AFTER[0], 0.34 * before, 0.5, 0.5)
            layers = ((env, kept, k, a, n),) + tuple((e, h, press, aa, 1) for e, h, press, aa in ans)
            for env, kept, beat, a, n in layers:
                if env <= 0.004 and kept <= 0.05:
                    continue
                x, y, way = self.kb_perch(fly, patch, beat)
                x += self.KB_GLIDE * way * min(a, train_len(n))
                if kept > 0.05:
                    fresh = 1.0 if env > 0.004 else min(1.0, kept)
                    spot(kb, x, y, tuple(a0 + (a1 - a0) * fresh for a0, a1 in zip(*AFTER)), 0.34 * kept, 0.5, 0.5)
                if env > 0.004:
                    spot(kb, x, y, HALO, 0.42 * env, 0.66, 0.66)
                    spot(kb, x, y, HOT, env, 0.34, 0.34)
        kb[LOGO] = self.logo(sh)

    def kb_perch(self, fly, patch, beat):
        """Where a key firefly flashes from in a beat, on a key of its patch, and
        which way it drifts: worked out once a beat (this PC's own memory)."""
        got = self._perches.get((fly.id, beat))
        if got is None:
            from ..kb_looks import key_near
            sx, sy = self.KB_STRAY
            x, y = key_near(patch[0] + (hashf(fly.id, beat) - 0.5) * sx, patch[1] + (hashf(fly.id + 1, beat) - 0.5) * sy)
            got = (x, y, 1.0 if hashf(fly.id + 2, beat) < 0.5 else -1.0)
            if len(self._perches) > 64:
                self._perches.clear()
            self._perches[(fly.id, beat)] = got
        return got

    def render_mouse(self, frame, t, dt):
        """The mouse: a firefly on a leaf by the hand. The front and back are grass
        combed by the wind, the wheel a dewdrop catching the moon, and the
        firefly's flash glides from the back to the front over them. The palm's
        logo is the four logos' one voice (logo), laid last."""
        FRONT, SCROLL, LOGO, REAR = self._mouse
        ms = frame.mouse
        sh = self.shared(frame.show)
        show, m, g = sh['t'], sh['moon'], sh['gust']
        body = 1.0 - DARK * sh['peak']
        grass = NIGHT(0.92)
        for i, xp in ((FRONT, 0.0), (REAR, 1.2)):
            s = 0.5 + 0.5 * math.sin(xp - 1.6 * show)
            w = g * s * s * s
            ms[i] = (grass[0] * 0.85 * body + WIND[0] * w, grass[1] * 0.85 * body + WIND[1] * w,
                     grass[2] * 0.85 * body + WIND[2] * w)
        leaf = NIGHT(0.8)
        ms[LOGO] = (leaf[0] * 0.45 * body, leaf[1] * 0.45 * body, leaf[2] * 0.45 * body)
        k = m * (0.2 + 0.05 * math.sin(TWO_PI * show / 5.3))         # the dewdrop
        ms[SCROLL] = (MOON_DISC[0] * k, MOON_DISC[1] * k, MOON_DISC[2] * k)
        star = sh['star']
        if star is not None and star[1]:
            w = 0.85 * smoothstep((star[0] - 0.45) / 0.07) * (1.0 - smoothstep((star[0] - 0.6) / 0.35))
            if w > 0.0:
                r, g0, b = ms[SCROLL]
                ms[SCROLL] = (r + (METEOR[0] - r) * w, g0 + (METEOR[1] - g0) * w, b + (METEOR[2] - b) * w)
        env, kept, before, k, p, a, n = self.desk_states(sh)['mouse'][0]
        ans = self.desk_answers(sh)['mouse']
        layers = ((env, before, a, n),) + tuple((e, 0.0, aa, 1) for e, h, press, aa in ans)
        for env, before, a, n in layers:
            if env <= 0.004 and held(a, n) <= 0.02 and before <= 0.02:
                continue
            length = train_len(n)
            x = REAR - 2.6 * min(1.0, a / length) ** 1.4         # back to front as it glows
            for i in range(4):
                # what it left where it passed: its light there when it went by, ebbing
                passed = length * min(1.0, max(0.0, (REAR - i) / 2.6)) ** (1.0 / 1.4)
                h = max(held(a - passed, n), before * (1.0 if i == FRONT else 0.4))
                w = env * math.exp(-(i - x) ** 2 / (2 * 0.55 ** 2))
                r, g0, b = ms[i]
                if h > 0.02:
                    u = AFTER_LEVEL * h
                    r += (AFTER[0][0] + (AFTER[1][0] - AFTER[0][0]) * h - r) * u
                    g0 += (AFTER[0][1] + (AFTER[1][1] - AFTER[0][1]) * h - g0) * u
                    b += (AFTER[0][2] + (AFTER[1][2] - AFTER[0][2]) * h - b) * u
                if w > 0.003:
                    r, g0, b = r + (FLY[0] - r) * w, g0 + (FLY[1] - g0) * w, b + (FLY[2] - b) * w
                ms[i] = (r, g0, b)
        ms[LOGO] = self.logo(sh)

    def render_stand(self, frame, t, dt):
        """The headset stand: a tuft of grass. The band round its foot is the
        grass, darker at the back, a crest of wind running round it and a cloud's
        shadow crossing it, and a firefly lives down in the grass round the foot.
        The logo high on the post is the four logos' one voice (logo), laid last
        (the firefly that sits there, at the tip of the stem, gives way to it)."""
        st100 = self._st100
        st = frame.stand
        sh = self.shared(frame.show)
        show, g = sh['t'], sh['gust']
        body = 1.0 - DARK * sh['peak']
        band = getattr(self, '_band', None)
        if band is None:
            band = []
            for led, tuft in zip(st100.BAND, (0.85, 1.05, 0.8, 1.1, 0.9, 1.12, 0.82, 1.0)):
                a = TWO_PI * st100.ANGLE[led]
                x, y = math.sin(a), -math.cos(a)
                grass = NIGHT(0.5 + 0.24 * (1.0 + y))
                band.append((led, x, y, tuple(v * tuft for v in grass)))
            band = self._band = tuple(band)
        turn = blown(show)
        cw, sw = math.cos(turn), math.sin(turn)
        cl = sh['cloud']
        if cl is not None:
            c, depth, _, way, _ = cl
            xs = 3.0 * (c if way > 0 else 1.0 - c) - 1.5
            dim = 0.5 * depth / 0.7
        else:
            dim = xs = 0.0
        for led, x, y, (r, g0, b) in band:
            s = 0.5 + 0.5 * (x * sw - y * cw)               # the crest, clockwise from above
            w = g * s * s * s
            k = (1.0 - dim * math.exp(-((x - xs) / 0.6) ** 2)) * body if dim else body
            st[led] = (r * k + WIND[0] * w, g0 * k + WIND[1] * w, b * k + WIND[2] * w)
        tip = NIGHT(0.62)
        st[st100.LOGO] = (tip[0] * 0.35, tip[1] * 0.35, tip[2] * 0.35)
        (env, kept, before, k, p, a, n), low = self.desk_states(sh)['stand']
        ans = self.desk_answers(sh)['stand']
        for e, h, *_ in ans:
            env, kept = max(env, e), max(kept, h)
        r, g0, b = st[st100.LOGO]                           # the firefly at the tip of the stem
        h = max(kept, before)
        if h > 0.02:
            u = AFTER_LEVEL * min(1.0, h)
            r += (AFTER[0][0] + (AFTER[1][0] - AFTER[0][0]) * h - r) * u
            g0 += (AFTER[0][1] + (AFTER[1][1] - AFTER[0][1]) * h - g0) * u
            b += (AFTER[0][2] + (AFTER[1][2] - AFTER[0][2]) * h - b) * u
        if env > 0.003:
            w = 0.95 * env
            r, g0, b = r + (FLY[0] - r) * w, g0 + (FLY[1] - g0) * w, b + (FLY[2] - b) * w
        st[st100.LOGO] = (r, g0, b)
        env, kept, before, k, p, a, n = low                 # the one in the grass, gliding a little round
        fly = self.desk['stand'][1]
        leds = st100.BAND
        count = len(leds)
        layers = ((k - 1, 0.0, before, 1.0), (k, env, kept, p))
        layers += tuple((press, e, h, min(1.0, aa / FLASH_T)) for e, h, press, aa in ans)
        for beat, e, h, q in layers:
            if e <= 0.003 and h <= 0.02:
                continue
            way = 1.0 if hashf(fly.id + 3, beat) < 0.5 else -1.0
            at = count * (hashf(fly.id, beat) + way * 0.14 * q ** 1.4)
            for i, led in enumerate(leds):
                d = (i - at) % count
                if d > count / 2:
                    d -= count
                d *= d
                w = math.exp(-d / 0.4) + 0.3 * math.exp(-d / 3.5)
                r, g0, b = st[led]
                v = h * min(1.0, w)
                if v > 0.02:
                    u = AFTER_LEVEL * v
                    r += (AFTER[0][0] + (AFTER[1][0] - AFTER[0][0]) * v - r) * u
                    g0 += (AFTER[0][1] + (AFTER[1][1] - AFTER[0][1]) * v - g0) * u
                    b += (AFTER[0][2] + (AFTER[1][2] - AFTER[0][2]) * v - b) * u
                v = e * min(1.0, w)
                if v > 0.003:
                    r, g0, b = r + (FLY[0] - r) * v, g0 + (FLY[1] - g0) * v, b + (FLY[2] - b) * v
                st[led] = (r, g0, b)
        st[st100.LOGO] = self.logo(sh)

    def render_pad(self, frame, t, dt):
        """The mousepad: the meadow's edge on the ground, combed by the wind and
        shaded by a cloud, lit by the desk's fireflies as they flash: a faint
        shimmer while they are scattered, the whole rim at once at the peak. The
        logo on its hub is the four logos' one voice (logo)."""
        mm700 = self._mm700
        pad = frame.pad
        sh = self.shared(frame.show)
        show, g = sh['t'], sh['gust']
        body = 1.0 - DARK * sh['peak']
        states = self.desk_states(sh)
        answers = self.desk_answers(sh)
        lit = sum(max([s[0]] + [e for e, *_ in answers[name]]) for name, flies in states.items() for s in flies)
        lit = 2.4 * lit / sum(len(f) for f in states.values())
        glows = []
        for stages, taus in zip(self._pad_lit, self.PAD_TAUS):     # smoothed twice on its way: a swell, not a blink
            x = lit
            for i, tau in enumerate(taus):
                stages[i] = x = x + (stages[i] - x) * math.exp(-dt / tau)
            glows.append(x)
        cl = sh['cloud']
        if cl is not None:
            c, depth, _, way, _ = cl
            u = c if way > 0 else 1.0 - c
            dim = 0.5 * depth / 0.7
        else:
            dim = u = 0.0
        grass = NIGHT(0.95)
        for led, xp, tuft, shadow, glow in ((mm700.EDGE, 0.0, 1.25, 0.45, 1.25 * glows[0]), (mm700.RIGHT, 1.1, 1.4, 0.65, 1.1 * glows[1])):
            s = 0.5 + 0.5 * math.sin(xp - 1.6 * show)
            w = g * s * s * s
            k = tuft * body * ((1.0 - dim * math.exp(-((u - shadow) / 0.25) ** 2)) if dim else 1.0)
            col = (grass[0] * k + WIND[0] * w, grass[1] * k + WIND[1] * w, grass[2] * k + WIND[2] * w)
            if glow > 0.004:
                q = min(0.9, glow)
                col = (col[0] + (FLY[0] - col[0]) * q, col[1] + (FLY[1] - col[1]) * q, col[2] + (FLY[2] - col[2]) * q)
            pad[led] = col
        pad[mm700.LOGO] = self.logo(sh)

    def render_rings(self, frame, t, dt, dials):
        """The dial rings: a tuft of grass round each knob, a crest of wind running
        round it (on the right one as hard as the fans are set to blow), a firefly
        in each in the grove's step. A turn rustles the grass, startles fireflies up
        and one rides under the finger; a press flashes them all at once: the
        penlight the meadow then answers."""
        rings = frame.rings
        sh = self.shared(frame.show)
        show, g = sh['t'], sh['gust']
        grass = getattr(self, '_ring_grass', None)
        if grass is None:
            grass = []
            for tufts in ((0.9, 1.1, 0.85, 1.05), (1.05, 0.85, 1.1, 0.9)):
                ring = []
                for a, tuft in zip(self._ring_angle, tufts):
                    x, y = math.sin(TWO_PI * a), -math.cos(TWO_PI * a)
                    c = NIGHT(0.5 + 0.24 * (1.0 + y))
                    ring.append((a, x, y, tuple(v * tuft for v in c)))
                grass.append(tuple(ring))
            grass = self._ring_grass = tuple(grass)
        states = self.desk_states(sh)['rings']
        ans = self.desk_answers(sh)['rings']
        for e, (dial, ring) in enumerate(zip(dials, grass)):
            blow = 1.0 if e == 0 else 0.4 + 1.6 * dial.level
            wind = self.ring_wind[e] = (self.ring_wind[e] + dt * (0.7 + 1.8 * g) * blow) % TWO_PI
            cw, sw = math.cos(wind), math.sin(wind)
            rustle = min(1.0, g + 1.5 * dial.stir)
            env, kept, before, k, p, a, n = states[e]
            fly = self.desk['rings'][e]
            layers = []                             # (where round the ring, its flash, what it left)
            for beat, e2, h2, q in ((k - 1, 0.0, before, 1.0), (k, env, kept, p)) + (
                    tuple((press, e, h, min(1.0, aa / FLASH_T)) for e, h, press, aa in ans)):
                if e2 > 0.003 or h2 > 0.02:
                    way = 1.0 if hashf(fly.id + 3, beat) < 0.5 else -1.0
                    layers.append((hashf(fly.id, beat) + way * 0.14 * q ** 1.4, e2, h2))
            burst = 0.95 * glow(dial.pressed / FLASH_T) if dial.pressed is not None and dial.pressed < FLASH_T else 0.0
            if (dial.stir > 0.0 and len(self.flickers) < 4
                    and hashf(int(t * 1000.0), e) < 6.0 * dial.stir * min(1.0, 2.0 * abs(dial.spin)) * dt):
                self.flickers.append([0.0, e, hashf(int(t * 1000.0), e + 7), 0.25 + 0.2 * hashf(int(t * 1000.0), e + 9)])
            for j, (a0, x, y, (r, g0, b)) in enumerate(ring):
                s = 0.5 + 0.5 * (x * sw - y * cw)
                w = rustle * s * s * s
                col = (r + WIND[0] * w, g0 + WIND[1] * w, b + WIND[2] * w)
                for at, e2, h2 in layers:
                    d = (a0 - at + 0.5) % 1.0 - 0.5
                    if h2 > 0.02:
                        v = min(1.0, h2 * math.exp(-d * d / 0.03))
                        col = tuple(c + (a + (z - a) * v - c) * AFTER_LEVEL * v for c, a, z in zip(col, *AFTER))
                    if e2 > 0.003:
                        v = e2 * math.exp(-d * d / 0.02)
                        col = tuple(c + (f - c) * v for c, f in zip(col, FLY))
                head, trail = dial.ride(a0)
                for v in (0.45 * trail, 0.9 * head, burst):
                    if v > 0.0:
                        col = tuple(c + (f - c) * v for c, f in zip(col, FLY))
                rings[4 * e + j] = col
        keep = []
        for fl in self.flickers:                    # startled up out of the grass
            age = fl[0] = fl[0] + dt
            if age < fl[3]:
                keep.append(fl)
                v0 = math.sin(math.pi * age / fl[3]) ** 2
                for j, a0 in enumerate(self._ring_angle):
                    d = (a0 - fl[2] + 0.5) % 1.0 - 0.5
                    i = 4 * fl[1] + j
                    v = 0.8 * v0 * math.exp(-d * d / 0.02)
                    rings[i] = tuple(c + (f - c) * v for c, f in zip(rings[i], FLY))
        self.flickers = keep
        star = sh['star']
        if star is not None and star[1]:
            for e, late in ((1, 0.0), (0, 0.06)):       # the shooting star's echo laps each ring
                age = star[0] - 0.75 - late
                if 0.0 < age < 0.36:
                    v = 0.5 * smoothstep(age / 0.08) * (1.0 - age / 0.36) ** 1.5
                    head = 0.75 + age / 0.36
                    for j, a0 in enumerate(self._ring_angle):
                        d = (a0 - head + 0.5) % 1.0 - 0.5
                        q = v * math.exp(-d * d / 0.0392)
                        i = 4 * e + j
                        rings[i] = tuple(c + (f - c) * q for c, f in zip(rings[i], METEOR))

    def render_deck(self, frame, t, dt):
        """The deck's six free keys: a dark patch of meadow, the gust's sheen
        crossing it from the case's side, three fireflies hopping about it, a beat
        behind the case; painted through a KeyPainter (the deck drops writes sent
        back to back)."""
        sh = self.shared(frame.show)
        show, g = sh['t'], sh['gust']
        turn = blown(show)
        want = {}
        for key in self.deck_keys:
            col, row = key % 3, 0 if key < 3 else 1
            s = 0.5 + 0.5 * math.sin(TWO_PI * (2 - col) / 3.0 - turn)
            w = g * s * s * s
            (r, g0, b), (sr, sg, sb) = self.KEY_GRASS[row], self.KEY_SHEEN
            want[key] = (r + sr * w, g0 + sg * w, b + sb * w)
        keys = self.deck_keys
        ans = self.desk_answers(sh)['deck']
        for j, (env, kept, before, k, p, a, n) in enumerate(self.desk_states(sh)['deck']):
            if n > 1:                               # a train: each key blinks once, in turn, so it runs across them
                env = flash(a - min(j, n - 1) * TRAIN_GAP, *self.KEY_BLINK)
            else:                                   # the soft flash, rising a little slower and one key after another: the deck keeps up
                env = flash(a - 0.15 * j, self.KEY_RISE, FLASH_T, 2.2)
            # no afterglow on a key: the deck takes few writes, and a key's flash needs them all
            answer = tuple((press, flash(aa - 0.15 * j, self.KEY_RISE, FLASH_T, 2.2), 0.0) for e, h, press, aa in ans)
            for beat, e, h in ((k, env, 0.0),) + answer:      # an answer runs across the keys too
                if e <= 0.003 and h <= 0.03:
                    continue
                key = keys[(int(hashf(beat, 77) * 6) + 2 * j) % 6]
                r, g0, b = want[key]
                if h > 0.03:
                    u = 0.6 * AFTER_LEVEL * min(1.0, h)
                    r += (AFTER[0][0] - r) * u
                    g0 += (AFTER[0][1] - g0) * u
                    b += (AFTER[0][2] - b) * u
                v = 0.75 * e
                if v > 0.003:
                    r, g0, b = r + (FLY[0] - r) * v, g0 + (FLY[1] - g0) * v, b + (FLY[2] - b) * v
                want[key] = (r, g0, b)
        self.keys.show(frame, want, dt)

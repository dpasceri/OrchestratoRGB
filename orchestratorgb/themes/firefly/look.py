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

from ..looks import FIREFLY_PALETTE, flash, hashf, make_palette, smoothstep, toward as mix
from ...map.kinds import PLAIN

TWO_PI = 2.0 * math.pi
RINGED = ('qx', 'lx', *PLAIN)       # the map's kinds of fan with a ring of lights round their blades: a plain fan's is one
FAN_KINDS = (*RINGED, 'rx')         # ... and every kind of fan, the RX's lights being on its blades
UP = (0.0, 1.0, 0.0)

# -- colours ---------------------------------------------------------------------------------
# The sky is indigo. Below it are cool hollows in the grass, with the warm
# colour reserved for the insects and their light returning from the leaves.
NIGHT = make_palette([(0.00, (23, 22, 103)), (0.21, (14, 40, 119)), (0.38, (5, 57, 91)),
                      (0.53, (2, 71, 74)), (0.74, (1, 86, 61)), (1.00, (2, 94, 51))])
FLY = (202., 238., 26.)
HOT = (255., 229., 66.)
HALO = (123., 209., 41.)
AFTER = ((13., 126., 65.), (160., 219., 43.))
FAR = (188., 204., 53.)
MOON_DISC = (164., 193., 248.)
HALO_RING = (56., 82., 218.)
STAR = (139., 171., 238.)
METEOR = (136., 165., 246.)
WORM = (49., 107., 12.)
DEW = (55., 172., 161.)
# Where a small number of lamps spill onto a broad surface, keep the
# meadow distinct from the sky. The pale mist between them takes the
# moon's colour. Leave some of the grass in shadow beside each glint.
REEDS = (6., 87., 37.)
SILVER = (156., 183., 180.)


def bell(d):
    return math.exp(-d * d)


def bank(sh, x):
    """The shadow of the moon's cloud, from one side (-1) to the other (+1)."""
    if sh['cloud'] is None:
        return 0.
    c, depth, width, way, _ = sh['cloud']
    return depth * bell((x - way * (3.2 * c - 1.6)) / (width + .34))


def river(sh, across, grain):
    """A star cloud with two banks of silver separated by a narrow lane of dust.
    Across is distance from the slanting Milky Way in fractions of sky height.
    The same slow shift tips the band in the cases, on the wall and on the bar.
    """
    d = across - sh['tilt']
    return (.60 + .40 * grain) * (bell((d + .086) / .105) + .75 * bell((d - .101) / .065))


# -- the night's clock: pure functions of the show time ----------------------------------------
P0 = 3.4                    # s: the swarm's beat once it is in step (its own clocks run 2.9 to 4.1)
CYCLE = 100.0               # s: one gathering, scattered to whole and apart again, about
SPREAD = 0.46               # cycles: how far a firefly's own clock strays either way of the beat
STRAY_S = (45.0, 95.0)      # s: how slowly it strays (the shortest and longest)
WAVE_MPS = 0.6              # m/s a wave rolls through a grove once it is in step
APART = 0.25                # cycles each grove is from the beat while the two answer each other
FLASH_T = 1.07               # s: the soft flash
TRAIN_GAP, TRAIN_PULSE, TRAIN_RISE = 0.48, 0.39, 0.175      # a train's pulses: apart, long, rising
TRAIN_MAX = 3
AFTER_S = 0.9               # s: what a flash leaves on the leaves ebbs away over (e-folding)
AFTER_LEVEL = 0.65           # toward AFTER where the firefly sat, as it goes dark
DARK = 0.20                 # of the night's own light held back at the peak: the dark between bursts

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
    HALO_SHARE = 0.22       # of a flash on the leaves of its fan
    BOUNCE = 0.052           # of a flash on the fans next to it
    BOUNCE_MM = 260.0       # how far that reaches
    CLIMB = (0.0, 3.5, 7.0, 10.5, 14.0)     # mm: the J's climb, at which its light is worked out
    FAR_LEVEL = 0.7
    FAR_LATE = 0.25         # s more than the swarm: the far ones answer late
    LANTERN_LEVEL = 0.85    # a card fan's flash: the whole ring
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

        grove, moon_rows, stars, sky_lights, twins = {}, {}, [], {}, {}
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
                    lit = .5 + .5 * math.cos(ang - math.radians(114.0))   # light from the lower right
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
                continue
            c, n = centre[name], normal[name]
            toward = _sub(mc, c)
            toward = _unit(_sub(toward, tuple(n[k] * _dot(toward, n) for k in range(3))))     # in the fan's own plane
            side = _unit(_cross(n, toward)) if _dot(toward, toward) > 0.5 else (0.0, 0.0, 0.0)
            ph1, ph2 = TWO_PI * hashf(_crc(name), 21), TWO_PI * hashf(_crc(name), 22)
            rows, sk = [], []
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
                # Lay the band over the roof too. A horizontal fan has depth
                # in place of height. Use actual positions on both faces.
                east = (p[0] - self.rear) / max(120., self.front - self.rear)
                north = (p[2] - c[2]) / radius[name]
                across = (h - .82) + .42 * (east - .64) + .13 * north
                grain = .5 + .5 * math.sin(29 * east + 4 * north + 11 * h)
                ang = math.atan2(sm, cm)
                reed = .5 + .3 * math.sin(2 * ang + ph1) + .2 * math.sin(3 * ang + ph2)
                # Cool, sheltered blades inside a brighter rim. Each clump
                # catches the moon on its own side of the moving wind.
                base = NIGHT((1. - h) * (1. - near))
                shade = (.74 + .36 * reed) if outer else .72
                leaf = (5.2 * east - 1.8 * h + 1.3 * north + .7 * reed)
                rows.append((pos, tuple(v * shade for v in base), sky, across, grain,
                             cm, sm, leaf, outer, 2 * east - 1, bell((h - .43) / .14)))
                if sky > 0.6 and outer and near < 0.5:
                    stars.append((hashf(_crc(name) + i, 25), name, pos))
                if sky > 0.3:
                    flat = abs(n[1]) > 0.7
                    sk.append((pos, p, 1.0 if flat else smoothstep((p[1] - c[1]) / (0.7 * radius[name]) + 0.15)))
            grove[name] = tuple(rows)
            if sk:
                sky_lights[name] = tuple(sk)
        self.grove, self.moon_rows, self.sky_lights, self.twins = grove, moon_rows, sky_lights, twins
        stars.sort()
        self.star_of = {}
        for seed, name, pos in stars[:max(3, len(stars) // 8)]:
            q = int(seed * 1e9)
            self.star_of.setdefault(name, []).append(
                (pos, 0.25 + 0.75 * hashf(q, 26), TWO_PI * (0.12 + 0.28 * hashf(q, 27)), TWO_PI * (0.17 + 0.23 * hashf(q, 28)),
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
                'star': shooting_star(t), 'pulses': {},
                'tilt': .075 * math.sin(.054 * t) + .047 * math.sin(.091 * t + 1.8),
                'wind': .42 * blown(t)}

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
        if name not in self.grove:
            return [NIGHT(.86)] * self.size[name]
        t, m, g = sh['t'], sh['moon'], sh['gust']
        body = (1. - .14 * (1. - m)) * (1. - DARK * sh['peak'])
        # Only the hollows catch the neighbouring flashes. Keep the blue
        # side of the rim even when every insect is alight together.
        spill = sum(w * state[f][0] for f, w in self.halo.get(name, ()))
        spill = spill / (1. + .56 * spill)
        lean = self.SWAY * g * math.sin(.8 * t + self.phase_of[name])
        cl, sl = math.cos(lean), math.sin(lean)
        col = [None] * self.size[name]
        for pos, base, sky, across, grain, cm, sm, leaf, outer, east, mist in self.grove[name]:
            r, green, b = base
            moon = max(0., cm * cl + sm * sl)
            glint = moon ** 4 * m * (1. if outer else .32)
            shadow = bank(sh, east)
            q = (body + (1. - body) * sky) * (1. - .30 * shadow)
            r, green, b = r * q, green * q, b * q
            if sky:
                light = sky * river(sh, across, grain) * (1. - .72 * shadow)
                r += 80 * light + 20 * glint
                green += 103 * light + 37 * glint
                b += 100 * light + 35 * glint
            if sky < 1.:
                air = mist * (.5 + .5 * math.sin(leaf - .18 * t)) * m
                dew = (.5 + .5 * math.sin(leaf - sh['wind'])) ** 4 * g
                w = (glint + dew * (.74 if outer else .32)) * (1. - sky)
                r += 16 * w + 21 * air
                green += 64 * w + 34 * air
                b += 73 * w + 54 * air
            c = (r, green, b)
            if spill:
                c = mix(c, HALO, min(.81, spill * (1. - sky) * (.96 - .62 * glint)))
            col[pos] = c
        return col

    def _moon(self, name, sh):
        """A crescent on the rim of the rear fan with a thinner echo on
        the blades. Leave the cooler's face to its LCD. Its two rings extend
        the light into the sky, strongest beside the sunlit limb."""
        t, cloud_ = sh['t'], sh['cloud']
        col = [None] * self.size[name]
        for pos, part, x, ang, lit in self.moon_rows[name]:
            arc = smoothstep((lit - .43) / .51)
            if part == 'limb':
                rgb = mix((86., 122., 209.), MOON_DISC, arc)
            elif part == 'ring':
                rgb = mix((35., 53., 164.), HALO_RING, .36 + .64 * arc)
            else:
                core = part == 'disc'
                w = .5 + .5 * math.sin(ang * 2 - .19 * t)
                sky = mix((14., 22., 80.), (46., 69., 151.), .4 * w)
                rgb = mix(sky, MOON_DISC, arc ** 2 * .84 if core else arc)
            if cloud_ is not None:
                c, depth, width, way, lining = cloud_
                dx = (x - (2.8 * c - 1.4) * way) / width
                silver = lining * bell((dx - 1.3 * way) / .64)
                if part in ('limb', 'ring'):
                    # The glass and these LEDs share the same cloud in
                    # pump radii. A tint here would fill in its shadow.
                    if part == 'ring':
                        rgb = mix(rgb, MOON_DISC, silver)
                    shade = 1. - depth * bell(dx)
                    rgb = tuple(v * shade for v in rgb)
                else:
                    rgb = mix(mix(rgb, MOON_DISC, silver), (8., 16., 37.), depth * bell(dx / 1.14))
            col[pos] = rgb
        for pos, src in self.twins[name]:
            col[pos] = col[src]
        return col

    @staticmethod
    def _stars(stars, col, sh):
        t = sh['t']
        top = min(1.0, 0.78 * (1.0 + 0.20 * (1.0 - sh['moon'])))     # more of them with the moon covered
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
            w = bell(past / 51.)
            if past > 0.0:
                w = max(w, 0.55 * math.exp(-past / 140.0))        # its tail
            w *= life * show * smoothstep((p[1] - top) / (0.25 * self.span))
            if w > 0.003:
                r, g, b = col[pos]
                k = min(1.0, w)
                q = 1.0 - 0.92 * k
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
                s = 1.13 * c
                if s > 1.0:
                    s = 1.0
                hot = 2.5 * c - 1.5                 # its hot middle: the last 0.4 of the core
                if hot < 0.0:
                    hot = 0.0
                k = 1.0 - 0.97 * c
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
                sheen = .5 + .5 * math.sin(1.85 * part - sh['wind'])
                col[part] = mix(tuple(v * body for v in base), (8., 111., 115.), .18 + .67 * sheen)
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
                k = 1.0 - 0.97 * c
                r, g, b = r * k + HOT[0] * c, g * k + HOT[1] * c, b * k + HOT[2] * c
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
    """The grove, the desk below it and the same sky reflected on the wall.
    The knobs still stir the insects. Only the two dial rings follow a turn.
    The LCD has its own picture and keeps its palette.
    """
    palette = staticmethod(FIREFLY_PALETTE)
    RAM = ((0x00, 0x8C, 0x28), (0x9C, 0xFF, 0x10))  # the standing pair underneath the trial

    DESK_LATE = 0.10        # cycles the desk's fireflies flash after the case's: a beat behind
    DESK_MPS = 1.4          # m/s: a penlight's answer comes back from the meadow
    ANSWER_REACT = 0.3      # s before the nearest answers
    ANSWER_KEEP = 7.0       # s a press is remembered for its answers
    ANSWER_MOST = 4         # answers drawn at once at the most (the newest): a knob pressed again and again
    KB_PATCH = ((2.1, 3.5), (4.2, 1.9), (6.7, 4.6), (9., 2.8), (11., 4.3), (13., 2.), (16.4, 3.7))
    KB_STRAY = (3.6, 1.8)
    KB_GLIDE = 1.05
    LOGO_FLASH = (.19, .87, 2.7)
    LOGO_BLINK = (.21, .46, 1.65)
    LOGO_LATE = .06

    def __init__(self):
        from ...devices import mm700, st100
        from ..anims import DECK_KEYS, KeyPainter
        from ..looks import RING_ANGLE, travel
        from ...devices.nightsword import FRONT, LOGO, REAR, SCROLL
        self._st100, self._mm700 = st100, mm700
        self._mouse = (FRONT, SCROLL, LOGO, REAR)
        self._ring_angle = RING_ANGLE
        self.look = this_look()
        self.spans = {}
        for i, light in enumerate(self.look.lights):
            a, b = self.spans.get(light.device, (i, i))
            self.spans[light.device] = (min(a, i), max(b, i) + 1)
        # The desk's fireflies trail the grove by a fraction of a beat.
        desk = {}
        for name, n in (('kb', len(self.KB_PATCH)), ('mouse', 1), ('stand', 2), ('rings', 2), ('deck', 2)):
            desk[name] = tuple(Fly(_crc('desk-' + name) * 16 + j, None, name, 'desk',
                                   self.DESK_LATE + 0.05 * hashf(_crc(name) + j, 6)) for j in range(n))
        self.desk = desk
        # how long a penlight's light takes to each firefly of the case, and to the desk's
        self.reach = tuple(self.ANSWER_REACT + travel('rings', fly.home) / self.DESK_MPS if fly.home is not None else 9.0
                           for fly in self.look.flies)
        self.key_reach = self.ANSWER_REACT + travel('rings', 'keys') / self.DESK_MPS
        self.presses = []       # show times of the knobs' presses lately: this PC's own
        self.keys = KeyPainter()
        self.deck_keys = DECK_KEYS
        self._perches = {}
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
        """Moonlight on all four sails. The two groves' replies meet here."""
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
            for *_, a in self.answers(sh['t'], self.key_reach):       # each a soft flash of its own, as the beat's
                env, kept = max(env, flash(a, *self.LOGO_FLASH)), max(kept, held(a - self.LOGO_LATE, 1))
        # The crest lifts a cold crescent to moon-white with a warm edge.
        # Hold the blue through a passing cloud even between two pulses.
        sky = mix((72., 80., 86.), (143., 157., 171.), sh['moon'])
        glint = mix(sky, (172., 189., 201.), .65 * kept)
        col = mix(glint, (217., 243., 223.), env)
        star = sh['star']
        if star is not None and star[1]:
            col = mix(col, METEOR, .8 * flash(star[0] - .26, .31, .75))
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
        """Every desk firefly's flash at the shared moment, once per frame."""
        got = getattr(self, '_ds', None)
        if got is None or got[0] != sh['t']:
            self._ds = (sh['t'], {name: tuple(self.desk_flash(fly, sh) for fly in flies)
                                  for name, flies in self.desk.items()})
        return self._ds[1]

    def render_kb(self, frame, t, dt):
        """The top bar sees the whole sky. The keys below are lit through
        gaps in the treetops. A glint travels down a blade before it fades."""
        from ..kb_looks import BAR, BAR_PITCH, LOGO, ROWS, W, bar_spot, spot
        kb, sh = frame.kb, self.shared(frame.show)
        show, m, g = sh['t'], sh['moon'], sh['gust']
        for y, xs, slots in ROWS:
            for x, slot in zip(xs, slots):
                u = 2 * x / W - 1
                s = .5 + .5 * math.sin(.67 * x + .39 * y - sh['wind'])
                lee = .5 + .5 * math.sin(1.24 * x - .54 * y + .12 * show)
                grass = NIGHT(.27 + .11 * y + .08 * lee)
                r, green, b = grass
                shade = (.63 + .25 * lee - .21 * bank(sh, u)) * (1. - .12 * sh['peak'])
                dew = (.21 + .79 * g) * s ** 4
                light = bell((u + .15 * math.sin(.1 * show)) / (.24 + .03 * y)) * m
                kb[slot] = (r * shade + 10 * dew + 13 * light, green * shade + 44 * dew + 23 * light,
                            b * shade + 33 * dew + 40 * light)
        for i, (slot, x) in enumerate(BAR):
            u = 2 * x / W - 1
            silver = river(sh, .44 * u + .16, 1.)
            star = (.5 + .5 * math.sin(i * 13.91 + .67 * show)) ** 6
            sky = mix(NIGHT(.06), STAR, .57 * silver + .22 * star + .3 * m * bell(u / .35))
            kb[slot] = mix(sky, (19., 34., 76.), .87 * bank(sh, u))
        star = sh['star']
        if star is not None and star[1]:
            age, _, direction = star
            # Pale head, then the bluer reflection in its wake.
            for lag, gain, tint in ((.23, .35, STAR), (.11, .76, METEOR)):
                p = (age - lag) / .77
                if 0. < p < 1.:
                    x = (p if direction > 0 else 1. - p) * (W + 2 * BAR_PITCH) - BAR_PITCH
                    bar_spot(kb, x, tint, gain * math.sin(math.pi * p), .72)
        # the swarm in the grass, and over it a penlight's answer, each flash from a perch of its own
        ans = self.answers(show, self.key_reach)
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
                progress = smoothstep((a / train_len(n) - .12) / .88)
                x += self.KB_GLIDE * way * progress * train_len(n)
                y -= .7 * math.sin(math.pi * progress)
                if kept > 0.05:
                    fresh = 1.0 if env > 0.004 else min(1.0, kept)
                    spot(kb, x, y, tuple(a0 + (a1 - a0) * fresh for a0, a1 in zip(*AFTER)), 0.34 * kept, 0.5, 0.5)
                if env > 0.004:
                    spot(kb, x, y, HALO, .48 * env, .96, .81)
                    spot(kb, x, y, HOT, min(1., 1.14 * env), .47, .43)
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
        """A single insect lifts from the trailing edge. The wheel catches
        the same piece of sky as the upper bar."""
        front, wheel, sail, back = self._mouse
        sh, ms = self.shared(frame.show), frame.mouse
        s = .5 + .5 * math.sin(sh['wind'])
        ms[front] = mix((3., 68., 22.), REEDS, .7 * s)
        ms[back] = mix(REEDS, (76., 135., 20.), sh['gust'] * (1. - s) * .64)
        ms[wheel] = mix((49., 109., 42.), SILVER, .42 * sh['moon'] + .9 * sh['tilt'])
        star = sh['star']
        if star and star[1]:
            ms[wheel] = mix(ms[wheel], METEOR, flash(star[0] - .31, .23, .70))
        env, kept, before, _, p, *_ = self.desk_states(sh)['mouse'][0]
        ms[front] = mix(ms[front], (26., 117., 54.), .48 * max(before, kept))
        ms[back] = mix(ms[back], HOT, env * .82)
        ms[wheel] = mix(ms[wheel], FAR, env * smoothstep(p / .62))
        ms[sail] = self.logo(sh)

    def render_stand(self, frame, t, dt):
        """The far side mirrors the sky. Two fireflies meet in the near reeds."""
        edge, stand = frame.stand, self._st100
        sh = self.shared(frame.show)
        flies = self.desk_states(sh)['stand']
        for led in stand.BAND:
            a = TWO_PI * stand.ANGLE[led]
            x, y = math.sin(a), math.cos(a)
            sky = .5 + .5 * y
            glint = (.5 + .5 * math.cos(a - .49 * sh['wind'])) ** 4
            c = mix(mix(REEDS, (39., 59., 116.), sky ** 3), (75., 157., 77.), glint * .48 * sh['moon'])
            for i, (env, kept, before, beat, p, *_) in enumerate(flies):
                side = 1. if i else -1.
                d = x - side * (.24 + .51 * hashf(i, beat))
                glow = bell(d / .49) * (1 - sky)
                c = mix(c, HALO, .34 * glow * kept)
                c = mix(c, HOT, env * glow * (1. - .27 * p))
            edge[led] = c
        edge[stand.LOGO] = self.logo(sh)

    def render_pad(self, frame, t, dt):
        """The whole long edge shares a light. Reflect the wind and the
        passing moon here, keeping individual blinks off that long line."""
        sh, pad = self.shared(frame.show), self._mm700
        cool = .5 + .5 * math.sin(.17 * sh['t'] + 2. * sh['tilt'])
        frame.pad[pad.EDGE] = mix((2., 59., 23.), (4., 86., 43.), cool * sh['moon'])
        frame.pad[pad.RIGHT] = mix((16., 86., 20.), (62., 131., 25.), sh['gust'] * (.6 + .4 * sh['s_in']))
        frame.pad[pad.LOGO] = self.logo(sh)

    def render_towers(self, frame, t, dt):
        """Each post lights a patch of wall. Broad, offset pools of sky and
        leaf light read through the diffuser. The foot's one light faces
        the desk, where it catches the glow of its grove a little later."""
        from ...devices.lt100 import LED_COUNT, PER_TOWER
        sh = self.shared(frame.show)
        for first in range(0, LED_COUNT, PER_TOWER):
            side = 1. if first == 0 else -1.
            veil = bank(sh, .66 * side)
            meadow = .44 + .036 * math.sin(.21 * frame.show + side) + .03 * sh['gust']
            center = .79 - .052 * side
            # The two feet answer each other, then come into step. A wide
            # envelope bridges the pulses so the wall never strobes.
            beat = frame.show / P0 + side * APART * (1. - sh['s_all'])
            echo = (.5 + .5 * math.cos(TWO_PI * (beat - .18))) ** 2 * (.54 + .46 * sh['s_in'])
            frame.towers[first] = mix((2., 79., 45.), (135., 154., 39.), .74 * echo)
            for i in range(1, PER_TOWER):
                h = (i - 1.) / (PER_TOWER - 2)
                fog = bell((h - meadow) / .13)
                sky = river(sh, h - center, .75)
                c = mix((4., 91., 23.), (28., 21., 75.), smoothstep((h - meadow) / .21))
                c = mix(c, (66., 139., 70.), fog * (.5 + .38 * sh['moon']))
                c = mix(c, (157., 183., 186.), sky * (.79 - .38 * veil))
                c = mix(c, (100., 130., 47.), .32 * echo * bell((h - .065) / .115))
                frame.towers[first + i] = mix(c, (23., 26., 58.), veil * smoothstep(h))

    def render_rings(self, frame, t, dt, dials):
        """Two little arcs of sky above the deck. A turning finger carries
        a firefly, which settles back into the meadow as the dial stops."""
        sh = self.shared(frame.show)
        for e, dial in enumerate(dials):
            env, kept, _, _, p, *_ = self.desk_states(sh)['rings'][e]
            age = dial.pressed
            press = 0. if age is None else flash(age, .09, .76)
            for j, a in enumerate(self._ring_angle):
                lower = .5 - .5 * math.cos(TWO_PI * a)
                c = mix((31., 35., 103.), REEDS, smoothstep(lower * 1.74))
                arc = .5 + .5 * math.cos(TWO_PI * a + .46 * sh['wind'] + 2.1 * e)
                c = mix(c, (100., 154., 83.), .36 * arc ** 2)
                insect = .5 + .5 * math.cos(TWO_PI * (a - .38 - e * .25 + .32 * p))
                c = mix(c, FLY, (.62 * env + .18 * kept) * insect ** 2)
                head, trail = dial.ride(a)
                c = mix(c, HALO, .51 * trail)
                frame.rings[4 * e + j] = mix(c, HOT, max(press, head))

    def render_deck(self, frame, t, dt):
        """The two uncovered keys form a window into the upper grass.
        Leave the pictures on the other keys to the deck."""
        sh, want = self.shared(frame.show), {}
        for key in self.deck_keys:
            x = key % 3
            crest = .5 + .5 * math.sin(.9 * x - .47 * sh['wind'])
            c = NIGHT(.22 + .18 * x if key < 3 else .78 + .07 * x)
            want[key] = mix(c, DEW, .33 * crest * sh['moon'])
        for j, (_, _, _, k, _, age, _) in enumerate(self.desk_states(sh)['deck']):
            # A single long stroke even during a gathering. Leave room in the
            # deck's write budget for the other keys to keep moving.
            i = 1 + ((k + j) % 2)
            w = flash(age - .38 * j, .36, 1.53, 1.55)
            want[i] = mix(want[i], HOT, .76 * w)
        self.keys.show(frame, want, dt)

    def render_case(self, show):
        """The slow lights. Two shafts of moonlight through the branches,
        a firefly low in the reeds between them, and one at the waterline.
        Only a broad reflection reaches the power button (first three).
        The board runs its own three fades on the chip, so its colours hold.
        """
        sh = self.shared(show)
        sticks, line = [], []
        t, wind = sh['t'], sh['wind']
        for side in (-1., 1.):
            x = .5 + .5 * math.sin(.52 * t + side * 1.6)
            for i in range(5):
                c = mix((8., 57., 44.), (6., 90., 28.), .25 * i)
                shaft = bell((i - 1.1 - side * .62 - 4 * sh['tilt']) / 1.04)
                c = mix(c, SILVER, .83 * shaft * sh['moon'])
                glow = x ** 3 * bell((i - 3.6 + .37 * math.sin(wind)) / .89)
                sticks.append(mix(c, (186., 184., 41.), .84 * glow))
        at = 7.7 + 2.6 * math.sin(.36 * t) + .8 * math.sin(.85 * t)
        insect = (.5 + .5 * math.cos(TWO_PI * (sh['beat'] - .22))) ** 2
        for i in range(15):
            c = NIGHT(.91 - .043 * i)
            dew = (.5 + .5 * math.sin(.67 * i - wind)) ** 3
            c = mix(c, DEW, .42 * dew * sh['moon'])
            line.append(mix(c, HOT, .88 * insect * bell((i - at) / 1.18)))
        # Only the first fifteen emit through the case. The rest of the
        # clocked length gets a steady colour, including the long refresh.
        line.extend([NIGHT(.30)] * (64 - len(line)))
        return line, (sticks[:5], sticks[5:]), [(131, 175, 30), (4, 145, 44), (3, 117, 88)]

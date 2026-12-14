"""Firefly. One summer night seen from opposite edges of a meadow.

A crescent in the high rear fan and one on the cooler shine through moving
leaves. Below them, little yellow lights lift out of the reeds, cross gaps
in the branches and leave the leaves lit behind them. The strip is the
waterline, the memory two silver stems, the board and the card glow-worms.
The keys and dials have their own patch of grass, the mouse a lone sleeper,
the stand a pair at the bank, the posts the distant sky. Each grove gathers
by ear. For a few calls a leader on one bank gets an answer from the other,
then both groves burst and come apart. Once, in passing, a few insects in
the wide meadow and the dew on the little glass catch the call. None needs
the others to be there.

The weather, palette, lantern rhythms and crescent come from Firefly.
The places come exclusively from the room and the mapped rig. Only
material and emission differ between a blade, a rim, a key and a reed.
"""
import math
from functools import lru_cache
from math import cos, dist, exp, sin, tau

from .. import room
from ..looks import FIREFLY_PALETTE, PLACES, RING_ANGLE, flash, hashf, make_palette, smoothstep, toward as mix
from .field import Night, P0, SIGHT, middle, passing_light, ramp, story
from .swarm import GAP, Swarm


def _this_pc():
    """What only this PC's own Scene is made of: the engine's stage, the keyboard's pictures,
    the deck's keys and the desk's devices. Loaded when a Scene is first made and not before:
    a mapped PC loads this file for its Look and takes nothing of the twelve fans (rig.py)."""
    global kb_looks, stage, DECK_KEYS, lt100, mm700, nightsword, st100
    from .. import kb_looks, stage
    from ..anims import DECK_KEYS
    from ...devices import lt100, mm700, nightsword, st100


TWO_PI = tau
UP = (0., 1., 0.)

# -- colours ---------------------------------------------------------------------------------
# The sky is indigo. Below it are cool hollows in the grass, with the warm
# colour reserved for the insects and their light returning from the leaves.
NIGHT = make_palette([(0.00, (23, 22, 103)), (0.21, (14, 40, 119)), (0.38, (5, 57, 91)),
                      (0.53, (2, 71, 74)), (0.74, (1, 86, 61)), (1.00, (2, 94, 51))])
HOT = (255., 229., 66.)
HALO = (123., 209., 41.)
MOON_DISC = (164., 193., 248.)
STAR = (139., 171., 238.)
METEOR = (136., 165., 246.)
WORM = (49., 107., 12.)
DEW = (55., 172., 161.)
SILVER = (156., 183., 180.)


def bell(d):
    return math.exp(-d * d)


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


@lru_cache(maxsize=4)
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
        if 0.0 <= age < STAR_FLY + 0.4 and not .50 < story(start)[1] < .70:
            return age, hashf(i, 43) < 0.5, 1.0 if hashf(i, 44) < 0.6 else -1.0
    return None


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-9 else (0.0, 0.0, 0.0)


# -- the crescent and its light ----------------------------------------------------

def _axis(pts, target):
    """Orient a disc from its points. The first fan faces into its case."""
    center = middle(pts)
    a = max((_sub(p, center) for p in pts), key=lambda v: _dot(v, v))
    n = max((_cross(a, _sub(p, center)) for p in pts), key=lambda v: _dot(v, v))
    if _dot(n, _sub(target, center)) < 0.:
        n = tuple(-v for v in n)
    n = _unit(n) if _dot(n, n) else (0., 0., 1.)
    right = _unit(_cross(UP, n))
    if _dot(right, right) < .5:
        right = (1., 0., 0.)
    return right, _unit(_cross(n, right))


class Moon:
    """The physical disc, and a quadrature of its illuminated crescent."""

    def __init__(self, pts, target, screen=None):
        if screen:
            self.c = screen.middle
            self.right, self.up = screen.right, screen.up
            self.radius = .5 * screen.size[0]
        else:
            self.c = middle(pts)
            self.right, self.up = _axis(pts, target)
            self.radius = max(1., max(dist(p, self.c) for p in pts))
        self.out = _cross(self.right, self.up)
        # The original five-day moon, sunlight from 114 degrees clockwise
        # from twelve. Integrate chords of the illuminated spherical lune.
        # At ordinate y the limb is x = sqrt(1-y²), its terminator .49 x.
        # The area element supplies a second cos(theta) under y=sin(theta).
        samples = []
        for i in range(9):
            theta = math.pi * ((i + .5) / 9 - .5)
            span, y = cos(theta), sin(theta)
            for x in (.598, .892):
                u = .913545 * x * span + .406737 * y
                v = -.406737 * x * span + .913545 * y
                q = tuple(c + self.radius * (u * r + v * a)
                          for c, r, a in zip(self.c, self.right, self.up))
                samples.append((q, span * span))
        self.samples = tuple(samples)
        self.light = tuple(sum(p[k] * w for p, w in samples) / sum(w for _, w in samples)
                           for k in range(3))

    def image(self, p, material):
        offset = _sub(p, self.c)
        x, y = _dot(offset, self.right), _dot(offset, self.up)
        # Apparent solid angle of the bright lune through the diffuser.
        # The cap and the pump wall sit at different depths. At the same
        # azimuth one sees a sharp limb, the other a broad blue penumbra.
        spread = .43 * self.radius
        flux = sum(w * (1. + (dist(p, q) / spread) ** 2) ** -1.5
                   for q, w in self.samples) / 9.
        ends = {'cap': (.032, .233), 'limb': (.011, .066),
                'horn': (.038, .298), 'disc': (.059, .267)}
        arc = ramp(flux, *ends[material])
        return material, x / self.radius, y / self.radius, arc, _dot(offset, self.out) / self.radius

    @staticmethod
    def paint(image, t, cl, star):
        what, x, y, arc, depth = image
        # Wisps are projected onto the glass, never wound around a ring.
        cloudlet = .5 + .5 * sin(2.91 * x + 1.83 * y + .31 * depth - .48 * t
                                  + .85 * sin(.21 * t + 1.15 * y))
        veil = 1. - .26 * cloudlet ** 4
        if what == 'limb':
            rgb = mix((18., 37., 119.), (113., 156., 255.), (.09 + .91 * arc) * veil)
        elif what == 'cap':
            sky = mix((15., 27., 99.), (38., 69., 189.), .67 * cloudlet)
            rgb = mix(sky, MOON_DISC, arc ** 1.46 * veil)
        else:
            sky = mix((19., 33., 102.), (54., 85., 171.), .67 * cloudlet)
            rgb = mix(sky, MOON_DISC, (.87 * arc ** 1.72 if what == 'disc' else arc) * veil)
        if cl is not None:
            c, shade, width, way, lining = cl
            dx = (x + .17 * y - .18 * depth - way * (2.8 * c - 1.4)) / (width + .14)
            silver = lining * bell((dx - 1.2 * way) / .64)
            rgb = mix(mix(rgb, MOON_DISC, silver), (9., 16., 52.), shade * bell(dx))
        if star:
            age, _, way = star
            rgb = mix(rgb, STAR, .58 * flash(age - .28 - .08 * way * x, .215, .53))
        return rgb


class Canopy:
    """Soft moving shadows from the finite crescent, in millimetres.

    Two crossing layers of stems on a screen through the grove transmit
    (.64 + .36 cos A)(.62 + .38 cos B). Trace a ray from each quadrature
    point on the moon through that screen to each lamp, including falloff.
    Store the Fourier moments of A, B, A+B and A-B. Moving the two layers
    then costs eight products per light. A fine shadow washes out at a
    different depth from a broad one, without a texture or a fan mask.
    """

    def __init__(self, moon, center):
        self.moon = moon
        self.axis = axis = _unit(_sub(center, moon.c))
        side = _unit(_cross(axis, UP))
        if _dot(side, side) < .5:
            side = moon.right
        self.side, self.up = side, _unit(_cross(side, axis))
        self.depth = max(44., .43 * dist(center, moon.c))

    def ray(self, p):
        coeff = [0.] * 9
        moon = self.moon
        h = _dot(_sub(p, moon.c), self.axis)
        for src, w in moon.samples:
            d = _sub(p, src)
            path = _dot(d, self.axis)
            # Clip to the receiving surface for a lamp in the foreground.
            f = 1. - min(1., max(0., (h - self.depth) / path)) if path > .01 else 1.
            hit = tuple(s - c + f * a for s, c, a in zip(src, moon.c, d))
            x, y = _dot(hit, self.side), _dot(hit, self.up)
            a = tau * (x + .41 * y) / 151.
            b = tau * (y - .53 * x) / 88.
            # A diffuse component for earthlight on the back of the leaves.
            w /= (1. + _dot(d, d) / 176400.) * 9.
            coeff[0] += w * .3968
            for k, freq, mass in ((1, a, .2232), (3, b, .2432), (5, a + b, .0684), (7, a - b, .0684)):
                coeff[k] += w * mass * cos(freq)
                coeff[k + 1] += w * mass * sin(freq)
        return tuple(coeff)

    @staticmethod
    def wind(t):
        a = .352 * t + .31 * sin(.81 * t) + .18 * sin(.337 * t)
        b = -.207 * t + .69 * sin(.43 * t + .24 * sin(.78 * t))
        return cos(a), sin(a), cos(b), sin(b), cos(a + b), sin(a + b), cos(a - b), sin(a - b)


def _shine(ray, wind):
    o, a, b, c, d, e, f, g, h = ray
    i, j, k, l, m, n, p, q = wind
    return o + a * i + b * j + c * k + d * l + e * m + f * n + g * p + h * q


@lru_cache(maxsize=4)
def _night_sky(t, side):
    # Wisps arrive separately. Keep Firefly's exact ephemeris on the cooler.
    clock = t - 4.31 if side == 0 else t
    cl = cloud(clock)
    star = shooting_star(t)
    if star and star[1] != (side == 0):
        star = None
    return cl, moonlight(clock), star, Canopy.wind(clock)


# Optical depth is additive. Exposure saturates down an arc through the
# leaves and citron to the hot core. At no point does a blue LED have to
# turn grey on the way to yellow. Multiple insects cannot bleach it out.
def _lantern(e):
    t = exp(-1.54 * e)
    u = 1. - t
    c = tuple(3. * (t * t * u * a + t * u * u * b) + u * u * u * hot
              for a, b, hot in zip((6., 163., 68.), HALO, HOT))
    return (t * t * t, *c)


LIGHT = tuple(_lantern(i / 1024.) for i in range(5121))


def _lit(rgb, energy):
    if energy < .5 / 1024.:
        return rgb
    c, r, g, b = LIGHT[int(1024. * energy + .5) if energy < 5. else 5120]
    return r + c * rgb[0], g + c * rgb[1], b + c * rgb[2]


# -- the grove ---------------------------------------------------------------------

def _mean(colours):
    n = len(colours)
    return (sum(c[0] for c in colours) / n, sum(c[1] for c in colours) / n,
            sum(c[2] for c in colours) / n)


def _span(v, lo, hi):
    return (v - lo) / max(1., hi - lo)


class Lamps:
    """Wiring from real emitting surfaces to engine indices.

    Front and back LEDs at a coincident point get one view of the insect.
    A single lamp behind several apertures gets their mean, never light
    evaluated at an imaginary point in the gap between them.
    """
    def __init__(self):
        self.sites, self.to, self.by = [], [], {}

    def add(self, kind, spots):
        seen = []
        for p in spots:
            key = tuple(round(v, 1) for v in p), kind
            j = self.by.get(key)
            if j is None:
                j = self.by[key] = len(self.sites)
                self.sites.append((tuple(p), kind))
            seen.append(j)
        self.to.append(tuple(seen))

    def read(self, pixels):
        return [pixels[row[0]] if len(row) == 1 else
                _mean([pixels[j] for j in row]) if row else NIGHT(.74) for row in self.to]


class Visitor:
    """A lone insect sometimes climbs out of the upper leaves.

    One short call at a measured leaf, a dark crossing through open air,
    then a second stroke just in front of the dark horn. It can touch
    either ring or neither. There is no chase round the circumference.
    """
    def __init__(self, sites, moon, bank):
        self.seed, self.period = 656 + bank, 41.7 + 6.61 * bank
        self.moon, self.sites = moon, sites
        leaves = [p for p, m in sites if m in ('blade', 'reed')]
        close = sorted(leaves, key=lambda p: dist(p, moon.c))
        self.sources = close[:min(14, len(close))]

    def light(self, pixels, t):
        k = math.floor(t / self.period)
        when = k * self.period + 3.4 + 15.4 * hashf(k, self.seed)
        age = t - when
        if not self.sources or not -2.2 < age < 1.1 or .246 < story(when)[1] < .73:
            return
        moon = self.moon
        start = self.sources[int(hashf(k, self.seed + 21) * len(self.sources))]
        theta = 3.61 + 1.72 * hashf(k, self.seed - 27)
        radius = moon.radius
        end = tuple(c + radius * (1.06 * (sin(theta) * x + cos(theta) * y) + .12 * z)
                    for c, x, y, z in zip(moon.c, moon.right, moon.up, moon.out))
        time_of_flight = min(1.76, .74 + dist(start, end) / 326.)
        u = 1. + age / time_of_flight
        s = .21 * u + .79 * smoothstep(u)
        lift = .52 * radius * sin(math.pi * u)
        here = tuple(a + s * (b - a) + lift * (y + .52 * z)
                     for a, b, y, z in zip(start, end, moon.up, moon.out))
        strength = (.75 * flash(age + time_of_flight + .34, .34, 1.16)
                    + 1.31 * flash(age + .39, .39, 1.43, 1.65))
        if strength <= 0.:
            return
        for i, (p, m) in enumerate(self.sites):
            width = .59 * radius if m in ('limb', 'cap', 'horn', 'disc') else 31.
            d = dist(here, p) / width
            if d < 2.9:
                pixels[i] = _lit(pixels[i], strength * bell(d))


class Water:
    """The little folded strip at the bottom of the glass.

    A rippled mirror tilted to reflect the moon towards the keys. At each
    aperture solve for the slopes that would send the illuminated lune
    there. Fit its first two moments in slope space. The reflection is
    this ellipse convolved with the roughness of the wet surface.
    """
    def __init__(self, leaves, moon, viewer):
        wet = [(j, p) for j, (_, p, m) in enumerate(leaves) if m == 'water']
        self.rows = {}
        if not wet:
            return
        c = middle([p for j, p in wet])

        def half(p, source):
            a, b = _unit(_sub(source, p)), _unit(_sub(viewer, p))
            return _unit(tuple(x + y for x, y in zip(a, b)))

        normal = half(c, moon.light)
        v = _unit(_cross(normal, UP))
        u = _cross(v, normal)
        for j, p in wet:
            sx = sy = xx = xy = yy = 0.
            for source, w in moon.samples:
                h = half(p, source)
                z = max(.01, _dot(h, normal))
                x, y = _dot(h, v) / z, _dot(h, u) / z
                w /= 9.
                sx += w * x
                sy += w * y
                xx += w * x * x
                xy += w * x * y
                yy += w * y * y
            xx += .027 ** 2 - sx * sx
            xy -= sx * sy
            yy += .018 ** 2 - sy * sy
            f = .5 / (xx * yy - xy * xy)
            d = _sub(p, c)
            self.rows[j] = (_dot(d, v), _dot(d, u), sx, sy, f * yy, -2 * f * xy, f * xx)

    @staticmethod
    def reflect(t, row):
        # Two crossing gravity waves and a shorter wind ripple. Faster
        # phases at shorter wavelengths, deep-water dispersion w² = g k
        # viewed in slow motion. Differentiate their common height field.
        a, b, c = 1.43 * t, 2.04 * t, 2.72 * t
        x, y, sx, sy, xx, xy, yy = row
        q = cos(.028 * x + .01 * y - a)
        r = cos(.053 * x - .03 * y + b)
        s = cos(.09 * x + .058 * y - c)
        dx = sx - (.086 * q + .047 * r + .024 * s)
        dy = sy - (.031 * q - .027 * r + .015 * s)
        return exp(-(xx * dx * dx + xy * dx * dy + yy * dy * dy))


def _galaxy(across, sky, grain):
    """Angular profile of the two banks of stars. A changing tilt only
    traverses ±.065. On this interval linear interpolation at 1/240
    spacing has error below .12 on the brightest channel (the bound on
    the second derivative of exp(-(x/w)²) is 2/w²)."""
    if not sky:
        return ()
    row = []
    for a in range(-16, 17):
        d = across - a / 240.
        row.append(sky * (.5 + .5 * grain) *
                   (.84 * bell((d + .079) / .080) + .72 * bell((d - .071) / .059)))
    return tuple(row)


class Grove:
    def __init__(self, lamps, moon, night, bank):
        self.lamps, self.moon, self.bank = lamps, moon, bank
        self.visitor = Visitor(lamps.sites, moon, bank)
        leaves = [(i, p, m) for i, (p, m) in enumerate(lamps.sites)
                  if m in ('blade', 'rim', 'water', 'reed')]
        self.disc = [(i, moon.image(p, m)) for i, (p, m) in enumerate(lamps.sites)
                     if m in ('cap', 'limb', 'disc', 'horn')]
        points = [p for i, p, m in leaves]
        center = middle(points) if points else moon.c
        self.shade = Canopy(moon, center)
        water = Water(leaves, moon, night.deck.middle if night.deck else center)
        self.field, self.stars, self.falling, self.reeds = [], [], [], []
        self.card = []
        lo = min((p[1] for p in points), default=0.)
        hi = max((p[1] for p in points), default=1.)
        east = [p[0] * moon.out[0] + p[2] * moon.out[2] for p in points]
        # The moon looks along this PC, but across the turned case.
        if bank:
            east = [_dot(p, moon.right) for p in points]
        west, span = min(east, default=0.), max(east, default=1.)
        weights, gains = [], []
        for j, (i, p, what) in enumerate(leaves):
            x, y, z = p
            h = _span(y, lo, hi)
            along = _span(east[j], west, span)
            near = _dot(_sub(p, center), moon.right if not bank else moon.out)
            wet = what == 'water'
            reed = what == 'reed'
            blade = what == 'blade'
            # A blade shows the body, a thin rim shows mostly penumbra.
            # True distances govern the hand-off, including the corners.
            gains.append(1.13 if blade else .43 if reed else .67 if wet else .68)
            density = 1. - .74 * ramp(h, .20, .95)
            weights.append(1.08 if wet else .84 if reed else density * (1. if blade else .40))

            leaf = x * .021 + z * .014 - .013 * y + .83 * sin(.018 * z + .011 * y)
            dip = .085 * sin(.021 * x - .008 * z) + .063 * sin(.028 * z + .007 * y)
            meadow = 1. - h + dip
            sky = ramp(h, .46, .84)
            grain = hashf(j, 745 + bank)
            # The Milky Way. Two fine banks and a darker lane in between.
            across = h - .95 + .26 * along + near * .00051 + .019 * sin(.019 * z)
            haze = bell((h - .47 + dip * .37) / .19)
            base = NIGHT(max(0., min(1., meadow)))
            if reed:
                self.reeds.append((i, _dot(_sub(p, moon.c), moon.up),
                                   _dot(_sub(p, moon.c), self.shade.side)))
                base = mix((5., 83., 25.), (5., 51., 48.), h)
            elif wet:
                base = NIGHT(.61 + .25 * sin(leaf * .63))
            gain = 1.11 if blade else .71 if reed else .88 if wet else .92
            glint = 1.15 if wet else .96 if not blade else .42
            self.field.append((i, base[0] * gain, base[1] * gain, base[2] * gain,
                               self.shade.ray(p), leaf, .15 * sky, haze, glint, _galaxy(across, sky, grain),
                               water.rows.get(j)))
            if h > .59 and not reed and not wet:
                if grain < (.18 if not blade else .06):
                    self.stars.append((i, 1.19 + 2.86 * hashf(j, 301), tau * hashf(j, 302), sky))
                self.falling.append((i, along, h - .09 * along))
        count = (24, 21)[bank]
        self.swarm = Swarm(night, bank, points, gains, weights, 75., count, UP, moon.right)
        if bank and points:
            # The three card lanterns do not have a measurement. Give them
            # reflections of three distinct pools at the foot of this grove.
            low = sorted(range(len(points)), key=lambda j: points[j][1])
            low = low[:max(3, len(low) // 5)]
            low.sort(key=lambda j: _dot(points[j], moon.right))
            for k in range(3):
                part = low[k * len(low) // 3:(k + 1) * len(low) // 3] or low
                self.card.append(tuple(part))

    def frame(self, t):
        cl, moon, star, wind = _night_sky(t, self.bank)
        windphase = blown(t) * .53
        gusting = gust(t)
        u = story(t)[1]
        peak = ramp(u, .50, .558) * (1. - ramp(u, .65, .72))
        night = (1. - .16 * (1. - moon)) * (1. - .17 * peak)
        tilt = 16. + 240. * (.044 * sin(.124 * t) + .021 * cos(.309 * t))
        left = int(tilt)
        fraction = tilt - left
        mist_phase = -.173 * t
        breeze = .63 * gusting
        mist_gain = .46 * moon
        mist_crest = .44 * moon
        pixels = [None] * len(self.lamps.sites)
        energy = self.swarm.light(t)
        for i, image in self.disc:
            pixels[i] = Moon.paint(image, t, cl, star)
        for j, (i, r, g, b, ray, leaf, sky, haze, glint, band, wet) in enumerate(self.field):
            shaft = _shine(ray, wind) * moon
            dew = .5 + .5 * sin(leaf - windphase)
            dew *= dew
            shimmer = glint * (breeze * dew * dew + .76 * shaft)
            mist = haze * (mist_gain + mist_crest * sin(leaf + mist_phase))
            air = 0.
            if band:
                air = band[left]
                air += fraction * (band[left + 1] - air)
            light = night * (.77 + .72 * shaft + sky)
            r = r * light + 14 * shimmer + 17 * mist + 62 * air
            g = g * light + 51 * shimmer + 34 * mist + 75 * air
            b = b * light + 51 * shimmer + 59 * mist + 74 * air
            if b > 254 or g > 254:
                scale = 254. / max(g, b)
                r, g, b = r * scale, g * scale, b * scale
            if wet:
                sheen = .77 * moon * Water.reflect(t, wet)
                r, g, b = mix((r, g, b), (105., 188., 224.), sheen)
            pixels[i] = _lit((r, g, b), energy[j])
        # Slender shafts move across the paired stems, the displacement
        # between them determined by their actual separation and the moon.
        for i, y, x in self.reeds:
            dx = y + .57 * x + 32 * sin(.33 * t) + 11 * sin(.73 * t)
            r, g, b = mix(pixels[i], SILVER, .52 * moon * bell(dx / 23.))
            pixels[i] = .70 * r, .78 * g, .71 * b
        for i, rate, phase, height in self.stars:
            s = .5 + .31 * sin(rate * t + phase) + .19 * sin(.61 * t - phase)
            pixels[i] = mix(pixels[i], STAR, s * s * height * (.34 + .51 * moon))
        if star:
            age, _, direction = star
            for i, along, height in self.falling:
                when = .62 * (along if direction > 0 else 1. - along)
                w = flash(age - when, .212, .40) * bell((height - .80) / .17)
                pixels[i] = mix(pixels[i], METEOR, w)
        self.visitor.light(pixels, t)
        return self.lamps.read(pixels), energy

# -- the two ways in ---------------------------------------------------------------

class Look:
    """The mapped machine. Coordinates are transformed exactly once.

    Every call builds a private illumination buffer. A hub drawing only
    its own subset still sees light thrown by the rest of the grove.
    """
    def __init__(self, lights):
        self.lights = tuple(lights)
        table = room.read()
        night = Night(table)
        glass = room.screens(table, pc='second').get('cooler') if table else None
        lamps, cap, pump, leaves, groups = Lamps(), [], [], [], {}
        self.card, self.unknown = [], []
        for i, led in enumerate(self.lights):
            p = (room.place(led.at, table=table) if table else None) or led.at
            if p is None:
                lamps.add('none', ())
                if led.kind == 'aorus':
                    self.card.append(i)
                else:
                    self.unknown.append(i)
                continue
            if led.kind in ('titan', 'cap'):
                is_cap = led.kind == 'cap' or led.ring > 0
                (cap if is_cap else pump).append(p)
                lamps.add('cap' if is_cap else 'limb', (p,))
            else:
                leaves.append(p)
                groups.setdefault(led.device, []).append(i)
                blade = led.kind == 'rx' or led.ring >= (2 if led.kind == 'qx' else 1)
                lamps.add('blade' if blade else 'rim', (p,))
        if not glass and not (cap or pump) and groups:
            # A spare mapped case without an LCD gets the rear-fan moon too.
            def rear(device):
                x, y, z = middle([self.lights[j].at for j in groups[device]])
                return y - .82 * x
            for i in groups[max(groups, key=rear)]:
                j, = lamps.to[i]
                p, m = lamps.sites[j]
                cap.append(p)
                lamps.sites[j] = (p, 'disc' if m in ('blade', 'disc') else 'horn')
        center = middle(leaves) if leaves else (0., 0., 0.)
        moon = Moon(cap or pump or [center], center, glass)
        self.grove = Grove(lamps, moon, night, 1)

    def frame(self, t, devices=None):
        row, energy = self.grove.frame(t)
        for part, i in enumerate(self.card):
            if part < 3 and self.grove.card:
                pool = self.grove.card[part]
                # A single light behind each whole fan. Keep a short,
                # independent blink as well as the nearby reflected light.
                rms = math.sqrt(sum(energy[j] * energy[j] for j in pool) / len(pool))
                reflected = .36 * max(energy[j] for j in pool) + .69 * rms
                beat = (.5 + .5 * sin(tau * t / (4.73 + .49 * part) + 2.13 * part)) ** 5
                row[i] = _lit((5., 77., 59.), .55 * reflected + .25 * beat)
            else:
                h = .76 + .24 * sin(tau * t / 4.7 + part)
                row[i] = tuple(c * h for c in WORM)
        for i in self.unknown:
            row[i] = NIGHT(.68 + .18 * sin(.41 * t + i))
        return row if devices is None else [c for led, c in zip(self.lights, row) if led.device in devices]


class Placement:
    def __init__(self):
        _this_pc()
        self.table = table = room.read()
        self.fans = stage.fan_lights()
        self.slots = room.slots(table, fans=self.fans)
        self.multi = {(p['slot'], p['i']): tuple(map(tuple, p['spots']))
                      for p in room.lights(table, 'this') if 'spots' in p} if table else {}

    def at(self, key, i, fallback):
        row = self.slots.get(key, ())
        return row[i] if i < len(row) and row[i] is not None else fallback

    def spots(self, key, i, fallback):
        return self.multi.get((key, i)) or (self.at(key, i, fallback),)


def _first(where, night):
    mounts = {}
    for led in where.fans:
        mounts.setdefault(led.fan, []).append(where.slots['buf'][led.i])
    centers = {key: middle(row) for key, row in mounts.items()}
    back = max(centers, key=lambda key: centers[key][1] - .82 * centers[key][0])
    center = middle(list(centers.values()))
    moon = Moon(mounts[back], center)
    lamps = Lamps()
    for led in where.fans:
        if led.fan == back:
            m = 'horn' if led.outer else 'disc'
        else:
            m = 'rim' if led.outer else 'blade'
        lamps.add(m, (where.slots['buf'][led.i],))
    for i in range(15):
        lamps.add('water', where.spots('strip', i, center))
    for key in ('ram-0', 'ram-1'):
        for i in range(5):
            lamps.add('reed', where.spots(key, i, center))
    return Grove(lamps, moon, night, 0)

# -- under the hands ---------------------------------------------------------------

class Meadow:
    """The keyboard, dials and picture keys are one small stand of grass.
    The distance a firefly moves in a stroke is smaller here. For the one
    passing call, only the reeds within reach of the deck insect answer.
    """
    def __init__(self, where, night, shade):
        deck = night.deck
        top = deck.up if deck else (-1., 0., 0.)
        right = deck.right if deck else (0., 0., -1.)
        self.keys = tuple(i for i, *_ in kb_looks.KEYS)
        self.bar = tuple(i for i, _ in kb_looks.BAR)
        self.night = night
        self.lamps, self.leaves = [], []
        self.off = len(self.keys) + len(self.bar)
        points, gains, weights = [], [], []
        for slot, row, gain, density in (
                ('kb', self.keys, 1., 1.), ('kb', self.bar, .36, 0.),
                ('rings', range(8), .79, .55)):
            for i in row:
                self.lamps.append((slot, i))
                points.append(where.at(slot, i, PLACES['keys']))
                gains.append(gain)
                weights.append(density)

        # Depth up the keyboard, measured along the sheet of the deck.
        y = [_dot(p, top) for p in points[:len(self.keys)]]
        lo, hi = min(y), max(y)
        center = middle(points)
        edge = night.lantern or center
        self.reflections = []
        for j, p in enumerate(points):
            if j >= self.off:
                # Favour the edge where the warm keys can reach a dial.
                gap = min(dist(p, q) for q in points[:len(self.keys)])
                weights[j] += 1.47 * bell(gap / 45.)
            h = _span(_dot(p, top), lo, hi)
            x = _dot(_sub(p, center), right)
            phase = .042 * x + 3.4 * h + .37 * cos(.032 * x - 2.2 * h)
            if len(self.keys) <= j < self.off:
                base = NIGHT(.048 + .12 * (.50 + .50 * sin(x * .021)))
            else:
                deep = .98 - .75 * h + .089 * sin(.031 * x + h)
                base = NIGHT(max(.06, min(1., deep)))
            self.leaves.append((base, phase, .34 + .66 * ramp(h, .19, 1.), shade.ray(p)))
            if deck and dist(p, edge) < 78.:
                self.reflections.append((j, p, bell(dist(p, edge) / 51.)))
        self.swarm = Swarm(night, 2, points, gains, weights, 35.5, 13, top, right)

    def draw(self, t, wind, moon):
        energy = self.swarm.light(t)
        cue = self.night.passing(t)
        if cue:
            for j, p, w in self.reflections:
                energy[j] += .70 * w * passing_light(cue, p)
        phase = .64 * blown(t - .54)
        wet = .33 + .37 * gust(t - .4)
        colours = []
        for j, ((r, g, b), lean, height, ray) in enumerate(self.leaves):
            v = (.5 + .5 * sin(lean - phase)) ** 3
            frost = _shine(ray, wind) * moon
            glint = wet * v + 1.26 * frost
            c = (r + 11 * glint, g + (30 + 15 * height) * glint, b + 48 * glint * height)
            colours.append(_lit(c, energy[j]))
        return colours


class UnderGlass:
    """One low, slow lantern behind the uncovered keys.

    A key colour is a hardware write, not a pixel in a frame buffer.
    Replace the old stateful token bucket by a periodic allocation on the
    show clock. The two clear windows get twenty turns each, the other
    four five each, at most sixty writes a second in all. No two keys
    have the same slot. Sampling a new show time needs no prior frame.
    """
    def __init__(self, where, deck):
        windows = [(i, where.at('deck_keys', i, PLACES['keys'])) for i in DECK_KEYS]
        a, b = (where.at('deck_keys', i, PLACES['keys']) for i in (1, 2))
        up = deck.up if deck else (-1., 0., 0.)
        self.reach = .84 * max(1., dist(a, b))
        self.a, self.b, self.up = a, b, up
        self.windows = []
        for i, p in windows:
            # Two long strokes in open water, and slow moonlight behind
            # the pictures. Use their actual heights on the glass.
            row = _dot(_sub(p, a), up) / self.reach
            base = NIGHT(max(.19, min(.95, .37 - .22 * row)))
            period, start = {1: (3, 0), 2: (3, 2), 0: (12, 1), 6: (12, 4),
                             7: (12, 7), 8: (12, 10)}[i]
            self.windows.append((i, p, period, start, base, .047 * _dot(p, up)))

    def paint(self, out, t):
        tick = math.floor(t * 60.)
        for i, p, period, start, base, phase in self.windows:
            s = (tick - (tick - start) % period) / 60.
            dew = (.5 + .5 * sin(s * .51 - phase)) ** 2
            c = mix(base, DEW, .11 + .24 * dew)
            if i in (1, 2):
                k = math.floor((s + 1.1) / 3.87)
                dt = s - k * 3.87 - .21 * sin(2.21 * k)
                frac = .17 + .15 * sin(1.73 * k) + .42 * ramp(dt, -.25, .97)
                if k % 2:
                    frac = 1. - frac
                lift = self.reach * .37 * sin(1.72 * dt)
                q = tuple(x + (y - x) * frac + z * lift for x, y, z in zip(self.a, self.b, self.up))
                lamp = flash(dt + .69, .69, 2.11, 1.74) * bell(dist(p, q) / self.reach)
                c = mix(mix(c, HALO, lamp), HOT, lamp * lamp * .87)
            out[i] = c


class Bank:
    """Insects at the stand and in the mouse's small windows."""
    def __init__(self, where, night, shade, slot, indices, fallback, count, size, bank):
        self.lamps = Lamps()
        for i in indices:
            self.lamps.add('reed', where.spots(slot, i, fallback))
        points = [p for p, _ in self.lamps.sites]
        center = middle(points)
        axis = _unit(_sub(center, shade.moon.c))
        across = _unit(_cross(UP, axis))
        self.rows = []
        self.bank, self.indices = bank, indices
        for p in points:
            leaf = .022 * p[0] + .013 * p[2]
            height = .5 + .5 * _dot(_sub(p, center), across) / size
            base = NIGHT(.98 - .64 * min(1., max(0., height)))
            self.rows.append((base, leaf, shade.ray(p)))
        gains = [1.] * len(points)
        self.swarm = Swarm(night, bank, points, gains, gains, size, count, axis, across)

    def paint(self, out, t, wind, moon):
        phase = .57 * blown(t - self.bank * .28)
        energy = self.swarm.light(t)
        seen = []
        for base, tilt, ray in self.rows:
            glint = (.5 + .5 * cos(tilt - phase)) ** 3
            c = mix(base, DEW, .19 * glint + .78 * _shine(ray, wind) * moon)
            seen.append(c)
        for i, row in zip(self.indices, self.lamps.to):
            if len(row) == 1:
                j = row[0]
                out[i] = _lit(seen[j], energy[j])
            else:
                # One lamp, several windows. Combine incident light
                # before mapping it to colour. The rms makes an insect
                # visible even if it passed just one of the windows.
                rms = math.sqrt(sum(energy[j] ** 2 for j in row) / len(row))
                out[i] = _lit(_mean([seen[j] for j in row]), rms)


class Bankside:
    """Wide diffusers. Integrate across the pad's two lengths of shore.
    The posts behind the monitor throw two slices of mist on the wall.
    Both moons light the tops. Two broad reflections play at their feet.
    """
    def __init__(self, where, shade, other, night):
        self.water = []
        for key, fallback in ((mm700.EDGE, 'pad-edge'), (mm700.RIGHT, 'pad-right')):
            spots = where.spots('pad', key, PLACES[fallback])
            rays = [shade.ray(p) for p in spots]
            ray = tuple(sum(a) / len(a) for a in zip(*rays))
            # Exact integral of a moving sinusoid over discrete apertures.
            ripple = [p[0] * .0065 + p[2] * .0045 for p in spots]
            self.water.append((key, ray, sum(cos(x) for x in ripple) / len(spots),
                               sum(sin(x) for x in ripple) / len(spots)))
        posts = [where.spots('towers', i, PLACES['keys']) for i in range(lt100.LED_COUNT)]
        low = min(p[1] for row in posts for p in row)
        high = max(p[1] for row in posts for p in row)
        self.posts, self.feet = [], {}
        self.night = night
        # The four Corsair sails take ONE colour. Each sees a different
        # patch of the near canopy and a different solid angle of the far
        # crescent. The single exposure that minimises the sum of squared
        # errors is their mean. Average the Fourier coefficients once,
        # before the wind moves the shadows, then tone it as one light.
        sails = [where.at(slot, idx, PLACES[home]) for slot, idx, home in (
            ('kb', kb_looks.LOGO, 'keys'), ('mouse', nightsword.LOGO, 'mouse'),
            ('pad', mm700.LOGO, 'pad-right'), ('stand', st100.LOGO, 'stand'))]
        self.sail = tuple(sum(row) / len(sails) for row in zip(*(shade.ray(p) for p in sails)))
        self.far = 0.
        if other:
            self.far = sum(w / (1. + (dist(p, q) / 760.) ** 2)
                           for p in sails for q, w in other.samples) / (len(sails) * 9.)
        lights = shade.moon.light, other.light if other else shade.moon.light
        for i, row in enumerate(posts):
            p = middle(row)
            h = _span(p[1], low, high)
            if len(row) > 1:
                # One lamp behind an entire skirt of acrylic. Integrate
                # intensity and flight time over *all* the exposed spots.
                echoes = {}
                for a, b, _ in night.routes:
                    for source in (a, b):
                        d = [dist(q, source) for q in row]
                        weights = [1. / (1. + (r / 650.) ** 2) for r in d]
                        path = sum(r * w for r, w in zip(d, weights)) / sum(weights)
                        echoes[source] = sum(weights) / len(row), path / SIGHT
                self.feet[i] = (echoes, .009 * (p[2] - .46 * p[0]))
            else:
                # Follow a loose sheet of ground fog in world space. A
                # beam at the height of each moon widens with distance.
                phase = .0062 * p[2] - .011 * p[0]
                glints = []
                for source in lights:
                    d = dist(p, source)
                    glints.append((1. / (1. + (d / 760.) ** 2),
                                   .86 * source[1] - p[1], 25. + .039 * d))
                self.posts.append((i, NIGHT(1. - h), h, phase, glints))

    def pad(self, out, t, wind, moon):
        phase = .43 * t + .52 * sin(t * .24)
        for key, ray, x, y in self.water:
            ripple = .5 + .5 * (x * cos(phase) + y * sin(phase))
            shaft = _shine(ray, wind) * moon
            if key == mm700.EDGE:
                out[key] = mix((2., 54., 23.), (4., 101., 61.), .68 * ripple + 1.28 * shaft)
            else:
                out[key] = mix((8., 79., 36.), (83., 141., 23.), .72 * ripple + .76 * shaft)

    def towers(self, out, t):
        first, second = moonlight(t - 4.31), moonlight(t)
        a, b = .17 * t, blown(t) * .147
        for i, (r, g, blue), h, phase, glints in self.posts:
            low = .41 + .116 * sin(phase + a) + .046 * sin(2.35 * phase - b)
            mist = bell((h - low) / .14)
            ripple = .5 + .5 * sin(2.43 * phase - b + 12.5 * h)
            (l, x, w), (m, y, v) = glints
            beam = (l * first * bell((x + 44. * sin(.97 * phase - a)) / w)
                    + m * second * bell((y + 33. * cos(.61 * phase + b)) / v))
            glimmer = beam * (.72 + .27 * ripple)
            air = mist * (.51 + .49 * ripple) * (.51 + .40 * (l * first + m * second))
            out[i] = (r + 58 * air + 101 * glimmer,
                      g + 77 * air + 122 * glimmer, blue + 63 * air + 113 * glimmer)

        k = math.floor(t / P0)
        beats = [self.night.beat(n) for n in (k - 1, k, k + 1)]
        for i, (paths, phase) in self.feet.items():
            # A slow footlight alone. During the exchange the nearer
            # grove dominates. Broaden a train into one long reflection
            # so the wall stays quiet even during the triple flashes.
            local = (.5 + .5 * sin(1.47 * t - phase + .4 * sin(a))) ** 2
            answer = 0.
            for u, _, count, _, _, ends in beats:
                listen = ramp(u, .243, .34) * (1. - ramp(u, .661, .75))
                if not listen:
                    continue
                for source, when in ends:
                    w, delay = paths.get(source, (0., 0.))
                    age = t - when - delay - .5 * GAP * (count - 1)
                    answer += listen * w * bell(age / (.43 + .256 * count))
            out[i] = _lit((2., 82., 44.), .32 * local + 1.25 * answer)


class Scene:
    """The grove behind the glass, and the near meadow."""
    palette = staticmethod(FIREFLY_PALETTE)

    def __init__(self):
        where = Placement()
        self.night = Night(where.table)
        self.grove = grove = _first(where, self.night)
        self.count = len(where.fans)
        self.keys = Meadow(where, self.night, grove.shade)
        self.glass = UnderGlass(where, self.night.deck)
        self.mouse = Bank(where, self.night, grove.shade, 'mouse',
                          (nightsword.FRONT, nightsword.SCROLL, nightsword.REAR),
                          PLACES['mouse'], 1, 67., 4)
        self.stand = Bank(where, self.night, grove.shade, 'stand', tuple(st100.BAND),
                          PLACES['stand'], 2, 97., 3)
        cooler = room.screens(where.table, pc='second').get('cooler') if where.table else None
        other = Moon((), grove.moon.c, cooler) if cooler else None
        self.bank = Bankside(where, grove.shade, other, self.night)
        # One immutable result per show instant. No dt, phase accumulator
        # or colour carried forward, including when revisiting a scene.
        self._case = self._desk = None

    def _picture(self, t):
        got = self._case
        if got is None or got[0] != t:
            got = self._case = (t, self.grove.frame(t)[0])
        return got[1]

    def render(self, frame, t, dt):
        frame.buf[:] = self._picture(frame.show)[:self.count]

    def render_case(self, show):
        row = self._picture(show)[self.count:]
        # Only the first 15 addresses emerge through the case.
        strip = row[:15] + [NIGHT(.30)] * 49
        # The three unplaced board sections run slow fades on the chip.
        # Changing their programmes every frame restarts those fades.
        return strip, (row[15:20], row[20:25]), [(131, 175, 30), (4, 145, 44), (3, 117, 88)]

    def _near(self, t):
        got = self._desk
        if got is None or got[0] != t:
            _, moon, star, wind = _night_sky(t, 0)
            keys = self.keys.draw(t, wind, moon)
            # Moonlight on all four sails. At a full exchange their
            # reflections take both calls. Otherwise they breathe gently.
            v = .5 + .5 * cos(.82 * t + .49 * sin(.37 * t))
            shine = 0.
            k = math.floor(t / P0)
            for beat in (k, k + 1):
                u, _, count, _, _, ends = self.night.beat(beat)
                listen = ramp(u, .23, .34) * (1. - ramp(u, .64, .76))
                for _, origin in ends:
                    for i in range(count):
                        age = t - origin - i * GAP
                        shine = max(shine, listen * flash(age + .24, .24, .72 if count > 1 else 1.10))
            near = moon * _shine(self.bank.sail, wind)
            far = moonlight(t) * self.bank.far
            pearl = .26 + .21 * v + .33 * moon + .88 * near + .23 * far
            sky = mix((77., 99., 137.), (151., 172., 209.), min(1., pearl))
            logo = mix(sky, (217., 243., 223.), shine)
            if star:
                logo = mix(logo, METEOR, .73 * flash(star[0] - .15, .29, .72))
            got = self._desk = t, keys, logo, wind, moon
        return got

    def render_kb(self, frame, t, dt):
        _, colours, logo, _, _ = self._near(frame.show)
        for j in range(self.keys.off):
            frame.kb[self.keys.lamps[j][1]] = colours[j]
        frame.kb[kb_looks.LOGO] = logo

    def render_mouse(self, frame, t, dt):
        s, _, logo, wind, moon = self._near(frame.show)
        self.mouse.paint(frame.mouse, s, wind, moon)
        wheel = nightsword.SCROLL
        frame.mouse[wheel] = mix(frame.mouse[wheel], SILVER, .31 * moon)
        frame.mouse[nightsword.LOGO] = logo

    def render_stand(self, frame, t, dt):
        s, _, logo, wind, moon = self._near(frame.show)
        self.stand.paint(frame.stand, s, wind, moon)
        frame.stand[st100.LOGO] = logo

    def render_pad(self, frame, t, dt):
        s, _, logo, wind, moon = self._near(frame.show)
        self.bank.pad(frame.pad, s, wind, moon)
        frame.pad[mm700.LOGO] = logo

    def render_towers(self, frame, t, dt):
        self.bank.towers(frame.towers, frame.show)

    def render_deck(self, frame, t, dt):
        self.glass.paint(frame.deck_keys, frame.show)

    def render_rings(self, frame, t, dt, dials):
        """Only the rings can feel a touch. A turn carries a firefly."""
        colours = self._near(frame.show)[1]
        first = self.keys.off
        for i in range(8):
            c = colours[first + i]
            if dials:
                dial = dials[i // 4]
                head, trail = dial.ride(RING_ANGLE[i % 4])
                press = 0. if dial.pressed is None else flash(dial.pressed, .20, .76)
                c = _lit(c, .43 * trail + 2.22 * max(press, head))
            frame.rings[i] = c

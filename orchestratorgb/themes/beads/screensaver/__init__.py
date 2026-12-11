"""beads: a room of rain, in extreme slow motion.

Out of the dark overhead, across the whole width and far into the depth, liquid
comes down in every stage of a drip at once: round-tipped fingers fattening, tips
sagging into pears, necks thinning to threads a hair thick, beads falling and
wobbling with pearls behind them. Under it all a pool takes them in, throws up a
crown, sends rings out, mirrors whatever falls toward it, and answers a bead with
a column of its own that (under a great one) throws a pearl back up. Between the
drips come rows of small pearls, with nothing joining them: they come down slowly in
pairs, the bigger catching the smaller, each reaching a point toward the other, and
the two closing into one that rings and goes on faster. Every
body carries a stretch of the theme's fade: teal overhead, pink at the pool.

How it is drawn: by following rays. Every piece of liquid is a stack of round parts
whose outline is a parabola (geo.glsl), so a ray meets it exactly by solving one
quadratic, as it would a ball. pose.comp works out where every drip's parts are
from its round's age alone; who.vert/who.frag find the part in front of each pixel;
shade.frag then follows the light: mirrored off the front, bent in and from wall to
wall inside (the room upside down in every bead), off the pool and on to the next
bead, until it reaches the studio's lamps (studio.frag, a small picture a ray looks
its light up in). A ray finds the few drips it could meet by walking a grid on the
floor; no pixel ever asks every bead. Black pixels do almost nothing.

Python does next to nothing per frame: the clock as whole ticks, the eye's slow
drift, and thirty times a second the lamps.

Switches (`--set name=value`, to measure what a part costs; the defaults are what runs):
  walk_rays=0   mirrored and bent rays look the studio up at once; none is walked through the room
  bounces=N     times a ray may be mirrored on a sheet and go on (1)
  deep=N        times a ray that has come through one ball is walked on to the next (2; 0 = it looks the studio up)
  mirror_from=X a bead's front is walked through the room only from this much mirror up (0.03; 0 = always, 2 = never)
  legs=N        walls a ray inside a bead may go to (3)
  pool=0        the pool is not drawn;  rings=0  no rings on it;  pool_light=0  no light in it
  strings=X     the share of drips that let go rows of small pearls instead of beads (0.3)
  apart=X       the least distance between two drips (layout.APART): smaller = more of them
  halo=X        the shared glow on top (0.2; 0 = none)
  sway=0        the eye stands still;  walk=N  cells a ray may walk (28)
  start=S       the scene's clock is S seconds ahead (`start=36000` shows hour ten)
"""
import math
import struct

from ....screensaver.engine import Scene

from . import layout as L

# the theme's fade (orchestratorgb/themes/looks.py PALETTE), read as Display-P3 so an OLED shows it at full strength
FADE = [(0.00, (30, 255, 130)), (0.10, (0, 224, 255)), (0.45, (34, 51, 230)),
        (0.75, (138, 34, 224)), (1.00, (255, 20, 147))]


def _linear(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _oklab(c):
    r, g, b = c
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _from_oklab(c):
    L_, a, b = c
    l = (L_ + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L_ - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L_ - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def fade_table(n=256):
    """The fade as n linear colours, joined in Oklab so no stretch of it goes grey."""
    stops = [(t, _oklab(tuple(_linear(v) for v in rgb))) for t, rgb in FADE]
    out = []
    for i in range(n):
        t = i / (n - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t <= t1:
                f = (t - t0) / (t1 - t0)
                rgb = _from_oklab(tuple(a + (b - a) * f for a, b in zip(c0, c1)))
                out += [max(v, 0.0) for v in rgb] + [1.0]
                break
    return out


def _norm(v):
    length = math.sqrt(sum(x * x for x in v))
    return tuple(x / length for x in v)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def light(direction, width, height, radiance, roundness=0.3, soft=0.15, fall=0.4, tint=(1.0, 1.0, 1.0)):
    """A soft box at infinity: the way to it, its half width and height (as tangents), its
    light, how round its corners are, how soft its edge is, and how far it falls off from
    its middle (0 = even)."""
    c = _norm(direction)
    u = _norm(_cross((0.0, 1.0, 0.0), c)) if abs(c[1]) < 0.98 else (1.0, 0.0, 0.0)
    w = _cross(c, u)
    return (*c, roundness), (*u, width), (*w, height), (*(radiance * t for t in tint), soft), fall


def turned(direction, yaw, lift=0.0):
    x, y, z = direction
    c, s = math.cos(yaw), math.sin(yaw)
    return (c * x + s * z, y + lift, c * z - s * x)


def studio(t):
    """The lamps at scene time t. +z is away from the eye, so a light with z > 0 stands behind
    the rain and is seen THROUGH the beads; one with z < 0 is mirrored on their fronts. None
    stands where the eye's own rays, or their mirror images in the flat sheets, look: within
    about 22 degrees of the horizon ahead. So a still pool and a still ceiling are black, and
    only what moves on them (a ring's slope, a bead) catches light.
    Each drifts a little at its own slow pace, so the mirror images slide even over still liquid."""
    sway, nod = 0.22 * math.sin(0.083 * t + 0.5), 0.07 * math.sin(0.057 * t)
    return [
        light(turned((-0.42, 0.60, -0.68), sway, nod), 0.58, 0.30, 34.0, 0.4, 0.5, 0.85),             # key: a big soft box, up front
        light(turned((0.86, 0.12, -0.50), 0.25 * math.sin(0.071 * t + 2.0)), 0.05, 0.85, 14.0, 1.0, 0.4, 0.3),   # a tall strip, right
        light(turned((-0.88, 0.14, 0.45), 0.2 * math.sin(0.043 * t + 4.0)), 0.08, 0.80, 3.2, 1.0, 0.5, 0.3),    # kicker: behind, left
        light((0.10 * math.sin(0.050 * t), 0.68, 0.73), 1.3, 0.20, 4.5, 0.6, 0.5, 0.5),             # a long box up behind: the beads' inner light
        light((0.0, 1.0, 0.12), 0.5, 0.5, 2.5, 0.6, 0.8, 0.6),                                     # straight above
        light((0.12 * math.sin(0.037 * t + 1.0), -0.50, 0.87), 1.1, 0.09, 1.6, 1.0, 0.8, 0.6),      # a low bar behind, under the pool
        light((0.2 + 0.5 * sway, -0.62, -0.76), 1.0, 0.22, 3.0, 0.6, 0.9, 0.9),                    # a soft box low in front
    ]


def lamps(t):
    """Two bare lamps: the hard, small glints. One up front (mirrored on every bead), one up
    behind (seen through them, and on the steep side of a ring)."""
    sway, nod = 0.22 * math.sin(0.083 * t + 0.5), 0.07 * math.sin(0.057 * t)
    a = _norm(turned((0.30, 0.55, -0.78), sway, nod))
    b = _norm(turned((-0.35, 0.52, 0.78), 0.3 * math.sin(0.061 * t + 1.0)))
    return (*a, 150.0), (*b, 60.0)


NL = 7

# --- how the liquid takes the light (shade.frag) -----------------------------------------------
LOOK = {
    'C_TOP': 0.16,           # where on the fade a body by the ceiling is (0 teal .. 1 pink) ...
    'C_BOT': 0.90,           # ... and one down at the pool
    'C_STRETCH': 0.32,       # how much of the fade a body spreads over one radius of its own height
    'DEEP': 0.07,            # the liquid's own light where it is thickest
    'OWN': 0.50,             # ... and where it is thinnest
    'THIN': 0.60,            # the depth, in the body's radii, over which it goes from the one to the other
    'FAR_OWN': 1.0,          # the same light on a body seen in a mirror or through another
    'THREAD_OWN': 0.45,      # a string's thread beside a bead: it is thin, and would glow like a lamp
    'ROOT_DIM': 0.9,
    'ROOT_DEEP': 0.06,       # ... and from how far under the ceiling
    'ROOT_FADE': 0.15,       # the last stretch under the ceiling over which a drop comes out of the dark        # how much darker a hanging drop is where it runs into the ceiling
    'GATHER': 1.6,           # the bright spot of gathered light on a body's far side, away from the key
    'GATHER_TIGHT': 22.0,    # ... and how small it is
    'TINT': 0.85,            # how purely its own colour light is that has crossed a body
    'TINT_DEPTH': 0.7,       # ... the depth (radii) over which it gets there
    'REACH': 9.0,            # ... and over which it dims to a third
    'SHEET_F0': 0.035,       # how much a sheet mirrors seen square on ...
    'SHEET_POW': 4.0,        # ... and how fast that grows toward a flat look (5 = plain water)
    'PEAK': 6.0,             # the brightest a pixel is drawn (the screen shows about 3; the rest feeds the glow round a glint)
    'GLINT_PX': 60.0,        # a mirror rounder than this many pixels shows the bare lamps sharp; a smaller one, wider and dimmer
    'POOL_WIDE': 3.0,        # how many times wider the bare lamps are taken when mirrored on a sheet's ripples
    'FAR_DIM': 0.38,         # how bright the far end of the room is beside the near end
    'SHEET_FAR': 8.0,        # how deep into the room the sheets are drawn at all
    'FOLLOW_FROM': 0.02,     # a mirror image fainter than this is not followed further
    'CEIL_WAVE': 0.015,      # how uneven the film under the ceiling is
    'CEIL_MIRROR': 0.30,     # the ceiling's mirror beside the pool's (1 = alike): a ghost of each drop, not its twin
    'POOL_SWELL': 0.012,     # the slope of the pool's own slow breathing
    'LENS_FOCUS': 1.59,      # where a bead brings the light from above to a point, in radii under its middle
    'SPOT_LIGHT': 0.030,     # the light a falling bead gathers onto the pool, when its disc is as wide as the bead
    'SPOT_MOST': 2.4,        # ... and at its sharpest
    'STAIN_LIGHT': 0.9,      # the colour a landed bead leaves in the pool
    'STAIN_FADE': 2.6,       # ... seconds to a third
    'STAIN_LIFE': 10.0,
    'RING_WAVE': 0.040,      # a ring's crest to the next
    'RING_STEEP': 0.55,      # how steep a fresh ring is
    'RING_CALM': 0.45,       # how fast the crests die down behind the front
    'RING_FADE': 4.5,        # seconds for a ring to lose two thirds of its steepness
    'CROWN_STEEP': 0.6,      # the crown a landing throws up: how steep its one crest is ...
    'CROWN_SPEED': 0.30,     # ... how fast it runs out ...
    'CROWN_FADE': 0.55,      # ... and the seconds it takes to lose two thirds
}


def scatter(rng, apart=L.APART):
    """Places for the drips: none nearer than APART to another, no rows (Bridson's blue noise).
    Returns [(x, z)], nearest first."""
    cell = apart / math.sqrt(2.0)
    taken = {}

    def inside(x, z):
        return L.Z_NEAR <= z <= L.Z_FAR and abs(x) <= L.SIDE_K * z + L.SIDE_0

    def free(x, z):
        i, j = int(x // cell), int(z // cell)
        for a in range(i - 2, i + 3):
            for b in range(j - 2, j + 3):
                other = taken.get((a, b))
                if other is not None and (other[0] - x) ** 2 + (other[1] - z) ** 2 < apart ** 2:
                    return False
        return True

    def add(x, z):
        taken[(int(x // cell), int(z // cell))] = (x, z)
        active.append((x, z))
        points.append((x, z))

    points, active = [], []
    add(rng.uniform(-0.3, 0.3), L.Z_NEAR + 0.3)
    while active and len(points) < L.NS_MAX:
        i = rng.randrange(len(active))
        bx, bz = active[i]
        for _ in range(14):
            a, d = rng.uniform(0.0, 2.0 * math.pi), rng.uniform(apart, 1.8 * apart)
            x, z = bx + d * math.cos(a), bz + d * math.sin(a)
            if inside(x, z) and free(x, z):
                add(x, z)
                break
        else:
            active[i] = active[-1]
            active.pop()
    # far away they stand thinner: in the picture the far ones crowd together anyway
    thin = L.Z_NEAR + 0.42 * (L.Z_FAR - L.Z_NEAR)
    points = [p for p in points if rng.random() > 0.6 * max(p[1] - thin, 0.0) / (L.Z_FAR - thin)]
    return sorted(points, key=lambda p: p[1])


class Beads(Scene):
    BLOOM = 0.2                                  # a tight halo round the lit liquid; the void stays black
    BLOOM_WEIGHTS = (1.0, 0.9, 0.6, 0.35, 0.2, 0.1)

    def setup(self):
        kit, rng = self.kit, self.kit.rng
        opt = kit.opt
        self.bounces = int(opt('bounces', 1))        # times a ray may be mirrored on a sheet and go on
        self.deep = int(opt('deep', 2))              # times a ray that has come through one ball is walked on to the next
        self.mirror_from = float(opt('mirror_from', 0.03))   # a bead's front is walked through the room from this much mirror up
        self.rings_on = int(opt('rings', 1))         # the pool's rings
        self.glow_on = int(opt('pool_light', 1))     # the light in the pool
        self.sway = float(opt('sway', 1.0))          # the eye's slow drift
        self.strings = float(opt('strings', 0.3))    # the share of drips that are strings of pearls
        self.walk = int(opt('walk_rays', 1))         # 0: mirrored and bent rays look the studio up at once, none is walked through the room
        self.pool_on = int(opt('pool', 1))           # 0: the pool is not drawn
        self.start = float(opt('start', 0.0))        # seconds the scene's clock is ahead: `--set start=36000` shows hour ten
        self.BLOOM = float(opt('halo', self.BLOOM))  # the shared glow on top (0 = none)
        defines = {name: f'({value!r})' if isinstance(value, float) else value for name, value in {
            'Y_CEIL': L.Y_CEIL, 'Y_POOL': L.Y_POOL, 'FOCAL': L.FOCAL, 'PITCH_C': math.cos(L.PITCH), 'PITCH_S': math.sin(L.PITCH), 'CELL': L.CELL, 'GX0': L.GX0, 'GZ0': L.GZ0,
            'GX': L.GX, 'GZ': L.GZ, 'MSEG': L.MSEG, 'HEAD': L.HEAD, 'NRING': L.NRING, 'NEV': L.NEV, 'TPS': L.TPS,
            'MAP_U': L.MAP_U, 'MAP_W': L.MAP_W, 'MAP_H': L.MAP_H, 'MAP_Z0': L.MAP_Z0, 'MAP_Z1': L.MAP_Z1, 'GRAVITY': L.GRAVITY, 'T_NECK': L.T_NECK,
            'BETA': L.BETA, 'RING_SPEED': L.RING_SPEED, 'RING_LIFE': L.RING_LIFE, 'IOR': L.IOR, 'BASE': L.BASE,
            'PAD': L.PAD, 'NL': NL, 'ENV_PER_RADIAN': L.ENV_N / math.pi, 'NRAY': 8, 'LEGS': int(opt('legs', 3)), 'MAXWALK': int(opt('walk', 28)),
            'LAMP_FULL': math.cos(math.radians(2.0)), 'LAMP_EDGE': math.cos(math.radians(2.7)),
            'GATHER_AT': 'normalize(vec3(0.55, -0.66, -0.51))', **LOOK}.items()}

        # the drips: where each stands, its greatest bead, its place in its round
        places = scatter(rng, float(opt('apart', L.APART)))   # the least distance between two drips: smaller = more of them
        self.count = len(places)
        sites, lists = [], [[] for _ in range(L.GX * L.GZ)]
        for i, (x, z) in enumerate(places):
            radius = L.R_SMALL + (L.R_GREAT - L.R_SMALL) * rng.random() ** 1.6
            string = rng.random() < self.strings            # a string of pearls instead of a drip
            period = round(rng.uniform(*(L.STRING_PERIOD if string else L.PERIOD)) * L.TPS)
            sites.append(struct.pack('4f4i', x, z, radius, rng.uniform(-0.12, 0.12),
                                     period, rng.randrange(period), rng.randrange(1 << 30), int(string)))
            reach = L.BASE * radius + L.PAD
            for cx in range(int((x - reach - L.GX0) // L.CELL), int((x + reach - L.GX0) // L.CELL) + 1):
                for cz in range(int((z - reach - L.GZ0) // L.CELL), int((z + reach - L.GZ0) // L.CELL) + 1):
                    if 0 <= cx < L.GX and 0 <= cz < L.GZ:
                        lists[cz * L.GX + cx].append(i)
        cells = []
        for found in lists:
            found = found[:L.PER_CELL]                       # (the most seen over 400 scatterings is 5)
            cells += [float(i) for i in found] + [-1.0] * (L.PER_CELL - len(found))
        self.sites = kit.buffer(data=b''.join(sites))
        self.cells = kit.texture(2 * L.GX, L.GZ, 'rgba32f', filter='nearest', data=kit.floats(cells))
        self.pose = kit.texture(L.NS_MAX, L.ROWS, 'rgba32f', filter='nearest')
        self.events = kit.texture(L.NS_MAX, L.NEV, 'rgba32f', filter='nearest')
        self.pal = kit.texture(256, 1, 'rgba16f', data=kit.floats(fade_table()))

        self.pose_program = kit.program(cs='pose.comp', defines=defines)
        self.who_program = kit.program(fs='who.frag', vs='who.vert', defines=defines)
        self.studio_program = kit.program('studio.frag', defines=defines)
        self.rings_program = kit.program(fs='rings.frag', vs='rings.vert', defines=defines)
        self.glow_program = kit.program(fs='glow.frag', vs='glow.vert', defines=defines)
        self.shade_program = kit.program('shade.frag', defines=defines)

        self.who = kit.target(fmt='rgba8', filter='nearest', depth=True)
        self.env = kit.target(size=(L.ENV_N, L.ENV_N), fmt='rgba16f', mips=True)    # (coarser copies for rays that fan out wide)
        self.pool = kit.target(size=(L.MAP_W, L.MAP_H), fmt='rgba16f', filter='linear')
        self.glow = kit.target(size=(L.MAP_W, L.MAP_H), fmt='rgba16f', filter='linear')
        self.out = kit.target()
        self.lit = None                                      # the moment the studio's picture was last drawn for

    def eye(self, t):
        """Where the eye is: it drifts, slowly and never the same way twice, so the rain's depth
        shows and no drop keeps to the same pixels for long."""
        s = self.sway
        return (s * (0.30 * math.sin(0.031 * t) + 0.12 * math.sin(0.0173 * t + 1.3)),
                s * 0.03 * math.sin(0.023 * t + 0.7),
                s * 0.10 * math.sin(0.019 * t + 2.1))

    def render(self, frame):
        kit = self.kit
        now = frame.t + self.start                           # (a Python float keeps a tick apart for longer than the screen will last)
        ticks = int(now * L.TPS)
        cam = self.eye(now)
        kit.compute(self.pose_program, ((self.count + 15) // 16,),
                    {'uCount': self.count, 'uTicks': ticks, 'uTickFrac': now * L.TPS - ticks, 'uCam': cam,
                     'uHair': 0.9 / (L.FOCAL * frame.h)},
                    buffers={0: self.sites}, images={0: (self.pose, 'w'), 1: (self.events, 'w')})
        moment = int(now * 30.0)                         # the lamps drift slowly: their picture is redrawn 30 times a second
        if moment != self.lit:
            self.lit = moment
            rig = studio(moment / 30.0)
            kit.draw(self.studio_program, self.env, {
                'uLc': ('4fv', [v for l in rig for v in l[0]]), 'uLu': ('4fv', [v for l in rig for v in l[1]]),
                'uLw': ('4fv', [v for l in rig for v in l[2]]), 'uLe': ('4fv', [v for l in rig for v in l[3]]),
                'uLf': ('1fv', [l[4] for l in rig])})
            self.env.tex.mipmaps()
            self.lamps = lamps(moment / 30.0)
        on_map = {'uPose': self.pose, 'uEvents': self.events, 'uCam': cam}
        kit.clear(self.pool)
        if self.rings_on:
            kit.draw_instances(self.rings_program, self.pool, self.count * L.NRING, uniforms=on_map, blend='add')
        kit.clear(self.glow)
        if self.glow_on:
            kit.draw_instances(self.glow_program, self.glow, self.count * 2, uniforms={**on_map, 'uPal': self.pal}, blend='add')
        kit.clear(self.who)
        res = (float(frame.w), float(frame.h))
        kit.draw_instances(self.who_program, self.who, self.count * L.MSEG, blend=None, depth='test',
                           uniforms={'uPose': self.pose, 'uCam': cam, 'uRes': res})
        kit.draw(self.shade_program, self.out, {
            'uRes': res, 'uDrift': tuple(math.fmod(rate * now, 2.0 * math.pi) for rate in (0.19, -0.12, 0.14, 0.09)), 'uCam': cam, 'uPose': self.pose, 'uCells': self.cells,
            'uWho': self.who, 'uEnv': self.env, 'uPool': self.pool, 'uGlow': self.glow, 'uPal': self.pal,
            'uLampA': self.lamps[0], 'uLampB': self.lamps[1], 'uBounces': self.bounces, 'uDeep': self.deep, 'uMirrorFrom': self.mirror_from,
            'uWalk': self.walk, 'uPoolOn': self.pool_on})
        return self.out


SCENE = Beads

"""Ember: a bed of burning hardwood coals at night, seen close and low through a
fast lens. Two charred logs lie in it: a long one going away to the left, and
a short thick one with its broken end to the lens, in the plane of focus.

The coals do not move, so everything costly is done once, when the scene starts
(`bake`, about a second): the bed is built as a solid shape (scene.glsl), the
camera's view of it is traced (bake_march), and it is lit and photographed
through the lens at LEVELS heats (bake_shade, bake_lens, bake_join) into one 3D
texture. What is left for every frame is the fire itself:

- heat.frag: how hot each point of the bed is now. Air crosses the bed in
  gusts (`weather`): irregular breaths, and now and then a roar. Coals flare
  fast and cool slowly. Each pixel of final.frag then only looks its heat up.
- flame_sim.frag, flame.glsl: a few small flames. Each is gas kept in a small
  tile: it leaves a seam, rises faster the higher it gets, is thrown about by
  eddies and burns out (`fire` says which seams burn). Nothing is a drawn shape.
- spark.comp / spark.vert: pockets pop and throw sparks; the lens spreads the
  ones out of focus into soft discs.
- the air over the bed (air_move.frag, air_press.comp, air_still.frag,
  air_gas.frag): a small simulation of real gas over the whole picture. Heat
  lifts it, it rolls up into curls, gusts push it. It carries smoke: threads
  from points of the logs that smoulder, and what a flame leaves where it
  burns out. Smoke has no light of its own: it shows by the bed's glow and by
  the flames (bed.frag, firelight.glsl, smoke.frag), and its heat bends what
  is behind it. The same air carries everything else that is loose:
- flecks that work loose from glowing places of the bed and rise as far as
  they last (spark.comp's uRise), a few from right under the lens as wide soft
  discs; and flakes of ash that moving air lifts, lit by the fire (ash.comp,
  ash.vert).
- on the coals themselves: grains of char along the cracks that glow when the
  air rouses them (glint_place.comp, glint.vert), and the glow itself wavering
  grain by grain where the lens is sharp (final.frag).

`prime` draws all of it once before the first frame, so nothing is built by
the card in the middle of the first breath or the first roar.

Each part beyond the coals, the flames and the sparks has a named switch
(`--set name=value` in the tools; the screen saver itself runs the defaults):
air (0: no air, and so no smoke and no bending), smoke, shimmer (the bending;
off as it runs, it hardly shows), risers (0, or 2 for twice as many), near (the
share of the risers that rise at the lens), ash (0, or 2), glints, grain;
air_rows and gas_fine set how fine the air is kept.
"""
import math
import struct

from ....screensaver import gl as G
from ....screensaver.engine import Frame, Scene
from ...looks import hashf
from ..field import (AIR_SPEED, DILUTION, ROAR_SHAPE, ROAR_SLOT, Draft, dot,
                     gust_age, pressure, roar_shape, sub)


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    length = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / length for c in v)


# --- the camera (lengths in lumps: 1.0 is about one lump of coal across) ---------
CAM_POS = (0.0, 1.0, 0.0)
PITCH = math.radians(2.5)       # looking down by this much
FOCAL = 1.55                    # focal length in picture heights (a longish lens)
FOCUS = 3.6                     # distance of the plane in perfect focus
LENS_FAR = 0.034                # blur radius of a point infinitely far, in picture heights
LENS_MAX = 0.08                 # the widest blur allowed (things right at the lens)
LENS_TAPS = 1536                # most samples per pixel when the lens blur is baked
MARGIN = 0.02                   # the bake is this much larger all round (picture heights): room to drift

# --- the heat levels the bed is photographed at --------------------------------
LEVELS = 8                      # each is a full picture in memory (about 94 MB at 5120 x 2160)
HEAT_MAX = 1.26                 # the hottest of them; a roar reaches about 1.0

VORO_SIZE, VORO_CELLS = 192, 8
GRAIN_ROUND = 4.4               # crack cells per lump of length round a log's end
ROW_WIDTH = 0.21                # mean width of a row of blocks on a log's round (the alligatoring), lumps
GRID = (-16.0, 0.0, 64, 40)     # x0, z0, cells across, cells deep
GRID_PER_UNIT = 2.0
SLOTS = 16
VIEW = ''
ALL_FLAMES = False
BASIS = 'r11g11b10f'

# --- the bed's layout ------------------------------------------------------------
EYE_CAP = (1.30, 0.32, FOCUS + 0.03)     # the middle of the lead log's end face: in the plane of focus
EYE_AIM = (-0.17, 0.04, -1.0)            # the way that end faces (toward the lens, a little left)
EYE_RADIUS, EYE_HALF = 0.56, 1.15
LONG_NEAR, LONG_FAR = (0.20, 0.20, 4.08), (-5.4, 0.30, 5.05)     # the long log's two ends
LONG_RADIUS = 0.50
HEART = (0.62, 3.62)                     # x, z of the open hollow where the deep bed shows

# --- the flames ------------------------------------------------------------------
FLAME_TILE = (128, 256)          # each flame's gas is kept in a tile of this many texels (flame_sim.frag)
FLAME_SPEED = 2.4                # lumps a second the gas leaves the seam at: it streams, it does not sway
FLAME_STANDING = 2               # most flames standing while the air is still
FLAME_LIT_S = (2.5, 6.0)         # a flame lives this long over its seam, then lets go
FLAME_GAP_S = (2.0, 9.0)         # ... and this long passes before another is lit
FLAME_LICK_S = (0.7, 2.0)        # a breath of air can raise a brief lick where there was none
FLAME_WRAP = 512.0               # the flames' clock starts again this often (they are out when it does)
FLAME_LIGHT = 0.15               # how much a small flame lights the coals round it


def on_long_log(back):
    """A point along the top of the long log, just behind its crest, `back` lumps from its near end."""
    along = unit(tuple(n - f for n, f in zip(LONG_NEAR, LONG_FAR)))
    return (LONG_NEAR[0] - along[0] * back, LONG_NEAR[1] - along[1] * back + 0.90 * LONG_RADIUS,
            LONG_NEAR[2] - along[2] * back + 0.42 * LONG_RADIUS)


def flame_sites():
    """Where flames can stand, the first three with a baked matte (the bed in front of
    them): (middle of the seam, half length of the seam, tile width, height of the gas
    with the air still (lumps), which baked light it throws on the bed, most lean to
    the right, how often it is the one picked)."""
    aim = unit(EYE_AIM)
    behind_eye = tuple(c - a * 0.5 for c, a in zip(EYE_CAP, aim))
    return ((on_long_log(0.30), 0.06, 0.44, 0.34, 0, 0.30, 1.2),                           # its near end: all but in focus
            (on_long_log(1.6), 0.08, 0.44, 0.38, 1, 0.5, 1.2),
            (on_long_log(3.1), 0.08, 0.44, 0.40, None, 0.5, 1.0),
            ((behind_eye[0] + 0.34, behind_eye[1] + 0.90 * EYE_RADIUS, behind_eye[2]), 0.05, 0.44, 0.30, 2, 0.5, 0.45),
            ((-0.6, 0.78, 7.2), 0.14, 0.66, 0.50, None, 0.5, 0.7),                         # far back, soft
            ((3.7, 0.70, 6.3), 0.12, 0.66, 0.46, None, 0.5, 0.7))


FLAME_SITES = flame_sites()

# --- the air over the bed, and the smoke it carries ---------------------------------
AIR_ROWS = 544                   # the air's grid is this many cells high whatever the picture's size (air_move.frag);
                                 # what it carries (air_gas.frag) is kept twice as fine
AIR_OVER = (1.7, 1.7, 1.0)       # each frame the pressure is brought closer this many times (air_press.comp): first in
                                 # steps past the plain average, which settle the large shapes fast; the last one plain,
                                 # which smooths away the cell-to-cell ripple the big steps leave
THREAD = 0.024                   # radius of a thread of smoke where it leaves the wood, lumps
SMOKE_ON_S = (9.0, 26.0)         # a point smoulders this long
SMOKE_OFF_S = (12.0, 40.0)       # ... then rests this long


def smoke_sites():
    """Points of the two logs that can smoulder (world), each letting a thread of smoke go."""
    aim = unit(EYE_AIM)
    rim = tuple(c - a * 0.12 for c, a in zip(EYE_CAP, aim))             # just behind the lead log's broken end
    back = tuple(c - a * 1.1 for c, a in zip(EYE_CAP, aim))
    return (on_long_log(0.95), on_long_log(2.35), on_long_log(3.75), on_long_log(4.6),
            (rim[0] - 0.22, rim[1] + 0.95 * EYE_RADIUS, rim[2]), (rim[0] + 0.30, rim[1] + 0.90 * EYE_RADIUS, rim[2]),
            (back[0] + 0.1, back[1] + 0.97 * EYE_RADIUS, back[2]), (3.05, 0.62, 5.6))


SMOKE_SITES = smoke_sites()

# --- the sparks -------------------------------------------------------------------
SPARKS = 8192                    # most alive at once
SPARK_POWER = 46.0               # a spark's light: this many pixels at full brightness (at 2160 lines)
SHUTTER = 1.0 / 48.0             # seconds the shutter is open: the length of a spark's streak
POP_EVERY = 4.2                  # seconds between pops of a pocket, with the air still
POP_SIZE = (6, 34)               # sparks in a pop
STRAY_EVERY = 1.6                # seconds between single lazy sparks
RISE_EVERY = 0.060               # seconds between flecks that work loose from the bed and rise, with the air still
RISE_NEAR = 0.045                # the share of them that rise from right under the lens: wide soft discs

# --- the ash: flakes the moving air lifts off the coals ------------------------------
ASH = 512                        # most in the air at once
ASH_EVERY = 0.55                 # seconds between flakes lifting, with the air still

# --- the glints: grains of char on the bed that glow when the air rouses them -------
GLINTS = 6144                    # how many (glint_place.comp puts them; glint.vert lights them)
GLINT_POWER = 9.0                # a glint's light: this many pixels at full brightness (at 2160 lines)

# --- the coals' shimmer and grain (final.frag) ---------------------------------------
# Noise that moves for as long as the scene runs: the fast shimmer of hot air over the coals (through
# the noise's third dimension) and the grain that creeps across the coals in focus (two flat patterns
# crossing). How far each has come goes to the card in two parts (`pattern_travel`): the whole cells
# of the noise, as integers, which stay exact, and the rest, under one cell. One float would lose its
# place within hours; wrapped round to stay small, it jumps where it wraps: one clock for both that
# wrapped at 4096 cells changed the shimmer and every grain in focus in one frame, 1780.9 s in, 19 s
# before the monitor's 30-minute rest.
SHIMMER_PACE = 2.3               # noise cells a second through the shimmer
TRAVEL = (1.0, 1.7,              # times that: the shimmer's two layers,
          0.13, 0.08, -0.07, -0.16)     # ... then the grain's two patterns (across, up)


def pattern_travel(t):
    """How far final.frag's moving patterns have come t seconds in, in the order of TRAVEL: the part
    past the whole cells (floats, 0 to 1), and the whole cells (integers)."""
    come = [pace * SHIMMER_PACE * t for pace in TRAVEL]
    whole = [math.floor(c) for c in come]
    return [c - n for c, n in zip(come, whole)], whole


# --- the fire's life ------------------------------------------------------------
REST = 0.42                     # the bed's heat left alone (0 black .. HEAT_MAX everything glowing)
KINDLE_S = 3.2                  # at the start the bed comes up from dark over this long
BREATH_EVERY = (3.5, 9.5)       # seconds between breaths of air across the bed
BREATH_STRENGTH = (0.16, 0.38)
ROAR_FIRST = (48.0, 66.0)       # when the first roar comes, then one every ROAR_EVERY
ROAR_EVERY = (70.0, 140.0)
ROAR_STRENGTH = 0.62
GUSTS = 6                       # most gusts alive at once (heat.frag's arrays)
DRIFT_S = (540.0, 410.0)        # the whole picture wanders this slowly inside its margin (burn-in)


def quat(axis, angle):
    s = math.sin(angle / 2.0)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(angle / 2.0))


def quat_x_to(direction):
    """The turn that takes the x axis onto `direction`."""
    d = unit(direction)
    q = (0.0, -d[2], d[1], 1.0 + d[0])                 # cross((1,0,0), d), 1 + dot
    return unit(q) if q[3] > 1e-6 else (0.0, 1.0, 0.0, 0.0)


def qmul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qrot(q, v):
    x, y, z, w = q
    cx, cy, cz = y * v[2] - z * v[1] + w * v[0], z * v[0] - x * v[2] + w * v[1], x * v[1] - y * v[0] + w * v[2]
    return (v[0] + 2 * (y * cz - z * cy), v[1] + 2 * (z * cx - x * cz), v[2] + 2 * (x * cy - y * cx))


def pile_height(x, z):
    """The top of the heap the lumps lie on: low mounds, banked up at the back."""
    return (0.16 * math.sin(0.9 * x + 1.3) * math.cos(0.7 * z + 0.4) + 0.10 * math.sin(1.7 * x - 0.6 * z)
            + 0.55 * smooth(5.5, 9.5, z))


def project(point):
    """A world point on the picture: x, y in picture heights from the centre, and its depth."""
    x, y, z = (p - c for p, c in zip(point, CAM_POS))
    c, s = math.cos(PITCH), math.sin(PITCH)
    depth = z * c - y * s
    return FOCAL * x / depth, FOCAL * (y * c + z * s) / depth, depth


class Lump:
    """One piece of charcoal: a box with its corners broken off (kind 0) or a length of log (kind 1)."""

    def __init__(self, centre, half, turn, kind=0, radius=0.1, crack=1.0, depth=0.085, bias=0.0, rnd=0.5, base=0.0,
                 cuts=(), hollow=0.0):
        self.hollow = hollow                               # a log: the radius of its burnt-out heart
        self.centre, self.half, self.kind, self.radius = centre, half, kind, radius
        self.cuts = (list(cuts) + [(1.0, 0.0, 0.0, 99.0)] * 3)[:3]      # (normal, distance): flat breaks
        self.to_world = turn                               # local -> world
        self.to_local = (-turn[0], -turn[1], -turn[2], turn[3])
        self.crack, self.depth, self.bias, self.rnd, self.base = crack, depth, bias, rnd, base
        # a log's cracks wrap round it: a whole number of the cell texture's periods
        self.round, self.rows = 0.0, 0.0
        if kind == 1:
            periods = max(1, round(math.tau * half[1] * GRAIN_ROUND * crack / VORO_CELLS))
            self.round = periods * VORO_CELLS / math.tau
            self.rows = float(round(math.tau * half[1] / ROW_WIDTH))       # rows of blocks round it

    def pack(self):
        return (*self.centre, self.radius, *self.half, self.rnd, *self.to_local,
                float(self.kind), self.crack, self.depth, self.bias, self.base, self.round, self.hollow, self.rows,
                *[v for cut in self.cuts for v in cut])

    def distance(self, point):
        """From a point to the plain box (or cylinder) the lump is cut from."""
        x, y, z = qrot(self.to_local, tuple(p - c for p, c in zip(point, self.centre)))
        if self.kind == 0:
            return math.sqrt(sum(max(abs(v) - h, 0.0) ** 2 for v, h in zip((x, y, z), self.half)))
        return math.hypot(max(abs(x) - self.half[0], 0.0), max(math.hypot(y, z) - self.half[1], 0.0))

    def box(self):
        """Its bounds on the ground: (x0, x1, z0, z1)."""
        hx, hy, hz = self.half if self.kind == 0 else (self.half[0], self.half[1], self.half[1])
        ex = ez = 0.0
        for axis, h in (((1, 0, 0), hx), ((0, 1, 0), hy), ((0, 0, 1), hz)):
            wx, _, wz = qrot(self.to_world, axis)
            ex += abs(wx) * h
            ez += abs(wz) * h
        return (self.centre[0] - ex, self.centre[0] + ex, self.centre[2] - ez, self.centre[2] + ez)


def breaks(rng, half, count=3, keep=(0.55, 0.9)):
    """Flat breaks that cut corners off a box of the given half sizes."""
    cuts = []
    for _ in range(count):
        n = unit((rng.uniform(-1, 1), rng.uniform(-0.8, 0.8), rng.uniform(-1, 1)))
        reach = sum(abs(v) * h for v, h in zip(n, half))
        cuts.append((*n, reach * rng.uniform(*keep)))
    return cuts


def build_bed(rng):
    """Every lump of the bed. The camera stands at x = 0 looking along +z."""
    # the lead: a short thick log with its broken end to the lens, in the plane of focus
    aim = unit(EYE_AIM)
    eye = Lump(tuple(c - a * EYE_HALF for c, a in zip(EYE_CAP, aim)), (EYE_HALF, EYE_RADIUS, EYE_RADIUS),
               qmul(quat_x_to(aim), quat((1, 0, 0), 0.7)), kind=1, radius=0.07, crack=1.0, depth=0.12, bias=-0.12,
               rnd=0.37, base=0.1, cuts=[(*unit((1.0, 0.10, -0.06)), EYE_HALF - 0.012)], hollow=0.085)
    # its second: a long log lying away to the left, its near end at the hollow
    along = unit(tuple(n - f for n, f in zip(LONG_NEAR, LONG_FAR)))
    half_long = 0.5 * math.dist(LONG_NEAR, LONG_FAR)
    long_log = Lump(tuple(0.5 * (n + f) for n, f in zip(LONG_NEAR, LONG_FAR)), (half_long, LONG_RADIUS, LONG_RADIUS),
                    qmul(quat_x_to(along), quat((1, 0, 0), 2.1)), kind=1, radius=0.10, crack=1.0, depth=0.10, bias=0.02,
                    rnd=0.71, base=0.1, cuts=[(*unit((1.0, -0.22, 0.12)), half_long - 0.03)], hollow=0.05)
    logs = [eye, long_log]
    lumps = list(logs)

    spacing = 1.12
    for layer in (0, 1):
        shift = 0.0 if layer == 0 else 0.5
        for gz in range(0, 14):
            for gx in range(-13, 14):
                x = (gx + shift + rng.uniform(-0.24, 0.24)) * spacing
                z = (gz + shift + 0.9 + rng.uniform(-0.24, 0.24)) * spacing
                skip, half = rng.random(), (rng.uniform(0.40, 0.66), rng.uniform(0.25, 0.42), rng.uniform(0.32, 0.50))
                base = pile_height(x, z)
                y = base + (rng.uniform(-0.05, 0.16) if layer == 0 else rng.uniform(-0.62, -0.46))
                turn = qmul(quat((0, 1, 0), rng.uniform(0, math.tau)),
                            qmul(quat((0, 0, 1), rng.uniform(-0.45, 0.45)), quat((1, 0, 0), rng.uniform(-0.5, 0.5))))
                lump = Lump((x, y, z), half, turn, radius=rng.uniform(0.035, 0.09) + 0.1 * smooth(3.0, 2.0, z),
                            crack=rng.uniform(0.85, 1.25),
                            depth=rng.uniform(0.06, 0.10), bias=rng.uniform(-0.16, 0.30), rnd=rng.random(), base=base,
                            cuts=breaks(rng, half))
                if abs(x) > 0.82 * z + 1.6 or z > 13.5 or (layer == 0 and skip < 0.10):
                    continue
                if any(log.distance((x, y, z)) < (0.34 if layer == 0 else 0.18) for log in logs):
                    continue
                to_heart = math.hypot(x - HEART[0], z - HEART[1])
                if to_heart < 0.62:
                    continue                                   # the hollow: the deep bed shows
                # in front of the plane of focus the lumps stay low: dark soft shapes along the
                # bottom, higher toward the corners, and nothing between the lens and the hollow
                if layer == 0 and (z < FOCUS - 0.3 or (x < 0.4 and z < 4.1)):
                    across = abs(x / z) / (0.5 * 2.37 / FOCAL)         # 0 the middle of the picture .. 1 its edge
                    low = -0.10 + 0.50 * smooth(0.55, 1.0, across) * smooth(3.2, 2.2, z)
                    if abs(x - HEART[0] * z / FOCUS) < 0.50:
                        low = -0.35
                    sight = CAM_POS[1] - (CAM_POS[1] - low) * z / FOCUS          # the line from the lens to that height
                    lump.centre = (x, min(y, sight - half[1] - 0.3 * half[0]), z)
                    lump.bias += 0.55 * smooth(FOCUS + 0.3, FOCUS - 0.9, z)      # and dark: they frame, they do not glow
                lumps.append(lump)
    return lumps


def pop_sites(lumps, rng):
    """Where a pocket can pop: (point, the way it throws, how often it is picked)."""
    eye, long_log = lumps[0], lumps[1]
    sites = []
    for _ in range(10):                                        # the hollow between the logs
        sites.append(((HEART[0] + rng.uniform(-0.3, 0.3), -0.32, HEART[1] + rng.uniform(-0.25, 0.3)), (0.0, 1.0, -0.1), 3.0))
    for _ in range(16):                                        # the long log's upper side, toward the lens
        along = rng.uniform(-0.2, 0.98) * long_log.half[0]
        tilt = math.radians(rng.uniform(5.0, 75.0))
        out = (0.0, math.cos(tilt), -math.sin(tilt))
        axis = qrot(long_log.to_world, (1.0, 0.0, 0.0))
        sites.append((tuple(c + along * a + long_log.half[1] * o for c, a, o in zip(long_log.centre, axis, out)), out, 1.0))
    aim = unit(EYE_AIM)
    for _ in range(10):                                        # the lead log's broken end: thrown at the lens
        r, turn = EYE_RADIUS * math.sqrt(rng.random()) * 0.9, rng.uniform(0, math.tau)
        sites.append(((EYE_CAP[0] + r * math.cos(turn), EYE_CAP[1] + r * math.sin(turn), EYE_CAP[2] - 0.03),
                      (aim[0], 0.45, aim[2]), 1.4))
    for lump in lumps[2:]:                                     # the bed behind
        x, y, z = lump.centre
        if FOCUS + 0.3 < z < 9.5 and abs(x) < 0.7 * z and y > -0.3:
            sites.append(((x, y + 0.8 * lump.half[1], z), (0.0, 1.0, 0.0), 0.35))
    return sites


def build_grid(lumps):
    """For each cell of ground, the lumps that come within reach of it."""
    x0, z0, nx, nz = GRID
    k = GRID_PER_UNIT
    cells = [[] for _ in range(nx * nz)]
    pad = 0.16 + 0.3 + 0.02                # the bend of the lumps + scene.glsl's REACH
    near = pad + 0.7072 / k                # ... from the cell's centre line
    reach, sqrt, hypot = near + 0.12, math.sqrt, math.hypot
    for index, lump in enumerate(lumps):
        bx0, bx1, bz0, bz1 = lump.box()
        ys = [lump.centre[1] + f * (bx1 - bx0 + bz1 - bz0) * 0.25 for f in (-1.0, -0.5, 0.0, 0.5, 1.0)]
        # Lump.distance at five heights over each cell's middle, written out in place (the same
        # sums in the same order, so the same cells to the last bit): called 44,000 times through
        # its tuples it was 90 ms of the scene's start, and this is 13
        (qx, qy, qz, qw), (ox, oy, oz), (hx, hy, hz), log = lump.to_local, lump.centre, lump.half, lump.kind != 0
        for cz in range(max(0, math.floor((bz0 - pad - z0) * k)), min(nz - 1, math.floor((bz1 + pad - z0) * k)) + 1):
            v2 = z0 + (cz + 0.5) / k - oz
            for cx in range(max(0, math.floor((bx0 - pad - x0) * k)), min(nx - 1, math.floor((bx1 + pad - x0) * k)) + 1):
                v0 = x0 + (cx + 0.5) / k - ox
                for y in ys:
                    v1 = y - oy
                    ax, ay, az = qy * v2 - qz * v1 + qw * v0, qz * v0 - qx * v2 + qw * v1, qx * v1 - qy * v0 + qw * v2
                    lx, ly, lz = v0 + 2 * (qy * az - qz * ay), v1 + 2 * (qz * ax - qx * az), v2 + 2 * (qx * ay - qy * ax)
                    if log:
                        d = hypot(max(abs(lx) - hx, 0.0), max(hypot(ly, lz) - hy, 0.0))
                    else:
                        d = sqrt(max(abs(lx) - hx, 0.0) ** 2 + max(abs(ly) - hy, 0.0) ** 2 + max(abs(lz) - hz, 0.0) ** 2)
                    if d < reach:
                        cells[cz * nx + cx].append(index)
                        break
    worst = max(len(c) for c in cells)
    if worst > SLOTS:
        raise RuntimeError(f"ember: a grid cell holds {worst} lumps, more than {SLOTS}")
    flat = []
    for cell in cells:
        flat += cell + [-1] * (SLOTS - len(cell))
    return flat


class Flame:
    """One seam a flame can stand on. The picture of the flame is its gas (flame_sim.frag);
    this is only when the seam burns, how strongly, and how the air leans it."""

    def __init__(self, k, site, rng):
        self.k = k
        self.site, self.seam, self.wide, self.rest, self.light, self.lean_most, self.weight = site
        x, y, self.depth = project(self.site)
        self.base = (x, y, FOCAL / self.depth, max(abs(LENS_FAR * (1.0 - FOCUS / self.depth)), 1e-4))
        self.seed = rng.uniform(1.0, 40.0)
        self.lit, self.until, self.gas_until = False, 0.0, 0.0
        self.level, self.height, self.lean, self.speed, self.blown = 0.0, self.rest, 0.0, FLAME_SPEED, 0.0

    def light_up(self, t, seconds):
        self.lit, self.until = True, max(self.until, t + seconds)

    def step(self, t, dt, wind, lean, roar, draw=0.0):
        if self.lit and (t >= self.until or t % FLAME_WRAP > FLAME_WRAP - 3.0):
            self.lit = False
        # Lifting the gas needn't change the ordinary ignition schedule.
        target = 1.0 if self.lit else (draw if t % FLAME_WRAP < FLAME_WRAP - 3.0 else 0.0)
        self.level += (target - self.level) * (1.0 - math.exp(-dt / (0.08 if target > self.level else 0.20)))
        blown = min(wind, 0.7)
        ease = 1.0 - math.exp(-dt / 0.3)
        self.height += (self.rest * (1.0 + 0.9 * blown + 0.5 * roar) - self.height) * ease
        self.speed += (FLAME_SPEED * (1.0 + 0.6 * blown) - self.speed) * ease
        self.lean += (max(-0.6, min(self.lean_most, 1.8 * lean)) - self.lean) * ease
        self.blown += (min(blown / 0.7, 1.0) - self.blown) * ease
        if self.level > 0.01:
            self.gas_until = t + 1.5

    def glow(self):
        return self.level * self.height / 0.3


class Smoker:
    """A point of a log that smoulders: for a while a thread of smoke rises from it, then it rests."""

    def __init__(self, k, site, rng):
        x, y, depth = project(site)
        self.at, self.radius = (x, y), THREAD * FOCAL / depth
        self.phase = rng.uniform(0.0, math.tau)
        self.on = k % 3 == 0                               # a few are smoking as the scene opens
        self.until = rng.uniform(4.0, SMOKE_ON_S[1]) if self.on else rng.uniform(1.0, SMOKE_OFF_S[1])
        self.level = 0.0

    def step(self, t, dt, rng):
        if t >= self.until:
            self.on = not self.on
            self.until = t + rng.uniform(*(SMOKE_ON_S if self.on else SMOKE_OFF_S))
        self.level += ((1.0 if self.on else 0.0) - self.level) * (1.0 - math.exp(-dt / 1.6))

    def pack(self, t, wind):
        """x, y on the picture, how strongly it smokes now, the thread's radius. It wavers, and
        in a draught the wood glows instead of smoking."""
        waver = (0.62 + 0.20 * math.sin(1.3 * t + self.phase) * math.sin(0.37 * t + 2.0 * self.phase)
                 + 0.18 * math.sin(7.1 * t + 3.0 * self.phase) * math.sin(2.9 * t + self.phase))       # it comes in puffs
        return (*self.at, 0.8 * self.level * waver * (1.0 - 0.75 * min(1.0, 2.0 * wind)), self.radius)


def stream(kit, seed):
    """A separate seeded stream of the kit's generator for each bake and the air."""
    return type(kit.rng)(seed)


class Outflow:
    """What reaches the wood from the two cases. The glass is curved.
    Only a joint draw acts on it. A solo roar stays with its own fire.
    """
    def __init__(self, kit):
        self.kit = kit
        self.draft = Draft()
        vents = [(*flue, lag) for _, flue, lag in self.draft.sources]
        self.on = kit.placed and bool(vents)
        vents += [(0.0, 0.0, 0.0, 1000.0)] * (2 - len(vents))
        self.uniforms = kit.room(uVent=('4fv', [v for row in vents for v in row]),
                                 uSpread=(AIR_SPEED, DILUTION), uDrawTime=ROAR_SHAPE)
        self.shift = None
        self.cached = {}
        self.air = [project((x, 0.7, 4.5)) for x in (-4.0, -2.0, 0.0, 2.0, 4.0)]
        self.bed = project((HEART[0], 0.55, HEART[1] + 0.5))

    def begin(self, frame, shift):
        self.age = gust_age(frame.show) if self.on else None
        if self.age is not None:
            # The wood's OLED drift moves in whole pixels. Fit the twelve
            # sample points again only when the picture actually shifts.
            if self.shift != shift:
                self.cached.clear()
                self.shift = shift
            self.number = math.floor(frame.show / ROAR_SLOT)
        return -1.0 if self.age is None else self.age

    def at(self, projected):
        """Invert the same moving crop as heat.frag. 'at' uses a top-left
        origin. A flame leans with the push of each arriving front along
        the tangent to the glass at the foot of the flame.
        """
        if self.age is None:
            return 0.0, 0.0, 0.0
        if projected not in self.cached:
            self.cached[projected] = self.crossing(projected)
        paths, slopes, arrival = self.cached[projected]
        push = sum(cosine * gain * roar_shape(self.age - delay)
                   for (delay, gain), cosine in zip(paths, slopes))
        return pressure(self.age, paths), push, arrival

    def crossing(self, projected):
        glass, h = self.kit.glass, self.kit.h
        u = 0.5 + (h * projected[0] - self.shift[0]) / self.kit.w
        v = 0.5 - projected[1] + self.shift[1] / h
        point = glass.at(u, v)
        paths = self.draft.paths(point)
        tangent = unit(sub(glass.at(u+0.001, v), glass.at(u-0.001, v)))
        slopes = [dot(unit(sub(point, flue)), tangent) for _, flue, _ in self.draft.sources]
        return paths, slopes, min(delay for delay, _ in paths)

    def lift(self, flames, orders, slot, dt):
        """A few bright splinters thrown from seams as the draught gets in.
        Use the far side of Ember's particle ring. Leave the ordinary pops,
        the standing flames and the seeded weather on their own schedules.
        """
        if self.age is None:
            return
        for n, site in enumerate((2, 3, 1, 0, 3, 2, 4)):
            strength, push, travel = self.seams[site]
            since = self.age - travel - 0.34 - 0.23*n - 0.19*hashf(self.number, 176+n)
            if 0.0 <= since < dt and strength > 0.10 and len(orders) < 4:
                toss = hashf(self.number, 80+n)
                count = round(4 + strength*(9 + 14*toss))
                first = (slot + SPARKS//2 + 48*n) % SPARKS
                launch = unit((0.7*push + 0.55*toss - 0.27, 1.0, -0.22))
                orders.append(((*flames[site].site, float(count)),
                               (float(first), 1.4 + 2.6*strength, toss, 0.0), (*launch, 0.65)))


class Ember(Scene):
    BLOOM = 0.22
    BLOOM_WEIGHTS = (1.0, 0.9, 0.7, 0.5, 0.35, 0.25)

    def setup(self):
        kit = self.kit
        self.outflow = Outflow(kit)
        self.pic_h = float(kit.h)
        self.margin = max(2, round(MARGIN * kit.h))
        self.bw, self.bh = kit.w + 2 * self.margin, kit.h + 2 * self.margin
        self.bake()
        self.heat_program = kit.program('heat.frag')
        self.draw_program = kit.program('heat.frag', defines={'JOINT_DRAW': 1})
        self.final = kit.program('final.frag')
        self.heat = kit.pair(size=(self.hw, self.hh))
        self.out = kit.target()
        rng = self.rng = kit.rng
        self.gusts = []                                    # [x, z, dx, dz, travelled, strength, tail, width, speed]
        self.next_breath = 2.0
        self.next_roar = rng.uniform(*ROAR_FIRST)
        self.roar_left = []                                # times of the gusts a roar still has to send
        self.flames = [Flame(k, site, rng) for k, site in enumerate(FLAME_SITES)]
        self.flame_seeds = [flame.seed for flame in self.flames]
        self.next_flame = 3.5
        self.flame_sim = kit.program('flame_sim.frag')
        size = (FLAME_TILE[0] * len(FLAME_SITES), FLAME_TILE[1])
        self.gas = [kit.target(size=size, mips=True), kit.target(size=size, mips=True)]      # this frame's, last frame's
        self.spark_sim = kit.program(cs='spark.comp')
        self.spark_draw = kit.program(fs='spark.frag', vs='spark.vert')
        self.sparks = kit.buffer(data=bytes(48 * SPARKS))
        self.spark_slot = 0
        self.flares = [[0.0, 0.0, 0.0, 0.3], [0.0, 0.0, 0.0, 0.3]]      # pockets that just popped: x, z, strength, radius
        self.site_weights = [site[2] for site in self.sites]
        # what is added to the scene keeps its own dice, so the breaths, roars and flames above
        # fall at the same moments with it as without it
        self.rng_air = stream(kit, 1021 * kit.seed + 11)
        self.span = (self.bw / self.pic_h, self.bh / self.pic_h)      # the whole bake (and the air's field), picture heights
        self.air_on = bool(kit.opt('air', 1))              # the air over the bed: everything below rides on it
        self.smoke_on = self.air_on and bool(kit.opt('smoke', 1))        # its smoke, lit by the fire
        self.risers = float(kit.opt('risers', 1))          # flecks that work loose from the bed and rise (0: none; 2: twice as many)
        self.near = float(kit.opt('near', RISE_NEAR))      # ... and the share of them that rise from right under the lens
        self.rise_due = 0.0
        # ... and its heat bends what is behind it. Off as the scene runs: all that is behind the hot air is far out
        # of focus, and a blur 40 pixels wide bent by 6 looks the same (measured: up to 6.5 pixels at a
        # plume's edge, over 1 pixel on 3 to 8 % of the picture, nothing to see in old-against-new crops)
        self.bend_on = self.air_on and bool(kit.opt('shimmer', 0))
        if self.air_on:
            self.air_setup()
        self.ash_on = float(kit.opt('ash', 1))             # flakes of ash the moving air lifts, lit by the fire (0: none; 2: twice as many)
        if self.ash_on:
            self.ash_sim, self.ash_draw = kit.program(cs='ash.comp'), kit.program(fs='ash.frag', vs='ash.vert')
            self.ash = kit.buffer(data=bytes(48 * ASH))
            self.ash_slot, self.ash_due = 0, 0.0
            if not self.air_on:                            # the fire's light on them needs the bed's glow all the same
                self.bed_glow = kit.target(size=(max(8, self.hw // 4), max(4, self.hh // 4)), mips=True)
                self.bed_program = kit.program('bed.frag')
        self.grain_on = bool(kit.opt('grain', 1))          # the coals' glow wavers grain by grain where the lens is sharp
        self.glints_on = bool(kit.opt('glints', 1))        # grains of char on the bed that glow when the air rouses them
        if self.glints_on:
            self.glints = kit.buffer(size=32 * GLINTS)
            kit.compute(kit.program(cs='glint_place.comp'), (GLINTS // 64,), {
                'uCount': GLINTS, 'uPos': self.pos, 'uBasis': self.basis, 'uSeed': float(kit.seed),
                'uLayer': (REST / HEAT_MAX * (LEVELS - 1) + 0.5) / LEVELS, 'uHotLayer': (1.0 / HEAT_MAX * (LEVELS - 1) + 0.5) / LEVELS,
                'uSpan': self.span, 'uLens': (LENS_FAR, FOCUS, LENS_MAX)},
                buffers={0: self.glints})
            self.glint_draw = kit.program(fs='glint.frag', vs='glint.vert')
        self.prime()

    def air_setup(self):
        kit = self.kit
        ny = int(kit.opt('air_rows', AIR_ROWS))
        nx = 2 * round(0.5 * ny * self.bw / self.bh)
        fine = int(kit.opt('gas_fine', 2))
        self.air_vel = kit.pair(size=(nx, ny), fmt='rg16f')
        self.air_press = kit.target(size=(nx, ny), fmt='r32f', filter='nearest')
        self.air_gas = kit.pair(size=(fine * nx, fine * ny))
        self.air_groups = (-(-nx // 16), -(-ny // 8))
        self.bed_glow = kit.target(size=(max(8, self.hw // 4), max(4, self.hh // 4)), mips=True)
        self.bed_program = kit.program('bed.frag')
        self.smoke = kit.target(size=(fine * nx, fine * ny), fmt=['rgba16f', 'rg16f'])
        self.air_move, self.air_still = kit.program('air_move.frag'), kit.program('air_still.frag')
        self.air_press_program = kit.program(cs='air_press.comp')
        self.air_carry = kit.program('air_gas.frag')
        self.smoke_program = kit.program('smoke.frag')
        self.air_view = kit.program('air_view.frag') if 'air' in VIEW else None
        self.smokers = [Smoker(k, site, self.rng_air) for k, site in enumerate(SMOKE_SITES)]
        for target in (self.air_press, self.smoke):
            kit.clear(target)

    def prime(self):
        """Draw one frame of everything now, flames, sparks and all, and throw it away: the
        card builds each program for the way it is really used the first time it is drawn,
        and that must not happen in the middle of the first breath or the first roar."""
        kit = self.kit
        saved = (self.rng.getstate(), self.spark_slot, [list(f) for f in self.flares])
        for flame in self.flames:
            flame.level, flame.gas_until = 1.0, 9.0
        self.gusts = [[0.0, -3.0, 0.0, 1.0, 6.0, 0.5, 3.0, 5.0, 3.0]]
        self.roar_left = [(9.0, 0.0, 0.0)]
        for n in range(2):                                     # twice: both halves of every pair are drawn into
            # Warm both heat programs before the first picture.
            self.priming_draw = n == 1
            self.render(Frame(0.5 + 0.01 * n, 0.01, n, kit.w, kit.h, kit.headroom))
        self.priming_draw = False
        kit.ctx.finish()
        # ... and back to the state the scene starts in
        self.rng.setstate(saved[0])
        self.spark_slot, self.flares, self.rise_due = saved[1], saved[2], 0.0
        self.gusts, self.roar_left = [], []
        self.next_breath, self.next_flame = 2.0, 3.5
        self.flames = [Flame(k, site, stream(kit, k)) for k, site in enumerate(FLAME_SITES)]
        for flame, seed in zip(self.flames, self.flame_seeds):
            flame.seed = seed
        self.sparks.write(bytes(48 * SPARKS))
        if self.ash_on:
            self.ash.write(bytes(48 * ASH))
            self.ash_slot, self.ash_due = 0, 0.0
        for target in (self.heat.front, self.heat.back, *self.gas):
            kit.clear(target)
        self.rng_air = stream(kit, 1021 * kit.seed + 11)
        if self.air_on:
            self.smokers = [Smoker(k, site, self.rng_air) for k, site in enumerate(SMOKE_SITES)]
            for target in (self.air_vel.front, self.air_vel.back, self.air_gas.front, self.air_gas.back, self.air_press,
                           self.smoke):
                kit.clear(target)

    # --- the one-time work -----------------------------------------------------
    def bake(self):
        kit, ctx = self.kit, self.kit.ctx
        spare = []

        def mark(name):
            # Each stage is handed to the card by itself. Left to pile up, the whole bake goes over as one
            # job, and a job that runs longer than the driver allows (2 s on the kernel it was seen on)
            # makes it reset the card under the desktop (seen with a 3 s bake); the desktop also gets a
            # turn between stages.
            ctx.flush()

        def program(**files):
            # Kept until the scene goes, not deleted with the bake's textures: the driver is still
            # building its faster version of each in the background, and deleting a program waits for
            # that. It was 0.6 s of this scene's 1.6 s start, as measured.
            return kit.program(**files)

        def texture(*a, **k):
            spare.append(ctx.texture(*a, **k))
            return spare[-1]

        def target(*a, **k):
            spare.append(ctx.target(*a, **k))
            return spare[-1]

        lumps = self.lumps = build_bed(stream(kit, 1009 * kit.seed + 7))
        self.sites = pop_sites(lumps, stream(kit, 1013 * kit.seed + 3))
        cells = build_grid(lumps)
        buffers = {0: ctx.buffer(data=struct.pack(f'{32 * len(lumps)}f', *[v for lump in lumps for v in lump.pack()])),
                   1: ctx.buffer(data=struct.pack(f'{len(cells)}i', *cells))}
        spare.extend(buffers.values())
        mark('lumps')

        voro = texture(VORO_SIZE, VORO_SIZE, 'rgba16f', filter='linear', wrap='repeat', depth=VORO_SIZE)
        ctx.compute(program(cs='bake_voro.comp'), (VORO_SIZE // 4,) * 3, {'uSize': VORO_SIZE, 'uCells': VORO_CELLS},
                    images={0: (voro, 'w')})
        mark('cells')

        bw, bh = self.bw, self.bh
        lens = (LENS_FAR * self.pic_h, FOCUS, LENS_MAX * self.pic_h)
        world = {'uVoro': voro, 'uGridBox': (GRID[0], GRID[1], GRID_PER_UNIT, float(SLOTS)),
                 'uGridSize': (float(GRID[2]), float(GRID[3])), 'uCamPos': CAM_POS, 'uPitch': PITCH, 'uFocal': FOCAL,
                 'uBakeSize': (float(bw), float(bh)), 'uPicH': self.pic_h, 'uHeart': HEART,
                 'uFlame': ('3fv', [v + lift for light in range(3) for site in FLAME_SITES if site[4] == light
                                    for v, lift in zip(site[0], (0.0, 0.12, 0.0))]),
                 'uMatteDepth': ('1fv', [project(site[0])[2] for site in FLAME_SITES[:3]])}
        geo = target(bw, bh, 'rgba32f', filter='nearest')
        ctx.draw(program(fs='bake_march.frag'), geo, world, buffers=buffers)
        mark('trace')

        tile = max(4, round(kit.h / 135))
        tw, th = -(-bw // tile), -(-bh // tile)
        tiles, reach = target(tw, th, 'r16f', filter='nearest'), target(tw, th, 'r16f', filter='linear')
        tile_program = program(fs='bake_tiles.frag')
        ctx.draw(tile_program, tiles, {'uGeo': geo, 'uPass': 0, 'uTile': tile, 'uLens': lens})
        ctx.draw(tile_program, reach, {'uTiles': tiles, 'uPass': 1, 'uTile': tile, 'uLens': lens})

        sharp = target(bw, bh, ['rgba16f'] * 2, mips=True)
        parts = [texture(bw, bh, 'rgba16f', filter='linear') for _ in range(4)]       # same 0, 1; front 0, 1
        shade = program(fs='bake_shade.frag')
        lens_program = program(cs='bake_lens.comp')
        coarse = BASIS == 'r11g11b10f'
        join_program = program(cs='bake_join.comp', defines={'BASIS_FORMAT': 'r11f_g11f_b10f', 'BASIS_COARSE': 1} if coarse
                               else {'BASIS_FORMAT': 'rgba16f'})
        groups = (-(-bw // 8), -(-bh // 8))
        taps = 0 if 'sharp' in VIEW else LENS_TAPS
        part_images = {k: (parts[k], 'w') for k in range(4)}
        part_samplers = {'uSame0': parts[0], 'uSame1': parts[1], 'uFront0': parts[2], 'uFront1': parts[3]}
        optics = {'uGeo': geo, 'uReach': reach, 'uLens': lens, 'uTaps': taps}

        def through_lens(uniforms, join, join_images, layer=0):
            ctx.draw(shade, sharp, {**world, 'uGeo': geo, **uniforms}, buffers=buffers)
            for tex in sharp.textures:
                tex.mipmaps()
            ctx.compute(lens_program, groups, {'uSrc0': sharp.textures[0], 'uSrc1': sharp.textures[1], **optics},
                        images=part_images)
            ctx.compute(join, groups, {**part_samplers, **optics, 'uLayer': layer}, images=join_images)

        self.basis = kit.texture(bw, bh, BASIS, filter='linear', depth=LEVELS)
        for first in range(0, LEVELS, 2):
            heats = [HEAT_MAX * (first + k) / (LEVELS - 1) for k in range(2)]
            through_lens({'uHeat': ('1fv', heats), 'uMode': 2 if 'clay' in VIEW else 0}, join_program,
                         {0: (self.basis, 'w')}, first)
            mark(f'heat{first}')
        # the extras, through the same lens: where on the bed each pixel looks (for the heat),
        # how the flames light the coals round them, and where the bed stands in front of a flame
        join_flat, half = program(cs='bake_join.comp', defines={'FLAT': 1}), program(fs='bake_half.frag')
        pos_full, soft = texture(bw, bh, 'rgba16f', mips=True), texture(bw, bh, 'rgba16f', mips=True)
        through_lens({'uMode': 1, 'uHeat': ('1fv', [0.0, 0.0])}, join_flat, {0: (pos_full, 'w'), 1: (soft, 'w')})
        pos_full.mipmaps()
        soft.mipmaps()
        self.hw, self.hh = -(-bw // 4), -(-bh // 4)
        self.pos = kit.target(size=(self.hw, self.hh), fmt='rgba32f')
        ctx.draw(program(fs='bake_pos.frag'), self.pos, {'uPosFull': pos_full, 'uGeo': geo})
        half_size = (-(-bw // 2), -(-bh // 2))
        self.flame_light = kit.target(size=half_size)
        ctx.draw(half, self.flame_light, {'uFull': soft})
        through_lens({'uMode': 3, 'uHeat': ('1fv', [0.0, 0.0])}, join_flat, {0: (soft, 'w'), 1: (pos_full, 'w')})
        mark('flame light')
        soft.mipmaps()
        self.matte = kit.target(size=half_size)
        ctx.draw(half, self.matte, {'uFull': soft})
        mark('extras')
        # The card keeps a texture alive, deleted or not, for as long as it is still plugged
        # into a compute program's inputs, and nothing the frames do ever unplugs these (over
        # a gigabyte). So run the two bake programs once more on two scraps.
        read, write = texture(8, 8, 'rgba16f', mips=True), texture(8, 8, 'rgba16f')
        scraps = {name: read for name in ('uSrc0', 'uSrc1', 'uGeo', 'uReach', 'uSame0', 'uSame1', 'uFront0', 'uFront1')}
        ctx.compute(lens_program, (1, 1), {**scraps, 'uLens': lens, 'uTaps': 0}, images={k: (write, 'w') for k in range(4)})
        ctx.compute(join_flat, (1, 1), {**scraps, 'uLens': lens, 'uTaps': 0, 'uLayer': 0}, images={k: (write, 'w') for k in range(2)})
        for thing in reversed(spare):
            thing.delete()

    # --- every frame ---------------------------------------------------------------
    def blow(self, strength, tail, width, speed, aim=None, side=None):
        """Send a gust across the bed: mostly from the front of it to the back."""
        rng = self.rng
        angle = math.radians(rng.uniform(-28.0, 38.0) if aim is None else aim)       # from straight away from the lens
        dx, dz = math.sin(angle), math.cos(angle)
        side = rng.uniform(-3.5, 3.5) if side is None else side
        cx, cz = 0.3 + side * dz, 5.5 - side * dx                                   # a point of the bed it passes over
        self.gusts.append([cx - 9.0 * dx, cz - 9.0 * dz, dx, dz, 0.0, strength, tail, width, speed])
        del self.gusts[:-GUSTS]

    def weather(self, t, dt):
        """The air over the bed: irregular breaths, and now and then a roar."""
        rng = self.rng
        for gust in self.gusts:
            gust[4] += gust[8] * dt
        self.gusts = [g for g in self.gusts if g[4] < 20.0 + 4.0 * g[6]]
        if t >= self.next_breath:
            self.blow(rng.uniform(*BREATH_STRENGTH), rng.uniform(1.4, 3.6), rng.uniform(2.2, 6.0), rng.uniform(2.6, 4.2))
            again = rng.random() < 0.22                         # sometimes a second puff right behind
            self.next_breath = t + (rng.uniform(0.7, 1.3) if again else rng.uniform(*BREATH_EVERY))
        if t >= self.next_roar:
            aim, start = rng.uniform(-12.0, 22.0), t
            self.roar_left = [(start + 0.9 * k + rng.uniform(-0.2, 0.2), aim + rng.uniform(-8, 8),
                               ROAR_STRENGTH * (0.75, 1.0, 0.95, 0.8, 0.6)[k]) for k in range(5)]
            self.next_roar = t + rng.uniform(*ROAR_EVERY)
            self.next_breath = max(self.next_breath, t + 9.0)
        while self.roar_left and t >= self.roar_left[0][0]:
            _, aim, strength = self.roar_left.pop(0)
            self.blow(strength, rng.uniform(6.0, 9.0), 11.0, rng.uniform(3.2, 4.0), aim, rng.uniform(-1.0, 1.0))

    def pops(self, t, dt, wind, roar):
        """The pockets that pop this frame: up to four (where + count, slot/speed/random/-, throw + spread)."""
        rng, orders = self.rng, []

        def throw(count, speed, spread):
            point, out, _ = rng.choices(self.sites, self.site_weights)[0]
            if count > 4:                                       # the pocket flares as it goes
                self.flares.pop(0)
                self.flares.append([point[0], point[2], 0.45 + 0.012 * count, rng.uniform(0.25, 0.5)])
            orders.append(((*point, float(count)), (float(self.spark_slot), speed, rng.random(), 0.0), (*out, spread)))
            self.spark_slot = (self.spark_slot + count) % SPARKS

        lively = 1.0 + 7.0 * min(wind, 1.0) + 22.0 * roar
        if rng.random() < dt * lively / POP_EVERY:
            throw(rng.randint(*POP_SIZE), rng.uniform(2.0, 5.5), rng.uniform(0.5, 1.0))
        if rng.random() < dt * (1.0 + 10.0 * roar) / STRAY_EVERY:
            throw(rng.randint(1, 3), rng.uniform(0.3, 1.2), 0.5)
        return orders

    def wind_at(self, x, z):
        """How hard the air moves over a point of the bed, and its push across the picture
        (heat.frag's gusts, without their ragged fronts)."""
        wind = lean = 0.0
        for gx, gz, dx, dz, travelled, strength, tail, width, _ in self.gusts:
            along, across = (x - gx) * dx + (z - gz) * dz, -(x - gx) * dz + (z - gz) * dx
            s = along - travelled
            body = smooth(0.45, -0.15, s) * math.exp(min(s, 0.0) / tail)
            part = strength * body * math.exp(-across * across / (width * width))
            wind += part
            lean += part * (dx + 0.2)
        return wind, lean

    def fire(self, t, dt, roar):
        """Which seams burn. With the air still, one or two small flames at a time, each
        for a few seconds; a breath raises a brief lick here and there; a roar lights them all."""
        rng, flames = self.rng, self.flames
        winds = [self.wind_at(f.site[0], f.site[2]) for f in flames]
        standing = sum(1 for f in flames if f.lit)
        if ALL_FLAMES:
            for flame in flames:
                flame.light_up(t, 1.0)
        elif roar:
            for flame in flames:                               # one after another, and not every one
                if not flame.lit and standing < 4 and rng.random() < 1.6 * dt:
                    flame.light_up(t, rng.uniform(3.0, 6.0))
                    standing += 1
        else:
            if standing < FLAME_STANDING and t >= self.next_flame:
                out = [f for f in flames if not f.lit]
                rng.choices(out, [f.weight for f in out])[0].light_up(t, rng.uniform(*FLAME_LIT_S))
                self.next_flame = t + rng.uniform(*FLAME_GAP_S)
            for flame, (wind, _) in zip(flames, winds):
                if not flame.lit and standing < FLAME_STANDING + 2 and wind > 0.2 and rng.random() < 2.2 * dt:
                    flame.light_up(t, rng.uniform(*FLAME_LICK_S))
                    standing += 1
        outflow = self.outflow
        if outflow.age is not None:
            outflow.seams = [outflow.at(f.base) for f in flames]
        for flame, (wind, lean) in zip(flames, winds):
            draw = 0.0
            if outflow.age is not None:
                strength, push, arrival = outflow.seams[flame.k]
                wind += 0.50 * strength
                lean += 0.36 * push
                # The exposed split ends catch before the sheltered seams.
                threshold = (0.43, 0.67, 0.22, 0.32, 0.88, 0.83)[flame.k]
                # A seam gives up its trapped gas and then spends itself.
                fuel = 0.65 + 1.35 * hashf(outflow.number, 891+flame.k)
                draw = smooth(threshold, threshold + 0.34, strength)
                draw *= 1.0 - smooth(fuel, fuel + 0.92, outflow.age - arrival)
            flame.step(t, dt, wind, lean, 1.0 if roar else 0.0, draw)
        if not any(t < f.gas_until for f in flames):
            return False
        # the gas: moved on in steps short enough that it never jumps its own seam
        steps = max(1, min(4, math.ceil(dt / 0.0085)))
        uniforms = {'uDt': dt / steps,
                    'uTileA': ('4fv', [v for f in flames for v in (f.level, f.height, f.lean, f.wide)]),
                    'uTileB': ('4fv', [v for f in flames for v in (f.seed, f.speed, f.seam, f.blown)])}
        for step in range(steps):
            clock = (t - dt + (step + 1) * dt / steps) % FLAME_WRAP
            self.gas.reverse()
            self.kit.draw(self.flame_sim, self.gas[0], {**uniforms, 'uLast': self.gas[1], 'uFlameT': clock})
        self.gas[0].tex.mipmaps()
        return True

    def air(self, t, dt, flames):
        """The air over the bed moves on (in steps short enough for it), and its smoke is lit."""
        kit = self.kit
        for smoker in self.smokers:
            smoker.step(t, dt, self.rng_air)
        winds = [v for x in (-4.0, -2.0, 0.0, 2.0, 4.0) for v in reversed(self.wind_at(x, 4.5))]
        if self.outflow.age is not None:
            for k, point in enumerate(self.outflow.air):
                strength, push, _ = self.outflow.at(point)
                winds[2*k] += 0.42 * push
                winds[2*k+1] += 0.54 * strength
        wind = winds[5]                                    # over the middle of the bed
        steps = max(1, min(4, math.ceil(dt / 0.0085)))
        move = {'uSpan': self.span, 'uDt': dt / steps, 'uWind': ('2fv', winds)}
        carry = {**flames, 'uSpan': self.span, 'uDt': dt / steps, 'uHeat': self.heat, 'uPos': self.pos, 'uWind': move['uWind'],
                 'uSmoker': ('4fv', [v for smoker in self.smokers for v in smoker.pack(t, wind)])}
        vel, gas = self.air_vel, self.air_gas
        for step in range(steps):
            clock = (0.11 * (t - dt + (step + 1) * dt / steps)) % 512.0
            kit.draw(self.air_move, vel.back, {**move, 'uVel': vel.front, 'uGas': gas.front, 'uAirT': clock})
            # the pressure, brought closer: each half of the cells in turn, len(AIR_OVER) times. The first run sets
            # the program, the air and the picture it writes; the others change two numbers and run again
            # (through the kit each would set everything again: six times a frame, a tenth of a millisecond)
            press = self.air_press_program
            kit.compute(press, self.air_groups, {'uVel': vel.back.tex, 'uHalf': 0, 'uOver': AIR_OVER[0]},
                        images={0: (self.air_press, 'rw')})
            for sweep in range(1, 2 * len(AIR_OVER)):
                G.gl.glUniform1i(press.where('uHalf'), sweep & 1)
                G.gl.glUniform1f(press.where('uOver'), AIR_OVER[sweep // 2])
                G.gl.glDispatchCompute(self.air_groups[0], self.air_groups[1], 1)
                G.gl.glMemoryBarrier(G.ALL_BARRIER_BITS)
            kit.draw(self.air_still, vel.front, {'uVel': vel.back.tex, 'uPress': self.air_press})
            kit.draw(self.air_carry, gas.back, {**carry, 'uGas': gas.front, 'uVel': vel.front})
            gas.swap()
        kit.draw(self.smoke_program, self.smoke, {'uGas': gas.front, 'uPos': self.pos, 'uBendOn': float(self.bend_on),
                                                  **self.firelight})

    def render(self, frame):
        kit, t, dt = self.kit, frame.t, frame.dt
        self.weather(t, dt)
        gusts = self.gusts + [[0.0] * 9] * (GUSTS - len(self.gusts))
        margin = self.margin
        shift = (float(round(0.95 * margin * math.sin(math.tau * t / DRIFT_S[0]))),
                 float(round(0.60 * margin * math.sin(math.tau * t / DRIFT_S[1] + 1.0))))
        common = frame.uniforms(uBakeSize=(float(self.bw), float(self.bh)), uMargin=float(margin), uShift=shift,
                                uPos=self.pos)
        age = self.outflow.begin(frame, shift)
        heat = self.heat_program
        weather = {}
        if age >= 0.0 or self.priming_draw:
            heat = self.draw_program
            weather = self.outflow.uniforms
        kit.draw(heat, self.heat.back, {
            **common, **weather, 'uDrawAge': age, 'uLast': self.heat.front, 'uRest': REST * smooth(-0.6, KINDLE_S, t),
            'uGustA': ('4fv', [v for g in gusts for v in g[0:4]]), 'uGustB': ('4fv', [v for g in gusts for v in g[4:8]]),
            'uDrift': (0.0040 * t, 0.0027 * t), 'uLightning': 0.085 * t, 'uHazeT': (1.9 * t) % 1024.0,
            'uPicH': self.pic_h, 'uFlare': ('4fv', [v for flare in self.flares for v in flare])})
        for flare in self.flares:
            flare[2] *= math.exp(-dt / 0.3)
        self.heat.swap()

        roar = bool(self.roar_left)
        burning = self.fire(t, dt, roar)
        if 'gas' in VIEW:
            return self.gas[0]

        # the sparks
        wind, lean = self.wind_at(HEART[0], HEART[1] + 0.5)
        orders = self.pops(t, dt, wind, 1.0 if roar else 0.0)
        self.outflow.lift(self.flames, orders, self.spark_slot, dt)
        orders += [((0.0,) * 4,) * 3] * (4 - len(orders))
        # flecks working loose from the bed: a trickle with the air still, many in a breath, a storm in a roar
        self.rise_due += self.risers * dt / RISE_EVERY * (1.0 + 9.0 * min(wind, 1.0) + (11.0 if roar else 0.0)) * smooth(0.0, KINDLE_S, t)
        rising = int(self.rise_due)
        self.rise_due -= rising
        rise = (float(self.spark_slot), float(rising), self.rng_air.random(), min(wind, 1.0))
        self.spark_slot = (self.spark_slot + rising) % SPARKS
        # Blow through the sparks already aloft. The normal emission
        # accumulator and its ring slots stay on the fire's own time.
        if self.outflow.age is not None:
            strength, push, _ = self.outflow.at(self.outflow.bed)
            wind += 0.37 * strength
            lean += 0.33 * push
        air = {'uAirVel': self.air_vel, 'uAirOn': 1.0} if self.air_on else {}
        kit.compute(self.spark_sim, (SPARKS // 64,), {
            'uCount': SPARKS, 'uDt': dt, 'uSparkT': (0.21 * t) % 1024.0,
            'uPopA': ('4fv', [v for o in orders[:4] for v in o[0]]), 'uPopB': ('4fv', [v for o in orders[:4] for v in o[1]]),
            'uPopC': ('4fv', [v for o in orders[:4] for v in o[2]]),
            'uWind': (lean / max(wind, 1e-3) if wind > 0.01 else 0.0, 1.0, min(wind, 1.2)),
            'uRise': rise, 'uNear': self.near, 'uPos': self.pos, 'uHeat': self.heat, **air, 'uSpan': self.span, 'uCamPos': CAM_POS,
            'uPitch': PITCH, 'uFocal': FOCAL, 'uLens': (LENS_FAR, FOCUS, LENS_MAX)}, buffers={0: self.sparks})

        flames = self.flames
        flicker = 0.85 + 0.15 * math.sin(31.0 * t) * math.sin(17.3 * t + 1.0)
        flame_uniforms = {'uFlames': self.gas[0], 'uFlameT': t % FLAME_WRAP, 'uFlameBase': ('4fv', [v for f in flames for v in f.base]),
                          'uFlameTile': ('4fv', [v for f in flames for v in (f.wide, f.seed, f.depth, float(t < f.gas_until))])}
        if self.air_on or self.ash_on:
            # the fire's light on what has none of its own (firelight.glsl): the bed's glow, each flame as a lamp
            kit.draw(self.bed_program, self.bed_glow, {'uHeat': self.heat, 'uPos': self.pos})
            self.bed_glow.tex.mipmaps()
            self.firelight = {'uBed': self.bed_glow, 'uSpan': self.span, 'uLamp': ('4fv', [
                v for f in flames for v in (f.base[0] + 0.3 * f.lean * f.height * f.base[2],
                                            f.base[1] + 0.45 * f.height * f.base[2], f.glow(), 0.0)])}
        if self.air_on:
            self.air(t, dt, flame_uniforms)
            if 'air' in VIEW:
                kit.draw(self.air_view, self.out, {**common, 'uGas': self.air_gas, 'uVel': self.air_vel})
                return self.out
            flame_uniforms.update(uSmoke=self.smoke.textures[0], uBend=self.smoke.textures[1],
                                  uAirOn=(float(self.smoke_on), float(self.bend_on)))
        past, whole = pattern_travel(t)
        kit.draw(self.final, self.out, {
            **common, 'uBasis': self.basis, 'uHeat': self.heat, 'uLevels': float(LEVELS), 'uHeatMax': HEAT_MAX,
            'uShimmer': tuple(past[:2]), 'uCreep': tuple(past[2:]), 'uWhole': ('1iv', whole),
            'uTestHeat': 0.0,
            'uGrain': (float(self.grain_on), LENS_FAR, FOCUS, FOCAL), 'uCamY': (CAM_POS[1], FOCAL * math.tan(PITCH)),
            'uFlameLit': self.flame_light, 'uMatte': self.matte, 'uFlameAny': float(burning),
            'uFlameGlow': tuple(FLAME_LIGHT * flicker * sum(f.glow() for f in flames if f.light == light) for light in range(3)),
            **flame_uniforms})
        if self.glints_on:
            kit.draw_instances(self.glint_draw, self.out, GLINTS, uniforms={
                **common, 'uFocal': FOCAL, 'uLens': (LENS_FAR, FOCUS, LENS_MAX), 'uHeat': self.heat,
                'uRest': REST * smooth(-0.6, KINDLE_S, t), 'uWaver': (0.23 * t) % math.tau, 'uPower': GLINT_POWER},
                blend='add', buffers={0: self.glints})
        if self.ash_on:
            # ash lifts where the air moves: a flake now and then with the air still, a flurry in a breath
            self.ash_due += self.ash_on * dt / ASH_EVERY * (1.0 + 40.0 * min(wind, 1.0)) * smooth(0.0, KINDLE_S, t)
            lifted = int(self.ash_due)
            self.ash_due -= lifted
            camera = {'uCamPos': CAM_POS, 'uPitch': PITCH, 'uFocal': FOCAL, 'uLens': (LENS_FAR, FOCUS, LENS_MAX), 'uPos': self.pos}
            kit.compute(self.ash_sim, (ASH // 64,), {
                **camera, **air, 'uCount': ASH, 'uDt': dt, 'uAshT': (0.17 * t) % 1024.0, 'uHeat': self.heat, 'uSpan': self.span,
                'uLift': (float(self.ash_slot), float(lifted), self.rng_air.random(), min(wind, 1.0)),
                'uWind': (lean / max(wind, 1e-3) if wind > 0.01 else 0.0, 1.0, min(wind, 1.2))}, buffers={0: self.ash})
            self.ash_slot = (self.ash_slot + lifted) % ASH
            kit.draw_instances(self.ash_draw, self.out, ASH, uniforms={**common, **camera, **self.firelight},
                               blend='add', buffers={0: self.ash})
        kit.draw_instances(self.spark_draw, self.out, SPARKS, uniforms={
            **common, 'uCamPos': CAM_POS, 'uPitch': PITCH, 'uFocal': FOCAL, 'uLens': (LENS_FAR, FOCUS, LENS_MAX),
            'uShutter': SHUTTER, 'uPower': SPARK_POWER}, blend='add', buffers={0: self.sparks})
        return self.out


SCENE = Ember

"""Firefly's summer night at the edge of a meadow, seen from a tripod.

Once in a gathering a call between the groves reaches a handful of the
lanterns by the hollow. It affects only their light. The clocks, flight,
weather and the whole rest of Firefly's picture keep their own time.

Nothing in it is a picture of a thing. The land is built once, when the scene
starts: a hollow where the mist pools, a bank, a wood whose edge is leaves. The
meadow beyond 31 m, and the few stems at the lens, are slabs of grass grown
blade by blade into pictures. The meadow from 6.4 to 31 m is not a picture at
all: every plant of it (grass, seed stalks, flowers shut for the night, plumed
grasses, dock, reeds toward the hollow) is kept as a few numbers and drawn as
it stands each frame, bent by the wind where it grows (grow.comp, live.*).
After that every frame is light: the moon's, on the blades' edges, in the dew
and in the wind's sheen; and the fireflies', each one a clock that flashes and
that every flash it sees nudges (sim.comp: the lights' Firefly rule, with two
changes so that a wave has somewhere to start and a way to go: one part of the
meadow runs quickest, and each firefly watches that side). Over 80 s the nudge
rises and falls, so the meadow goes from scattered blinking to a front of light
rolling through it, leaving dark behind, and back. Far fireflies are points,
the few near ones soft discs; each lights the grass, the mist, the leaves and
the motes of the air it is among. The sky turns as the real one does, the
Milky Way with it: a broad river of lumpy star clouds parted by dust, its gold
bulge rising out of the far wood, its own two hundred thousand stars shaking in
the warm air over the meadow (milky.frag, star.vert).

The moon is a crescent about five days old, hanging over the far wood in the
west, drawn about three and a half times the size this lens would give it, as
the eye sees one low down. Its face is built once with the land, and is no
picture either: the real seas laid where they lie (Crisium alone by the limb,
Fecunditatis, Nectaris, the edge of Tranquillitatis), craters of every size
sown over it, crowded in the highlands and few on the seas, the great ones by
name and the young ones with their rays (moon_relief.frag); then lit by the sun
from below the horizon, each place by its own slope, with the shadows walked
out (moon_light.frag), so along the terminator rims and peaks catch the light
over black floors, and it gives its light back as the real one does, its limb
bright to the edge. Its unlit side is black: nothing of the sky behind it
shows. Its light glows in the air round the crescent; every few minutes a band
of thin haze drifts past, its fibres glowing as they come near it and lifting
the dark side while they cross it; and the high cloud glows round it when it
covers it. The sky's turn goes to and fro at an even pace, and each showing
starts somewhere else along it, the moon a little to one side or the other of
its path among the stars: so showing after showing its light falls on other
pixels (the first band of haze still comes over it 110 s in).

How a frame is made (render): the swarm steps (sim.comp) -> the wind (wind.frag
for the slabs, field.frag over the live grass) and the air (atmos.frag) on small
pictures -> the fireflies' light on the land (splat.*: a pool round each one on
the slabs, and the front of a wave; pool.*: where it falls on the live grass's
ground) -> the live grass, plant by plant, into a picture of its own (live.*)
-> the night itself, grass, mist, trees, sky and moon (scene.frag) -> the stars
and a shooting star behind the trees -> the fireflies and the motes (fly.*).

Named switches, for measuring what a part costs (`bench firefly --set
live_grass=0`): live_grass (0: slabs all the way), grass_amount
(times the plants of the live grass), rich_sky, motes, reeds, dew_glint,
moon_haze (times the haze that drifts past the moon). And for looking at the
moon: moon_lit (how much of it is lit, 0..1), moon_upright (1: north up, as in
an atlas), moon_peak (its brightest highland), moon_relief (times the real
moon's heights).
"""
import math

from ....screensaver import gl as G
from ....screensaver.engine import Scene
from ... import room
from .. import field

G._BLENDS.setdefault('behind', (G.FUNC_ADD, 0x0304, G.ONE))      # light that shows only where the picture's alpha lets it

# --- the camera -------------------------------------------------------------
F = 1.7                    # focal length in picture heights: about what the monitor fills of the eye at 70 cm
HORIZON = -0.20            # where the eye-level line lies on the picture (0 = the middle, -0.5 = the bottom)
CAM_H = 1.35               # metres above the ground
SHARP_Z, LENS_SCENE = 7.0, 0.020     # the land is sharp beyond SHARP_Z; nearer, it softens by LENS_SCENE * (1/z - 1/SHARP_Z)
FLY_SHARP_Z, LENS_FLY = 9.0, 0.046   # the same for a firefly's light: nearer than 9 m it opens into a disc
FLY_POINT = 0.00085        # radius of a firefly in focus, picture heights (1.8 pixels of 2160)
FLY_GLARE = 0.0035         # radius of the glare round a bright one

# --- the land, in slabs of depth (metres), nearest first -------------------------
Z = (1.7, 3.0, 6.4, 8.8, 12.0, 16.5, 23.0, 31.0, 43.0, 56.0, 78.0, 110.0)    # (the first is the lens's own: CORNER_STEMS)
NL = len(Z) - 1
BLADES = (0, 3000, 7000, 14000, 24000, 30000, 34000, 34000, 34000, 34000, 34000)        # plants grown in each slab
CORNER_STEMS = 33          # the tall stems and blades close to the lens, in the picture's bottom corners (soft: out of focus)
TREE_BAND = 0.30           # the trees' pictures start this far up the frame

# --- the live grass: between Z[LIVE[0]] and Z[LIVE[1]] the meadow is no picture; every plant is drawn each frame (live.*) ---
LIVE = (2, 7)              # the slabs it stands in for
LIVE_DENSITY = ((6.4, 300.0), (11.0, 300.0), (16.5, 210.0), (23.0, 130.0), (31.0, 85.0))    # plants to the square metre, by metres away
LIVE_SIDE = 0.6            # metres it is sown past each side of the picture (a blade there leans in)
LIVE_SEG = ((23.0, 3), (16.5, 4), (11.0, 6), (0.0, 8))       # pieces a plant's ribbon is drawn in: beyond so many metres
LIVE_THATCH = 0.14         # share of the plants that is the short thatch
LIVE_TOP = 0.42            # its picture runs this far up the frame: the tallest stalk at its nearest, and room to lean
LIVE_MAPS = (5.2, 36.0, 1.10)         # the wind's and the light's maps over that ground: from, to (m); times the picture's width
FLOWERS = (0.022, 0.0045, 0.010, 0.014)   # of the plants: seed stalks; and where their drifts are: umbels, clocks, shut daisies
PLUMES = (0.0032, 0.0012)  # and tall grasses in flower: at the live grass's near edge, at its far one
DOCKS = 0.13               # and in small patches of the nearer grass, the broad leaves of dock: share of the plants there
REEDS = (24.0, 0.09)       # reed beds toward the hollow: from so many metres away; share of the plants in a bed that are reeds
LIVE_BEND, LIVE_QUIVER = 1.3, 1.0     # how far the wind bends a blade (1 = as far as the slabs lean); how much its tip quivers
LIVE_TAKE, LIVE_DEW = 0.6, 1.0        # how much of a firefly's light the nearest live grass gives back; dew on the blades
DEW_GLINT = 14.0           # how many times brighter a bead of dew is while it throws the moon straight back
LIVE_MOON = 0.90           # the moon on a live blade, for 1 on a slab's: there are more blades here and no more moonlight
LIVE_WASH = 0.6            # how much of a wave's soft glow (SWARM_GLOW) the live grass takes: its fireflies light it themselves
POOL_M = (0.32, 1.5)       # a firefly's light on the live grass: metres at which it has fallen to half; where it ends
LIVE_GLOW = 2.0            # how brightly that light comes back off the live grass, for FLY_ON_GRASS on the slabs

# --- light (1.0 is the desktop's white; the screen reaches 3) -------------------------
# THE ONE KNOB FOR THE DARKS: the whole night at once (sky, moonlight, mist, grass, trees). It leaves alone the
# fireflies and all they light, the stars, the Milky Way and the moon's lit limb. 1.0 was set off-screen for a dark
# room: set it with the owner at the monitor. The picture holds from 0.5 to 2.
NIGHT = 1.0
SKY_GAIN = 1.0             # the sky's own glow
MOON_GAIN = 0.04           # moonlight on grass and leaves
MIST_GAIN = 1.0            # how much the mist glows with it
MIST, HAZE = 1.0, 0.12     # how much mist lies in the hollow; how much plain haze out to the far wood (optical depth)
CLOUD, BREEZE = 0.6, 1.0   # how much thin high cloud comes over (0 = never); how much the grass moves
SHEEN = (0.5, 22.0)        # the moon on the grass in still air, and how much more per metre of sway under a gust
VIGNETTE = 0.20            # how much darker the lens leaves the picture's corners (0 = not at all)
FLY_PEAK = 9.0             # a firefly in focus FLY_REF_Z metres off, at the top of its flash (none passes ~3.4: fly.vert)
FLY_REF_Z, FLY_FALLOFF = 20.0, 0.6    # how they dim with distance (2 would be the bare law; the eye is kinder)
DISC_PEAK, DISC_REF = 1.25, 0.004     # an out-of-focus firefly's disc: this bright at a radius of DISC_REF picture heights
FLY_TRAIL = 0.05           # seconds of trail behind a flying one
FLY_ON_GRASS = 0.22        # how brightly a flash lights the grass beside it
FLY_POOL, LEAF_POOL = 0.30, 0.5       # metres at which that light has fallen to about a third: in the grass; up a tree's face
SLAB_TAKE = (0.75, 0.4, 0.6, 0.8) + (1.0,) * 7      # how much of it each slab gives back (the corner stems catch it well)
SLAB_SHEEN = (0.5, 1.0, 1.9, 1.9, 1.5, 1.2) + (1.0,) * 5    # how much the gusts' sheen shows on each: most on the near tops
FRONT_M = 10.0             # a wave's glow: the swarm is weighed over patches this wide (m)
FRONT_CURVE = (0.20, 0.65) # how much of the swarm must be alight at a spot before the air glows, and for all of the glow
FRONT_FLAT, FRONT_VEIL = 0.16, 0.12   # the glow lies low (this much as tall as wide); what of it shows where no mist lies
SWARM_GLOW = (0.035, 0.10, 0.06)      # how brightly the mist glows under a wave, the grass tops, the trees' leaves

# --- the swarm --------------------------------------------------------------------
FLIERS, SITTERS = 1500, 340           # the ones that fly and flash; the ones that sit in the grass and answer
TREE_FLIERS = 280          # of the fliers, how many keep to the faces of the trees
NEAR_FLIERS, NEAR_SLOW = 6, 4.5       # the few close to the lens (soft discs), each on its own clock; how much slower
PERIOD, PERIOD_FAR, PERIOD_OWN = 3.1, 0.55, 0.12     # s: where the clocks run quickest; more, LEAD_FAR m off; each one's own
LEAD_FAR, LEAD_HOLD = 120.0, 1.6      # m; s more the far ones wait for the wave, while in step, than they would alone
HOLD_BACK = 0.07           # of the nudge, when it holds a clock back rather than hurries it (1 = the lights' even rule)
KICK = 3.0                 # the whole nudge a firefly's neighbours give it in one round, at full coupling
SEE_M, SEE_HALF = 14.0, 5.0           # a flash is seen this far; at SEE_HALF it counts half
SIGHT, REACT_S = 30.0, 0.10          # m/s the sight of a flash travels; s a firefly takes to answer (waves, not one blink)
CYCLE, CYCLE_START = 80.0, 14.0       # s: scattered -> converging -> waves -> apart; first convergence ~12 s in
TRAIN_GAP, TRAIN_PULSE, TRAIN_RISE = 0.30, 0.22, 0.08      # s: at the peak a flash is two or three quick pulses

MOTES = 5000               # seeds and midges on the air, seen when one turns in the moon or a firefly flashes beside it
MOTE_LIT, MOTE_MOON = 1.6, 0.035      # how brightly one takes a firefly's light; the moon's, as it turns
MOTE_SIZE, MOTE_DRIFT = 0.004, 0.45   # metres across; metres a second the air carries them

# --- the sky ---------------------------------------------------------------------
STARS = 4700               # strewn all over the sky
STAR_FAINTEST, STAR_PEAK = 8.0, 8.0   # the faintest magnitude drawn; what a magnitude-0 star would peak at
MILKY_STARS = 200000       # and the Milky Way's own, strewn over its band and kept where its light is (sky.glsl says where it lies)
MILKY_FAINTEST = 8.6       # the faintest of those
MILKY_SPREAD = (-0.25, 0.85, 0.75)    # where they are strewn: along the band from its middle point, from and to; how far across
MILKY_KEEP = 0.55          # a candidate stands where the band's light reaches this; fewer where it is fainter
MILKY_GLOW = 0.0180        # the light of its stars too faint to draw, where it is about 1 (milky.frag; the bulge reaches about 2)
MILKY_SIZE = (2560, 760)   # its picture over the stars' box: about 2 pixels of the screen to one of it
STAR_RADIUS, TWINKLE = 0.00042, 1.0   # picture heights; how much the air shakes them (0 = steady)
STAR_CAP = 2.2             # but no star is brighter than this: the fireflies are the brightest things here
LATITUDE = 40.0            # the pole stands this high, off to the right: the camera looks west
# The sky turns to and fro about the pole, the moon, the stars and the Milky Way with it, at an even pace: a
# pixel of this screen wears with the light it gives, so the moon must not stand still. Each showing starts
# where the sky's clock says (`kit.showing`: seconds, a moment the show picks at random); with none (the
# tests, the off-screen tools) at 0, its one fixed start. sky_turn() and moon_place() say where it is.
SKY_SWING = 2.5            # degrees each way (the moon's path on the picture: about 320 px)
SKY_PACE = 0.99 * SKY_SWING * 2 * math.pi / 2400.0    # degrees a second, evenly: 0.99 of the fastest a sine
                           # to-and-fro over 2400 s reaches (one that stands nearly still for minutes at each end),
                           # so that the moon, wherever it stands, never moves faster on the screen than such a sine
SKY_TURN = 0.999           # how sharply it turns back at each end (even_swing): about 13 s under half pace
SKY_PERIOD = SKY_SWING * 2 * math.pi * SKY_TURN / (math.asin(SKY_TURN) * SKY_PACE)   # s there and back: 26.5 min
MOON_LANE = 0.03           # and the moon's own place among the stars: up to this far (picture heights) to one side
                           # or the other of its path, as the sky's clock says (the real one's changes night by night)
LANE_PERIOD = 3.5 * 86400.0    # s it takes to go from the one side to the other and back
SUN_DIR = (0.50, -0.866)   # on the picture, from the moon toward the sun under the horizon
METEOR_FIRST, METEOR_GAP = (25.0, 70.0), (50.0, 160.0)      # s before the first shooting star, and between two
METEOR_PEAK = 1.6          # how bright its head is

# --- the moon (built once: moon_relief.frag, moon_light.frag; every frame: scene.frag) -------------
MOON_AT = (0.64, 0.25)     # where it hangs when the sky's clock reads 0, picture heights from the middle
MOON_RADIUS = 0.028        # picture heights: about 3.6 times the real moon in this lens, as the eye sees one low down
MOON_LIT = 0.30            # how much of its disc is lit: a crescent about five days old, the terminator through
                           # Tranquillitatis and Nectaris
MOON_FACE = (-3.0, 6.0)    # libration (degrees): the latitude and longitude of its point facing us (its east tipped in)
MOON_PEAK = 2.2            # its brightest highland at the lit limb (the screen's own limit is 3)
MOON_TINT = (1.07, 0.99, 0.86)        # its colour (luminance 1): low in the west the air has taken some of its blue
MOON_LOMMEL = 0.45         # how much of its light it gives back straight back toward the sun (lunar-Lambert)
MOON_RELIEF = 2.0          # its ground drawn this many times higher than the real moon's, so that at this size the
                           # terminator reads as a telescope shows it: lit rims and peaks over black floors
MOON_BAKE = 512            # its pictures, texels across (about four to a pixel of the screen)
AUREOLE = (0.034, 0.55, 0.0045, 2.6)  # its light in the air round it, for 1 of its lit limb: near glow and its width,
                                      # wide glow and its width (moon radii from the middle of its light)
MOON_HAZE = (0.0016, 0.00035, 1.0, 0.021)   # thin haze drifting past it with the high cloud (left and a little
                                            # down): picture heights a second; how much; how fast its fibres change
HAZE_WIND = (0.96, 0.28)   # the way the haze is drawn out and drifts (a unit vector)
MOON_BANDS = (110.0, 0.36) # it comes in bands: s into the showing when the first is over the moon, wherever the
                           # sky has taken it; picture heights apart


def ground(x, z):
    """world.glsl's ground(), for working out where each slab lies on the picture."""
    def smooth(a, b, v):
        t = min(1.0, max(0.0, (v - a) / (b - a)))
        return t * t * (3 - 2 * t)
    fall = -0.03 * min(22.0, max(0.0, z - 4.0))
    hollow = -0.55 * math.exp(-((z - 30.0) / 9.0) ** 2) * (0.8 + 0.2 * math.sin(x * 0.06 + 1.3))
    rise = 10.0 * smooth(30.0, 135.0, z) ** 1.1
    roll = 0.22 * math.sin(x * 0.075 + z * 0.05) * smooth(8.0, 30.0, z)
    knoll = 1.8 * math.exp(-(((x + 36.0) / 20.0) ** 2 + ((z - 58.0) / 20.0) ** 2))
    return fall + hollow + rise + roll + knoll


def screen_y(y, z):
    return HORIZON + F * (y - CAM_H) / z


def clock(t):
    """The scene's time as the motes read it (fly.vert), to be put back together in double precision: its whole
    seconds and the part of a second, each of which a float holds exactly enough. (A float alone holds a time of
    hours only to a few milliseconds.)"""
    whole = math.floor(t)
    return float(whole), t - whole


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def turn(axis, angle):
    """Rotation about a unit axis, as the 9 numbers of a column-major mat3."""
    x, y, z = axis
    c, s = math.cos(angle), math.sin(angle)
    k = 1.0 - c
    return [c + x * x * k, y * x * k + z * s, z * x * k - y * s,
            x * y * k - z * s, c + y * y * k, z * y * k + x * s,
            x * z * k + y * s, y * z * k - x * s, c + z * z * k]


POLE = (math.cos(math.radians(LATITUDE)), math.sin(math.radians(LATITUDE)), 0.0)


def even_swing(phase, sharp=SKY_TURN):
    """A to-and-fro between -1 and 1, `phase` 0..1 being there and back, at an even pace that slows only to
    turn back: 0 at phase 0, rising. (asin(k sin x) / asin(k) is a triangle wave whose corners k rounds; at
    k = 1 it would turn back at once.)"""
    return math.asin(sharp * math.sin(2 * math.pi * phase)) / math.asin(sharp)


def sky_turn(s):
    """The sky's turn about the pole, in radians, when its clock reads s seconds."""
    return math.radians(SKY_SWING) * even_swing(s / SKY_PERIOD)


def on_sky(at, sky):
    """Where a point that stands at `at` (picture heights) in the sky as it stands at no turn is once the sky
    has turned by `sky` (turn()'s 9 numbers)."""
    d = (at[0] / F, (at[1] - HORIZON) / F, 1.0)
    m = [sky[i] * d[0] + sky[i + 3] * d[1] + sky[i + 6] * d[2] for i in range(3)]
    return F * m[0] / m[2], HORIZON + F * m[1] / m[2]


def across(at):
    """Square to the path the sky's turn carries a point at `at` along, on the picture: a unit vector, up and
    to the right."""
    a, b = (on_sky(at, turn(POLE, e)) for e in (-1e-4, 1e-4))
    n = math.hypot(b[0] - a[0], b[1] - a[1])
    return (a[1] - b[1]) / n, (b[0] - a[0]) / n


ACROSS = across(MOON_AT)


def moon_place(s, sky=None):
    """Where the moon's middle is on the picture (picture heights from the middle) when the sky's clock reads s
    seconds: its own place among the stars, at most MOON_LANE to one side of its path, carried by the sky's
    turn (`sky`, when it is already worked out)."""
    lane = MOON_LANE * even_swing(s / LANE_PERIOD)
    return on_sky((MOON_AT[0] + lane * ACROSS[0], MOON_AT[1] + lane * ACROSS[1]), sky or turn(POLE, sky_turn(s)))


class Firefly(Scene):
    BLOOM = 0.0                 # every glow here is drawn where it belongs: none is laid over the whole picture

    def setup(self):
        kit = self.kit
        w, h = kit.w, kit.h
        self.aspect = w / h
        self.night = field.Night(room.read()) if kit.placed else None
        self.margin_px = round(0.035 * w)         # the slabs' pictures run this far past each side, for the wind to lean in
        self.live = bool(kit.opt('live_grass', 1))                          # the near meadow drawn plant by plant (else: slabs)
        self.defines = {'FOCAL': F, 'HORIZON': HORIZON, 'CAM_H': CAM_H, 'NL': NL, 'MARGIN': repr(self.margin_px / w),
                        'ASPECT': repr(self.aspect), 'LIVE_K0': LIVE[0], 'LIVE_K1': LIVE[1], 'LIVE_Z0': Z[LIVE[0]],
                        'LIVE_Z1': Z[LIVE[1]], 'ZG0': LIVE_MAPS[0], 'ZG1': LIVE_MAPS[1], 'GW': LIVE_MAPS[2]}
        program = lambda **files: kit.program(defines=self.defines, **files)
        self.sim = program(cs='sim.comp')
        self.wind = program(fs='wind.frag')
        self.atmos = program(fs='atmos.frag')
        self.splat = program(fs='splat.frag', vs='splat.vert')
        self.scene = program(fs='scene.frag')
        self.star = program(fs='star.frag', vs='star.vert')
        self.rich_sky = bool(kit.opt('rich_sky', 1))                        # the Milky Way and the faint stars
        self.motes = MOTES if kit.opt('motes', 1) else 0                    # seeds and midges on the air
        self.stars = (STARS + MILKY_STARS) if self.rich_sky else 1500
        self.milky = kit.target(size=MILKY_SIZE if self.rich_sky else (1, 1), fmt='rgba16f')
        if self.rich_sky:
            kit.draw(program(fs='milky.frag'), self.milky)
        self.streak = program(fs='meteor.frag', vs='meteor.vert')
        self.fly = program(fs='fly.frag', vs='fly.vert')
        self.out = kit.target()
        self.windmap = kit.target(size=(256, NL), fmt='rgba16f')
        self.air = kit.target(scale=0.125, fmt=['rgba16f'] * 2)             # cloud and mist: all soft
        self.light = kit.target(scale=0.25, fmt=['rgba16f'] * 3)             # a channel per slab, one for the far wood
        self.front = kit.target(scale=1 / 16, fmt=['rgba16f'] * 3)           # the same: how much of the swarm is alight
        self._bake()
        self._grow(program)
        self._swarm()
        self.moon_face, moon_look = self._moon()
        # Sowing is complete. Use the kit's seeded stream for the stars,
        # keeping Firefly's original sequence separate from the leaders.
        self.sky_rng = kit.rng
        self.sky_rng.seed(kit.seed * 7919 + 17)
        self.leader_cycle = None
        self.meteor, self.next_meteor = None, self.sky_rng.uniform(*METEOR_FIRST)
        self.pole = POLE
        self.sky_from = float(kit.showing or 0.0)                           # the sky's clock at this showing's start
        banded = moon_place(self.sky_from + MOON_BANDS[0])                  # where the moon is when the first band is over it

        # what never changes from frame to frame, worked out once
        depths = ('1fv', list(Z))
        air0, air1 = self.air.textures
        layers = {f'uSlab[{k}]': self.slabs[k] for k in range(NL)}
        layers.update(uBand=('4fv', [v for band in self.bands for v in band]), uWind=self.windmap,
                      uAir0=air0, uAir1=air1, uTreesFar=self.trees_far, uStand=self.stand, uTreeBand=self.tree_band,
                      uLive=int(self.live), uLayer=self.layer.textures[0], uCover=self.layer.textures[1],
                      uLayerTop=self.layer_top)
        look = (LIVE_BEND, LIVE_QUIVER, LIVE_TAKE * LIVE_GLOW, LIVE_DEW)
        # Only the two nearest silhouettes can rise past this ordinate.
        bands = [v + 1.0 / inv for k, (v, inv, _, _) in enumerate(self.bands)
                 if k >= 2 and not (self.live and LIVE[0] <= k < LIVE[1])]
        canopy = max(self.layer_top, *bands) + 1.0 / h
        self.fixed = {
            'sim': {'uCount': FLIERS + SITTERS, 'uSenders': FLIERS - NEAR_FLIERS,
                    'uSee': (SEE_M, SEE_HALF, SIGHT, REACT_S),
                    'uClock': (PERIOD, PERIOD_FAR, PERIOD_OWN, KICK), 'uHoldBack': HOLD_BACK, 'uAloneSlow': NEAR_SLOW,
                    'uTrainShape': (TRAIN_GAP, TRAIN_PULSE, TRAIN_RISE)},
            'wind': {'uBreeze': BREEZE, 'uZmid': ('1fv', [math.sqrt(Z[k] * Z[k + 1]) for k in range(NL)]),
                     'uZfar': ('1fv', list(Z[1:])), 'uZnear': ('1fv', list(Z[:-1]))},
            'field': {'uBreeze': BREEZE},
            'pool': {'uPoolM': POOL_M},
            'live': {'uLayerTop': self.layer_top, 'uField': self.field, 'uPool': self.pool, 'uAir0': air0,
                     'uFront0': self.front.textures[0], 'uFront1': self.front.textures[1], 'uZ': depths,
                     'uLiveLook': look, 'uSheen': SHEEN, 'uFrontCurve': FRONT_CURVE, 'uFlyGain': FLY_ON_GRASS,
                     'uSkyGain': SKY_GAIN * NIGHT, 'uMoonGain': MOON_GAIN * NIGHT, 'uMistGain': MIST_GAIN * NIGHT,
                     'uLiveMoon': LIVE_MOON, 'uSwarmGlow': (SWARM_GLOW[0], SWARM_GLOW[1] * LIVE_WASH, SWARM_GLOW[2]),
                     'uDewGlint': DEW_GLINT * float(kit.opt('dew_glint', 1))},
            'atmos': {'uZ': depths, 'uHaze': HAZE},
            'splat': {'uZ': depths, 'uPool': (FLY_POOL, LEAF_POOL), 'uFront': (0.0, 0.0, 0.0, 0.0), 'uReach': 4.5},
            'front': {'uZ': depths, 'uPool': (FLY_POOL, LEAF_POOL), 'uReach': 2.2,
                      'uFront': (FRONT_M, self.crowd_at_50m(), 0.45, FRONT_FLAT)},
            'scene': {**layers, 'uCanopy': canopy,
                      'uLight0': self.light.textures[0], 'uLight1': self.light.textures[1],
                      'uLight2': self.light.textures[2], 'uFront0': self.front.textures[0],
                      'uFront1': self.front.textures[1], 'uFront2': self.front.textures[2],
                      'uFrontCurve': FRONT_CURVE, 'uSwarmGlow': SWARM_GLOW, 'uVeil': FRONT_VEIL, 'uSun': SUN_DIR,
                      'uMoonPeak': float(kit.opt('moon_peak', MOON_PEAK)), 'uMoonTex': self.moon_face,
                      'uMoonLook': moon_look, 'uMoonTint': MOON_TINT, 'uAureole': AUREOLE,
                      'uMoonHazeAmount': MOON_HAZE[2] * float(kit.opt('moon_haze', 1)),
                      'uMoonBands': (banded[0] * HAZE_WIND[0] + banded[1] * HAZE_WIND[1]
                                     + MOON_BANDS[0] * (MOON_HAZE[0] * HAZE_WIND[0] + MOON_HAZE[1] * HAZE_WIND[1]),
                                     MOON_BANDS[1]), 'uMoonWind': HAZE_WIND,
                      'uNight': NIGHT, 'uSkyGain': SKY_GAIN * NIGHT, 'uMilky': self.milky,
                      'uMilkyGain': MILKY_GLOW if self.rich_sky else 0.0,
                      'uMoonGain': MOON_GAIN * NIGHT, 'uMistGain': MIST_GAIN * NIGHT, 'uFlyGain': FLY_ON_GRASS,
                      'uTake': ('1fv', list(SLAB_TAKE)), 'uSheen': SHEEN, 'uVignette': VIGNETTE,
                      'uPool': self.pool, 'uLiveLook': look, 'uZ': depths},
            'star': {'uStar': (STAR_FAINTEST if self.rich_sky else 7.0, STAR_PEAK, STAR_RADIUS, TWINKLE), 'uStarCap': STAR_CAP,
                     'uField': STARS if self.rich_sky else 1500, 'uMilky': self.milky,
                     'uMilkyStars': (MILKY_FAINTEST, *MILKY_SPREAD), 'uMilkyKeep': MILKY_KEEP},
            'fly': {**layers, 'uZ': depths, 'uLens': (LENS_FLY, FLY_SHARP_Z, FLY_POINT, FLY_GLARE),
                    'uCount': FLIERS + SITTERS, 'uMote': (MOTE_LIT, MOTE_MOON * NIGHT, MOTE_SIZE, MOTE_DRIFT),
                    'uLight0': self.light.textures[0], 'uLight1': self.light.textures[1], 'uLight2': self.light.textures[2],
                    'uShine': (FLY_PEAK, FLY_REF_Z, FLY_FALLOFF, FLY_TRAIL), 'uDisc': (DISC_PEAK, DISC_REF)}}

        # A program keeps the numbers it is given. So what never changes is handed over once, here, and a
        # frame names only the pictures a program reads (self.reads) and what has changed since the last one
        # (render): python's own time per frame is part of the frame's budget.
        made = {'wind': self.wind, 'atmos': self.atmos, 'splat': self.splat, 'scene': self.scene, 'star': self.star,
                'fly': self.fly, 'streak': self.streak}
        if self.live:
            made.update(field=self.field_p, pool=self.pool_p, live=self.live_p)
        self.reads = {}
        catch = (1.0 / field.SIGHT, field.CATCH_RISE, field.CATCH_FADE)
        kit.compute(self.sim, (0,), kit.room(**self.fixed['sim'], uCatch=catch))
        for name, one in made.items():
            given = {'uRes': (float(w), float(h)), **self.fixed.get(name, {})}
            kit.draw_instances(one, self.out, 0, uniforms=given)
            self.reads[name] = {k: v for k, v in given.items() if isinstance(v, (G.Texture, G.Target, G.Pair))}
        self.pools, self.fronts = ({k: self.fixed[name][k] for k in ('uFront', 'uReach')} for name in ('splat', 'front'))

    # --- drawn once ---------------------------------------------------------
    def _bake(self):
        """The land's pictures: each slab of grass grown blade by blade, the wood and
        the stand. What is only needed for this is made on the card directly and
        freed again."""
        kit, ctx = self.kit, self.kit.ctx
        w, h = kit.w, kit.h
        res = (float(w), float(h))
        once = lambda **files: ctx.program(defines=self.defines, dirs=[kit.folder], **files)
        ground_p, blade_p = once(fs='ground.frag'), once(fs='blade.frag', vs='blade.vert')
        blur_p, trees_p = once(fs='blur.frag'), once(fs='trees.frag')
        wide = w + 2 * self.margin_px
        xs = [(-0.5 + i / 16) * self.aspect * 1.08 for i in range(17)]
        self.slabs, self.bands = [], []
        for k in range(NL):
            zn, zf = Z[k], Z[k + 1]
            if self.live and LIVE[0] <= k < LIVE[1]:  # drawn live: no picture of it is kept
                self.slabs.append(kit.texture(1, 1, 'rgba8', data=bytes(4)))
                self.bands.append((0.0, 1.0, 0.0, 0.0))
                continue
            tall = 1.75 if k < 2 else 1.25            # the tallest thing that grows in it (m)
            low = min(screen_y(ground(sx * zn / F, zn), zn) for sx in xs) - 0.01
            high = max(screen_y(ground(sx * z / F, z) + tall, z) for sx in xs for z in (zn, zf)) + 0.01
            row0 = max(0, math.floor((low + 0.5) * h)) if k else 0
            row1 = max(min(h, math.ceil((high + 0.5) * h)), row0 + 2)
            v0, v1 = row0 / h, row1 / h
            target = kit.target(size=(wide, row1 - row0), fmt='rgba8')
            kit.clear(target)
            uniforms = {'uRes': res, 'uBakeBand': (v0, v1), 'uZ': (zn, zf)}
            kit.draw(ground_p, target, uniforms)
            plants = BLADES[k] or CORNER_STEMS
            kit.draw_instances(blade_p, target, plants, vertices=30, blend='premul', uniforms={
                **uniforms, 'uCount': plants, 'uSeed': 100 + k, 'uCorner': 1.0 if k == 0 else 0.0,
                'uMix': (0.56 if k > 1 else 0.3, 0.02 if k > 1 else 0.04, 0.3 if k < 2 else 0.0),
                'uDew': 1.0 if 2 < k < 7 else 0.0,
                'uMoonShare': (0.45, 0.6)[k] if k < 2 else 1.0 if k < 6 else 0.6 if k < 8 else 0.4,
                'uClump': 1.0 + max(0.0, (0.5 * (zn + zf) - 14.0) / 14.0)})
            zm = math.sqrt(zn * zf)
            blur_px = LENS_SCENE * max(0.0, 1.0 / zm - 1.0 / SHARP_Z) * h
            blur_px *= 0.7 if k == 0 else 1.0         # (the corner stems keep their shape)
            if blur_px > 0.6:                         # nearer than the lens holds sharp
                spare = ctx.target(wide, row1 - row0, 'rgba8')
                kit.draw(blur_p, spare, {'uSrc': target, 'uStep': (1.0 / wide, 0.0), 'uSigma': blur_px / 1.6})
                kit.draw(blur_p, target, {'uSrc': spare, 'uStep': (0.0, 1.0 / (row1 - row0)), 'uSigma': blur_px / 1.6})
                spare.delete()
            self.slabs.append(target)
            sway = (0.5 if k == 0 else 1.0) * F / zm / self.aspect / (1.0 + 2.0 * self.margin_px / w)
            self.bands.append((v0, 1.0 / (v1 - v0), sway, SLAB_SHEEN[k]))
        rows = h - round(TREE_BAND * h)
        self.tree_band = (1.0 - rows / h, h / rows)
        self.trees_far = kit.target(size=(w, rows), fmt='rgba8')
        self.stand = kit.target(size=(w, rows), fmt='rgba8')
        for which, target in ((0, self.trees_far), (1, self.stand)):
            kit.draw(trees_p, target, {'uRes': res, 'uBakeBand': (self.tree_band[0], 1.0), 'uWhich': which})
        for made in (ground_p, blade_p, blur_p, trees_p):
            made.delete()

    def _grow(self, program):
        """The live grass: every plant between Z[LIVE[0]] and Z[LIVE[1]] as a few numbers on the card (grow.comp), sown
        as thickly as LIVE_DENSITY says and kept from the farthest to the nearest; and what it is drawn with."""
        kit, w, h = self.kit, self.kit.w, self.kit.h
        rows = max(2, round(LIVE_TOP * h))
        self.layer_top = rows / h
        if not self.live:
            self.layer = kit.target(size=(1, 1), fmt=['rgba8', 'r8'])
            self.field = self.pool = self.layer.textures[0]
            return
        self.layer = kit.target(size=(w, rows), fmt=['rgba16f', 'r16f'], filter='nearest')
        self.field = kit.target(size=(256, 96), fmt='rgba16f')
        self.pool = kit.target(size=(512, 288), fmt='rgba16f')
        self.field_p, self.pool_p = program(fs='field.frag'), program(fs='pool.frag', vs='pool.vert')
        self.live_p = program(fs='live.frag', vs='live.vert')

        def density(z):
            for (z0, d0), (z1, d1) in zip(LIVE_DENSITY, LIVE_DENSITY[1:]):
                if z <= z1:
                    return d0 + (d1 - d0) * max(0.0, z - z0) / (z1 - z0)
            return LIVE_DENSITY[-1][1]
        z0, z1, steps = Z[LIVE[0]], Z[LIVE[1]], 512
        dz = (z1 - z0) / steps
        zs = [z1 - (i + 0.5) * dz for i in range(steps)]                    # from the far edge inward
        sown = [density(z) * (self.aspect * z / F + 2.0 * LIVE_SIDE) * dz for z in zs]
        total = sum(sown)
        self.plants_n = int(total * float(kit.opt('grass_amount', 1.0))) // 3 * 3
        knots, run, i = [z1], 0.0, 0
        for share in range(1, 32):                                          # metres away at equal shares of the plants
            while run + sown[i] < total * share / 32:
                run += sown[i]
                i += 1
            knots.append(zs[i] + 0.5 * dz - dz * (total * share / 32 - run) / sown[i])
        knots.append(z0)
        # drawn in ranges, the farthest first: (first plant, how many, pieces of its ribbon)
        self.ranges, first = [], 0
        for beyond, pieces in LIVE_SEG:
            share = next((i + (knots[i] - beyond) / (knots[i] - knots[i + 1]) for i in range(32) if knots[i + 1] <= beyond), 32.0)
            last = min(self.plants_n, int(self.plants_n * share / 32) // 3 * 3) if beyond > z0 else self.plants_n
            if last > first:
                self.ranges.append((first, last - first, pieces))
            first = last
        self.plants = kit.buffer(size=self.plants_n * 64)
        kit.compute(program(cs='grow.comp'), ((self.plants_n + 63) // 64,), buffers={0: self.plants}, uniforms={
            'uCount': self.plants_n, 'uSeed': 211, 'uZcdf': ('1fv', knots), 'uSide': LIVE_SIDE, 'uFlowers': FLOWERS,
            'uThatch': LIVE_THATCH, 'uPlumes': PLUMES, 'uReeds': REEDS if kit.opt('reeds', 1) else (1e6, 0.0),
            'uDocks': DOCKS})

    def _moon(self):
        """The moon's face, built once: its ground (moon_relief.frag), then that ground in the sun's light
        (moon_light.frag), into a picture with all its mip levels that the frame reads as the disc stands.
        Returns the picture and how the frame reads it: (its level of detail on this screen, how many radii
        the picture reaches from its middle, and the middle of the moon's light as one point, in radii from
        the disc's middle: the crescent's, which the glow round it is centred on)."""
        kit, ctx = self.kit, self.kit.ctx
        lit = float(kit.opt('moon_lit', MOON_LIT))                           # (switches for looking at it: its phase,
        east = (1.0, 0.0) if kit.opt('moon_upright', 0) else SUN_DIR         #  and north up as in an atlas)
        cos_a = min(1.0, max(-1.0, 2.0 * lit - 1.0))                         # the phase angle: sun, moon, eye
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        sun = (east[0] * sin_a, east[1] * sin_a, cos_a)                      # toward the sun from the moon (z: toward us)
        limb = max((1.0 - MOON_LOMMEL) * sin_a + 2.0 * MOON_LOMMEL, 1.0)     # what its brightest place at the lit limb gives
        pad = 1.0 + 6.0 / MOON_BAKE                                          # (three texels past the edge)
        shared = {'uMoonEast': east, 'uMoonFace': tuple(math.radians(v) for v in MOON_FACE), 'uMoonPad': pad,
                  'uMoonSun': sun}
        relief = ctx.target(MOON_BAKE, MOON_BAKE, 'rgba32f')
        kit.draw(kit.program(fs='moon_relief.frag'), relief, {**shared, 'uZero': 0})
        ctx.flush()                                                          # (the card takes its work in short pieces)
        face = kit.target(size=(MOON_BAKE, MOON_BAKE), fmt='rgba16f', mips=True)
        kit.draw(kit.program(fs='moon_light.frag'), face, {**shared, 'uRelief': relief, 'uTexel': 2.0 * pad / MOON_BAKE,
                                                           'uLommel': MOON_LOMMEL, 'uLimbLight': limb,
                                                           'uReliefScale': float(kit.opt('moon_relief', MOON_RELIEF))})
        face.tex.mipmaps()
        relief.delete()
        ctx.flush()
        # the middle of its light: a smooth ball lit the same way, weighed over its disc
        total = sx = sy = 0.0
        steps = 48
        for j in range(steps):
            y = (j + 0.5) / steps * 2.0 - 1.0
            for i in range(steps):
                x = (i + 0.5) / steps * 2.0 - 1.0
                r2 = x * x + y * y
                if r2 >= 1.0:
                    continue
                z = math.sqrt(1.0 - r2)
                mu0 = max(0.0, x * sun[0] + y * sun[1] + z * sun[2])
                light = (1.0 - MOON_LOMMEL) * mu0 + 2.0 * MOON_LOMMEL * mu0 / (mu0 + max(z, 0.05))
                total, sx, sy = total + light, sx + light * x, sy + light * y
        lod = max(0.0, math.log2(MOON_BAKE / (2.0 * pad * MOON_RADIUS * kit.h)))
        return face, (lod, pad, sx / total, sy / total)

    def _swarm(self):
        """Where each firefly keeps to, and where its clock starts. Most are far off (the
        meadow is deep). Only a handful are close enough to the lens to be discs, and those
        keep their own time, so a wave never sets a row of discs off at once."""
        rng, data = self.kit.rng, []
        half = 0.5 * self.aspect / F * 1.12
        for i in range(FLIERS + SITTERS):
            kind = 0.0                                    # as sim.comp reads home.w
            if i >= FLIERS:                               # in the grass, out to the foot of the bank: it answers
                kind = 1.0
                z = rng.uniform(9.0 ** 1.15, 85.0 ** 1.15) ** (1 / 1.15)
                x, height = rng.uniform(-1.0, 1.0) * half * z, rng.uniform(0.25, 0.55)
            elif i < TREE_FLIERS // 2:                    # up the face of the stand on the knoll
                kind = 0.25
                z, x = rng.uniform(44.0, 56.0), rng.uniform(-64.0, -15.0)
                height = 1.0 + 11.0 * rng.random() ** 1.4
            elif i < TREE_FLIERS:                         # and along the far wood's edge
                kind = 0.25
                z = rng.uniform(98.0, 111.0)
                x, height = rng.uniform(-1.0, 1.0) * half * z, 1.0 + 8.0 * rng.random() ** 1.5
            elif i >= FLIERS - NEAR_FLIERS:               # close to the lens: a soft disc now and then
                kind = 2.0
                if i >= FLIERS - 3:                       # three of them keep to the bottom corners, by the tall stems
                    z = rng.uniform(1.9, 3.0)
                    x, height = rng.choice((-1.0, 1.0)) * rng.uniform(0.62, 0.88) * half * z, rng.uniform(0.9, 1.25)
                else:
                    z = rng.uniform(2.6, 7.5)
                    x, height = rng.uniform(-0.9, 0.9) * half * z, rng.uniform(0.8, 2.3)
            else:                                         # over the meadow: thinner sown the farther out
                z = rng.uniform(9.0 ** 1.15, 104.0 ** 1.15) ** (1 / 1.15)
                x, height = rng.uniform(-1.0, 1.0) * half * z, 0.55 + 2.0 * rng.random() ** 1.6
            wake = 9.0 * rng.random() ** 1.5              # they come out a few at a time
            phase = rng.random() - wake / 3.4
            bright = (0.5 if kind == 1.0 else 1.0) * rng.uniform(0.75, 1.0)
            data += [x, height, z, phase,
                     0.0, 0.0, 0.0, rng.random(),
                     600.0, 1.0, 0.6, 0.0,
                     x, height, z, kind,
                     rng.uniform(0.0, 2 * math.pi), rng.random(), 0.0, bright]
        packed = self.kit.floats(data)
        self.flies = [self.kit.buffer(data=packed), self.kit.buffer(data=packed)]

        # Dispatch nearby clocks together. A group can then pass over an
        # unseen neighbour in one step. Never rearrange the real buffers:
        # the identities, sum order and original flight paths must survive.
        def aisle(i):
            row = int(data[20 * i + 2] / SEE_M)
            return row, data[20 * i] * (1 if row % 2 else -1)
        lanes = sorted(range(FLIERS + SITTERS), key=aisle)
        self.lanes = self.kit.buffer(data=self.kit.floats(lanes))

    # --- every frame ---------------------------------------------------------
    def render(self, frame):
        kit, t, reads = self.kit, frame.t, self.reads
        count = FLIERS + SITTERS

        # the swarm's clocks: how strongly a flash seen pulls them rises and falls over CYCLE
        c = (t + CYCLE_START) % CYCLE
        couple = smoothstep((c - 26.0) / 12.0) - smoothstep((c - 62.0) / 6.0)
        train = smoothstep((c - 44.0) / 6.0) - smoothstep((c - 52.0) / 6.0)
        was, now = self.flies
        cycle = math.floor((t + CYCLE_START - 70.0) / CYCLE)
        if cycle != self.leader_cycle:
            self.leader = self._leader(cycle)
            self.leader_cycle = cycle
        # Subtract the start on the CPU. The shader only sees a few
        # seconds, even after months of the two PCs sharing the clock.
        cue = self.night.passing(frame.show) if self.night else None
        if cue:
            source, target, age = cue
            call, reply = (*source, age), (*target, math.dist(source, target))
        else:
            call, reply = (0., 0., 0., -1.), (0., 0., 0., 0.)
        kit.compute(self.sim, ((count + 63) // 64,), buffers={0: was, 1: now, 2: self.lanes}, uniforms={
            'uCall': call, 'uReply': reply,
            'uDt': float(frame.dt), 'uFrame': int(frame.n), 'uCouple': couple, 'uTrain': train,
            'uLead': (*self.leader, LEAD_FAR, LEAD_HOLD)})
        self.flies = [now, was]
        swarm = {0: now}

        # the wind and the air (fast things are handed over as wrapped phases: see docs/SCREENSAVER.md on time)
        tau = 2 * math.pi
        breeze = {'uTime': float(t), 'uFlutter': ((t * 5.1) % tau, (t * 8.3) % tau)}
        kit.draw(self.wind, self.windmap, breeze)
        kit.draw(self.atmos, self.air, {'uTime': float(t), 'uAir': (CLOUD, MIST, t * 0.0042, t * 0.0006)})

        # the fireflies' light on the land: a pool round each, and how much of the swarm is alight where (a wave's front)
        kit.clear(self.light)
        kit.draw_instances(self.splat, self.light, count, uniforms=self.pools, blend='add', buffers=swarm)
        kit.clear(self.front)
        kit.draw_instances(self.splat, self.front, count, uniforms=self.fronts, blend='add', buffers=swarm)

        # the sky's turn, and the moon with it (nothing bright stands still on the screen), as far as the sky's
        # clock has got in this showing
        s = self.sky_from + t
        sky = ('mat3', turn(POLE, sky_turn(s)))
        moon = (*moon_place(s, sky[1]), MOON_RADIUS, 1.0)

        # the live grass: the wind over its ground, the fireflies' light on that ground, then every plant as
        # it stands, the farthest first
        if self.live:
            kit.draw(self.field_p, self.field, breeze)
            kit.clear(self.pool)
            kit.draw_instances(self.pool_p, self.pool, count, blend='add', buffers=swarm)
            kit.clear(self.layer)
            grass = {**reads['live'], 'uMoonUV': (moon[0] / self.aspect + 0.5, moon[1] + 0.5),
                     'uQuiver': ((t * 2.7) % tau, (t * 3.9) % tau, (t * 5.3) % tau, (t * 6.9) % tau)}
            for first, plants, pieces in self.ranges:
                kit.draw_instances(self.live_p, self.layer, plants, vertices=2 * (pieces + 1), blend='premul',
                                   buffers={0: self.plants}, uniforms={**grass, 'uFirst': first, 'uSeg': pieces})
                grass = {}                                                  # (the rest stays as the first draw left it)

        kit.draw(self.scene, self.out, {**reads['scene'], 'uMoon': moon, 'uSky': sky,
                                        'uMoonHaze': (t * MOON_HAZE[0], t * MOON_HAZE[1], t * MOON_HAZE[3])})
        kit.draw_instances(self.star, self.out, self.stars, blend='behind',
                           uniforms={**reads['star'], 'uSky': sky, 'uTwinkle': t % 64.0})
        self._shooting_star(t)
        kit.draw_instances(self.fly, self.out, count + self.motes, blend='add', buffers=swarm,
                           uniforms={**reads['fly'], 'uClock': clock(t)})
        return self.out

    def crowd_at_50m(self):
        """How many of the meadow's fliers one patch of a wave's glow holds, 50 m off (what _swarm sows there)."""
        fliers = FLIERS - TREE_FLIERS - NEAR_FLIERS
        per_metre_away = fliers * 1.15 * 50.0 ** 0.15 / (104.0 ** 1.15 - 9.0 ** 1.15)
        across = self.aspect / F * 1.12 * 50.0
        return per_metre_away / across * math.pi * FRONT_M ** 2 / 2.0

    def _leader(self, cycle):
        """Where the clocks run quickest during this round of the swarm falling into step: the
        waves of that round start there. A new place every round, the same for the same seed."""
        # One draw for the position per round, independent of how many
        # shooting stars have passed. Never advance their sequence here.
        rng = self.kit.rng
        sky = rng.getstate()
        try:
            rng.seed(self.kit.seed * 1009 + cycle)
            z = 105.0 - 90.0 * rng.random() ** 1.6  # usually far off, so a wave comes toward the lens
            return rng.uniform(-0.75, 0.75) * 0.5 * self.aspect / F * z, z
        finally:
            rng.setstate(sky)

    def _shooting_star(self, t):
        """Now and then, never on a beat: a thin streak down the sky, gone in well under a second."""
        rng = self.sky_rng
        if self.meteor is None:
            if t < self.next_meteor:
                return
            way = math.radians(rng.uniform(18.0, 58.0))
            side = rng.choice((-1.0, 1.0))
            self.meteor = {'t0': t, 'life': rng.uniform(0.45, 0.85),
                           'from': (rng.uniform(-0.35, 1.05), rng.uniform(0.22, 0.46)),
                           'way': (side * math.cos(way), -math.sin(way)), 'speed': rng.uniform(0.38, 0.62),
                           'train': rng.uniform(0.07, 0.15), 'bright': METEOR_PEAK * rng.uniform(0.45, 1.0)}
        m = self.meteor
        age = (t - m['t0']) / m['life']
        if age >= 1.0:
            self.meteor, self.next_meteor = None, t + rng.uniform(*METEOR_GAP)
            return
        glow = smoothstep(age / 0.12) * (1.0 - smoothstep((age - 0.55) / 0.45))
        run = m['speed'] * (t - m['t0'])
        head = (m['from'][0] + m['way'][0] * run, m['from'][1] + m['way'][1] * run)
        self.kit.draw_instances(self.streak, self.out, 1, blend='behind', uniforms={
            'uMeteor': (*head, *m['way']),
            'uMeteorLook': (min(m['train'], run + 1e-4), m['bright'] * glow, 0.00055, 0.0)})


SCENE = Firefly

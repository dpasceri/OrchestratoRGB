"""Sizes the shaders and the module share, and the knobs for taste.

Lengths are picture heights. The eye sits at the origin and looks along +z (into
the picture), a little down; +y is up. The liquid comes out of the dark at Y_CEIL
and ends in the pool at Y_POOL.
"""
import math

# --- the room ----------------------------------------------------------------------------
Y_CEIL = 0.52            # where the liquid hangs from (the eye never sees it: it is dark up there)
Y_POOL = -0.62           # the pool's surface
FOCAL = 1.6              # the lens: picture heights from the eye to a picture one height tall
PITCH = math.radians(5.0)   # the eye looks this far down: more pool, and the near drops' roots are above the picture
Z_NEAR, Z_FAR = 1.5, 6.0   # where drips stand, nearest and farthest
SIDE_K, SIDE_0 = 0.80, 0.25  # how far to the side they stand at depth z: SIDE_K * z + SIDE_0 (the picture's edge is at 0.74 z)
APART = 0.36             # the least distance between two drips
R_SMALL, R_GREAT = 0.045, 0.120   # a drip's own bead, smallest and greatest
BASE = 1.45              # the widest a drip's liquid gets, in radii of its greatest bead
PAD = 0.004

# --- the grid a ray walks ------------------------------------------------------------------
CELL = 0.40
GX0 = -(SIDE_K * Z_FAR + SIDE_0 + 0.2)
GZ0 = Z_NEAR - 0.2
GX = math.ceil(-2.0 * GX0 / CELL)
GZ = math.ceil((Z_FAR + 0.2 - GZ0) / CELL)
PER_CELL = 8             # drips a cell can list (two texels)

# --- what the card is told about each drip ----------------------------------------------------
NS_MAX = 250             # drips (one byte names one in the picture of who is in front)
MSEG = 15                # round parts a drip can have at once: 4 hanging, 2 the bead, 3 pearls, 4 the pool's answer, 1 its pearl
HEAD = 3                 # rows before the parts: place, counts, colour
ROWS = HEAD + 2 * MSEG
NRING = 5                # landings that send rings: the bead, three pearls, the pool's own pearl
NEV = NRING + 1          # ... and one row for the light under a falling bead
TPS = 4096               # ticks of the scene's clock in a second (whole numbers: exact after any number of hours)

# --- the pool's map: its slope and its glow, laid out the way the eye sees the pool ---------------
MAP_W, MAP_H = 3072, 512
MAP_U = 1.05             # x / z it covers, either side (the picture's edge is at 0.74)
MAP_Z0, MAP_Z1 = 1.30, 7.0   # depths it covers, as seen from the eye

# --- the motion ------------------------------------------------------------------------------
GRAVITY = 0.085          # picture heights per second squared: the slow motion's depth
PERIOD = (17.0, 36.0)    # seconds from one bead of a drip to its next
STRING_PERIOD = (26.0, 40.0)   # ... and the time a pair of small pearls takes from the dark to the pool
T_NECK = 6.5             # the last seconds before a bead lets go: the pear sags, its neck thins to a thread
BETA = 3.2               # how late the thread's stretch comes (bigger = later, faster)
RING_SPEED = 0.15        # how fast a ring runs out over the pool
RING_LIFE = 12.0         # seconds a landing's rings last

ENV_N = 512              # the studio, as a picture a ray looks its light up in
IOR = 1.46

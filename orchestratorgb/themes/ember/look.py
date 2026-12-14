"""Ember: one fire, read from where every light is.

The same draught feeds the two cases and the coals raked out over the desk. A
thin orange seam splits each log. On the fans it opens into tongues with bright
folds, then thins into smoke. On the keys it breaks into pockets. An ember can
leave one, catch in the log across the back and lift into the glow on the wall.
The four desk logos anticipate the wind. A roar opens the seams together and
the flock on the cooler breaks through its ring (cooler_screen.py).

The rule that binds it (docs/MULTI_MACHINE.md, "The timetable rule"): a colour comes only
from the show time and from where the light is. No dice while it runs and no memory from
one frame to the next; chance comes from looks.hashf, the same on every machine. Every
moment is found from the time: the roar's starts are read off the show time ("Ember's
roar"), and so are the leaps, the sparks, the pops and the crackle. A few answers are kept
(functools.lru_cache), each a pure function of a slot's number, so that a slot is not
asked again on every frame it lasts: kept or not, every colour is the same.

- `Look` (rig.py's contract): the theme on a mapped machine. Its lights, with their
  places, are sorted into their parts once, in __init__; frame() works out only the
  devices it is asked for.
- `Scene`: the theme on this PC, an engine scene. Its fans are the same fire, drawn by
  the same Look over this PC's own lights (linkmap's fans set in this case's millimetres
  where the 3D page stands them, _this_pc), with the knobs added. Its case lights take
  the same breath at their workers' own pace. Its desk lights follow the bed all the way to the towers.
"""
from bisect import bisect_left, bisect_right
import functools
import json
import math
from pathlib import Path
import zlib

from ..looks import (EMBER_PALETTE, FAN_MM, PLACES, WHITE_HOT, flash, hashf, smoothstep, spark_color,
                     make_palette, toward, travel)
from ..rig import Light
from ...map.kinds import PLAIN

TWO_PI = 2.0 * math.pi
FAN_KINDS = ('qx', 'lx', 'rx', *PLAIN)     # the map's kinds of fan: a hub's three, and a plain fan of any size (one on a board's plug)
ROAR_CAP = 0.92         # no roar or stoke lifts a flame or a coal past this: the tops stay red-orange, never gold

# One table for every colour: heat 0 (a dull coal) to 1 (gold), on to white-hot at 1.3.
STEPS = 400
# A little reflected ash in the darkest cracks. Keep the reds separate from
# the amber centres. Only the moving points and the logos get to cream.
_CINDERS = make_palette([(0.00, (36, 8, 7)), (0.22, (83, 7, 5)), (0.38, (167, 10, 2)),
                         (0.54, (244, 37, 1)), (0.78, (255, 119, 6)), (1.00, (255, 185, 41))])
_HEAT = tuple(_CINDERS(i / STEPS) if i <= STEPS else
              toward(_CINDERS(1.0), WHITE_HOT, (i / STEPS - 1.0) / 0.3)
              for i in range(int(1.3 * STEPS) + 1))
_TOP = len(_HEAT) - 1


def colour(heat):
    """The colour of a heat, from the one table (0 to 1.3)."""
    i = int(heat * STEPS)
    return _HEAT[0 if i < 0 else _TOP if i > _TOP else i]


# -- the clock every machine shares ---------------------------------------------------------

def breath(t):
    """The bellows' push, -1 to 1: two slow swells that never fall in step (8.5 s and 5.3 s)."""
    return 0.6 * math.sin(TWO_PI * t / 8.5) + 0.4 * math.sin(TWO_PI * t / 5.3 + 1.0)


def bellows(t):
    """0..1: the breath as it blows on the fire (only its push, shaped)."""
    s = 0.6 * math.sin(TWO_PI * t / 8.5) + 0.4 * math.sin(TWO_PI * t / 5.3 + 1.0)
    return s * math.sqrt(s) if s > 0.0 else 0.0


BREATH_MEAN, BREATH_GAIN = 0.162, 0.417     # bellows() on the whole, and how it follows breath()


def drive(t):
    """About the time integral of bellows(): how far a thing that goes faster with each
    breath has got. Closed form (mean pace plus the integral of the push), so it needs no
    memory; it stays within about a second of the true integral, forever."""
    return BREATH_MEAN * t - BREATH_GAIN * ((0.6 * 8.5 / TWO_PI) * math.cos(TWO_PI * t / 8.5)
                                            + (0.4 * 5.3 / TWO_PI) * math.cos(TWO_PI * t / 5.3 + 1.0))


# The roar: one in each ROAR_SLOT of the show's clock, due somewhere in the slot's first
# ROAR_JITTER seconds, so one is due 70 to 140 s after the last; and it grows out of the
# first breath after that which rises through ROAR_ON. Read off the show time with
# looks.hashf (docs/MULTI_MACHINE.md, "Ember's roar"), so every machine roars at the same
# instant.
ROAR_SLOT, ROAR_JITTER = 105.0, 35.0
ROAR_ON = 0.3
ROAR_SEEK = (0.2, 30.0)         # s: how finely, and how far on, that breath is looked for
ROAR_SHAPE = (0.5, 1.2, 3.2)    # s: rise, hold, fall
ROAR_LONG = sum(ROAR_SHAPE)
ROAR_AREA = 0.5 * ROAR_SHAPE[0] + ROAR_SHAPE[1] + 0.5 * ROAR_SHAPE[2]
ROAR_SALT = 0x0E3BE2
CATCH_S = 1.2                   # s after ember is chosen: the fire catches, as a roar does
_PUSH_ON = ROAR_ON ** (2.0 / 3.0)


@functools.lru_cache(maxsize=32)
def roar_start(n):
    """When roar number n begins, in show time: a pure function of n, the same on every
    machine (kept only so that it is not looked for again every frame)."""
    due = n * ROAR_SLOT + ROAR_JITTER * hashf(n, ROAR_SALT)
    step, most = ROAR_SEEK
    before, k = breath(due), 1
    while k * step <= most:
        t = due + k * step
        now = breath(t)
        if before < _PUSH_ON <= now:
            lo, hi = t - step, t
            for _ in range(10):
                mid = 0.5 * (lo + hi)
                if breath(mid) < _PUSH_ON:
                    lo = mid
                else:
                    hi = mid
            return hi
        before, k = now, k + 1
    return due + most


def roar_shape(tau):
    """0..1 over a roar's life, `tau` s after it began: eases up, holds, eases away."""
    rise, hold, fall = ROAR_SHAPE
    if tau <= 0.0 or tau >= ROAR_LONG:
        return 0.0
    if tau < rise:
        p = tau / rise
        return p * p * (3.0 - 2.0 * p)
    tau -= rise + hold
    if tau <= 0.0:
        return 1.0
    p = tau / fall
    return 1.0 - p * p * (3.0 - 2.0 * p)


def roar_at(t, delay=0.0):
    """0..1: the roar where it arrives `delay` s after the air comes in."""
    u = t - delay
    return roar_shape(u - roar_start(math.floor(u / ROAR_SLOT)))


def _area(tau):
    """The integral of roar_shape from its start to `tau`."""
    rise, hold, fall = ROAR_SHAPE
    if tau <= 0.0:
        return 0.0
    if tau < rise:
        p = tau / rise
        return rise * p * p * p * (1.0 - 0.5 * p)
    if tau < rise + hold:
        return 0.5 * rise + tau - rise
    if tau < ROAR_LONG:
        q = (tau - rise - hold) / fall
        return 0.5 * rise + hold + fall * (q - q * q * q * (1.0 - 0.5 * q))
    return ROAR_AREA


def roar_area(t, delay=0.0):
    """The integral of roar_at over all the show so far: every slot before has had its one
    roar, whole, so this is closed form too. What makes the licks race in a roar without
    a jump."""
    u = t - delay
    n = math.floor(u / ROAR_SLOT)
    return ROAR_AREA * n + _area(u - roar_start(n))


def catch_at(t, chosen, delay=0.0):
    """0..1: the fire catching CATCH_S after the show time ember was chosen at (None: not known).
    Several times, the last chosen last, are a fire chosen again while it still burned
    (chosen_again): the strongest of their catches."""
    if chosen is None:
        return 0.0
    if type(chosen) is tuple:
        best = 0.0
        for at in reversed(chosen):         # once one is at its height, none chosen before it is stronger
            tau = t - delay - at - CATCH_S
            r = roar_shape(tau)
            if r > best:
                best = r
            if tau >= ROAR_SHAPE[0]:
                break
        return best
    return roar_shape(t - delay - chosen - CATCH_S)


def catching(t, chosen):
    """True from when ember was chosen until its catch, and what the catch threw, are over
    (at any of several times: catch_at)."""
    if chosen is None:
        return False
    if type(chosen) is tuple:
        return any(at < t < at + CATCH_S + ROAR_LONG + 2.5 for at in chosen)
    return chosen < t < chosen + CATCH_S + ROAR_LONG + 2.5


def chosen_again(chosen, t):
    """The times a fire catches by, once it is chosen again at show time t while it still
    burns: those of `chosen` whose catch has begun and is not over, then t. So a catch that
    burns is never cut short, one that had not begun is put off to this one (chosen again
    and again, the fire catches CATCH_S after the last time), and the fire catches again as
    one made new would. One time alone is that time, as for a fire chosen once."""
    burning = tuple(at for at in (chosen if type(chosen) is tuple else (chosen,))
                    if at + CATCH_S <= t and catching(t, at))
    return burning + (t,) if burning else t


# -- how the fire moves (themes/ember/kept.py's numbers, where they fit) --------------------------------

# the licks: (cycles up a column, cycles a second, weight). The finer, the faster they climb.
LICKS = ((1.43, 0.34, 0.54), (2.48, 0.62, 0.31), (4.75, 1.35, 0.15))
ROAR_PACE = 0.85                 # the licks climb this much faster at the height of a roar
LICK_REACH = 0.19               # of a column: how far a crest lifts the edge
LICK_GLOW = 0.11                # heat a crest adds where it passes
ROAR_LICK = 0.6                 # and how much more in a roar
TIP = 0.58                      # the edge at rest: 0 the foot of a column, 1 its top
TIP_BREATH, TIP_STOKE, TIP_ROAR = 0.18, 0.3, 0.72
TIP_DANCE = ((0.17, 0.11), (0.43, 0.065), (0.87, 0.035))      # (a second, height): the edge's own dance
SWAY = ((0.14, 0.44), (0.33, 0.22))       # (a second, share of a fan's half width): the flame leans
POINT, HOLLOW = 0.19, 0.11      # the edge lower at a fan's side than under the tongue, the body cooler there
SOFT, SOFT_TOP = 0.12, 0.8      # the edge's softness, and how much softer at the top
CORE = (0.47, 0.22)             # heat in the body: at the top, and how much more at the foot
CORE_DISC, CORE_BACK = 0.115, 0.055   # more on the blades, less on a QX's far ring
BANK = (0.105, 0.22)             # heat above the edge: at the top, and how much more at the foot
ROAR_HEAT = 0.05                # heat a roar adds to the body (its lift is the edge's)
STOKE_LIFT = 0.18               # heat a knob turned hard adds (this PC)
LEAP_SLOT = 1.6                 # s: at most one leap in each, in each column
LEAP_RATE = 0.16                # leaps a second in a column at rest (x (1 + 2 b))
LEAP_TO = (0.88, 1.12)          # how high: into the top fan, or past it
LEAP_SHAPE = (0.22, 1.1, 1.6)   # s up, s in all, how it falls back

# sparks: from the foot of a column up into its top fan, slowing and cooling
SPARK_SLOT = 0.2                # s: at most one launch (and the one behind it) in each, in each column
SPARK_RATE = 0.3                # launches a second in a column at rest (x (1 + 1.5 b))
ROAR_SPARKS = 2.2               # launches a second more at the height of a roar
SPARK_PAIR = 0.35               # share with a second one just behind
SPARK_V = (0.95, 1.58)           # columns a second at launch
SPARK_DRAG = 0.63               # s
SPARK_LIFE = (1.15, 1.80)       # s
SPARK_FROM = (0.12, 0.24)       # where in a column it is born
SPARK_SIZE = 0.05               # of a column (sigma)
SPARK_BODY, SPARK_GAIN, SPARK_OCCLUDE = 1.25, 1.45, 0.85

# the coal bed: lumps of coal with a darker crust between them
CRUST = (0.16, 0.13, 0.08)      # (heat, what the drifting glow adds, what a breath adds), between two coals
HEART = (0.68, 0.24, 0.24)      # ... at a coal's heart
DISC = (0.55, 0.29, 0.24)       # ... on the blades
DEEP = 0.05                     # a QX's far ring lies deeper in the bed
OWN = 0.13                      # each coal's own slow breath
GLOW = ((1.1, 0.5, 1 / 5.2, 0.3), (1.9, -0.9, 1 / 3.3, 0.2))     # (per 600 mm front to back, top to bottom, a second, weight)
GLOW_PACE = (0.8, 1.5)          # it drifts this much faster at a full breath, and in a roar
BED_MPS = 0.35                  # m/s: a breath crossing the fire from where the air comes in
ROAR_MPS = 1.2                  # m/s: a roar blowing through
CATCH = ((0.0, 1.0), (0.45, 0.72), (1.0, 0.47), (1.7, 0.25))    # a coal flares at once and cools slowly: (s ago, weight)
SHIMMER, SHIMMER_HZ, SHIMMER_FROM = 0.034, (2.4, 5.4), 0.03
COAL_ROAR = 0.22
POP_SLOT, POP_RATE, POP_T = 0.25, 0.79, 1.03      # coal pops: s a slot, a second over the bed, s each
CRACKLE_SLOT, CRACKLE_RATE = 0.2, 0.5           # bursts of glints: a second when calm (x (1 + 2 b + 6 R))
CRACKLE_FLICK = (0.079, 0.25)                    # s: a glint's rise and length
CRACKLE_HEAT = 1.2

# the flue: two arms of flame drawn round into it
FLUE_DRAFT = 0.24                # turns for each turn of the fans' draft
FLUE_BREATH, FLUE_ROAR = 0.91, 1.65   # rad a second more at a full breath, and at the height of a roar
ARM_RISE = 0.8                  # rad: an arm comes up over this and cools away behind it
FLUE_RINGS = ((0.24, 0.65, 0.0), (0.14, 0.54, 0.45), (0.37, 0.35, -0.9), (0.27, 0.27, -0.5))   # (between, arm, trail)

# the chimney: fans lying flat at the top of a case
CHIMNEY = (0.10, 0.23)          # banked heat, and what its slow shimmer adds
CHIMNEY_BREATH, CHIMNEY_ROAR, CHIMNEY_CAP = 0.10, 0.42, 0.74
EMBER_SLOT, EMBER_RATE = 1.0, 0.45      # embers drawn up and out across it: s a slot, a second
EMBER_LIFE = (1.6, 2.8)         # s
EMBER_MPS = (0.16, 0.26)        # m/s toward the back
EMBER_SIZE = 44.0               # mm (sigma)

# the cooler: the heart, and the rim of its window
HEART_HEAT = (0.80, 0.14, 0.40)     # at rest, what a full breath adds, what the height of a roar adds (to gold at most)
HEART_KNEE = 0.85                   # above this the heart's heat eases toward gold (1.0) and never passes it:
                                    # past gold is white-hot, a spark's colour, and only a spark going by makes it
RIM = (0.77, 0.22)                  # the window's rim: at its foot, at its top
RIM_LICK, RIM_BREATH, RIM_ROAR = 0.09, 0.12, 0.30

# the graphics card: three coals in a row and two logos (cardlights.PARTS); s after the air
# comes in that a breath reaches each, from the front fan to the back one
CARD_LAG = (1.15, 0.75, 0.35, 0.75, 0.75)
CARD_COAL = (0.52, 0.73, 0.57)  # each coal's heat at rest: the middle one burns hottest
CARD_POP_SLOT, CARD_POP_RATE = 0.5, 0.12
CARD_ROAR_POPS = 5.0            # and this many times as often at the height of a roar
# a pop on the card throws a spark up through the case: s after the pop that it passes the
# cooler (a glint on the heart), and that it reaches the chimney (an ember carried out)
RISE = (0.28, 0.62)
RISE_GLINT = (0.12, 0.5, 0.5)   # the glint on the heart: s up, s in all, how far toward white-hot


# -- where a light is, and what part of the fire that makes it -----------------------------

def _mean(points):
    n = len(points)
    return tuple(sum(p[k] for p in points) / n for k in range(3))


def _spread(points, centre):
    return [sum((p[k] - centre[k]) ** 2 for p in points) / len(points) for k in range(3)]


def _salt(name):
    return zlib.crc32(str(name).encode('utf-8')) & 0x7FFFFFFF


class _Device:
    """One device of a machine, as the fire sees it."""
    __slots__ = ('name', 'kind', 'first', 'count', 'lights', 'centre', 'flat', 'axis', 'radius', 'role',
                 'column', 'salt')

    def __init__(self, name, kind, first, lights):
        self.name, self.kind, self.first, self.count, self.lights = name, kind, first, len(lights), lights
        self.salt = _salt(name)
        placed = [light.at for light in lights if light.at is not None]
        self.centre = self.flat = self.axis = None
        self.radius, self.role, self.column = 0.0, None, None
        if len(placed) == len(lights) and placed:
            self.centre = _mean(placed)
            spread = _spread(placed, self.centre)
            self.flat = spread[1] < 0.1 * max(spread[0], spread[2], 1e-9)         # lies flat: its lights all at one height
            self.axis = 0 if spread[0] >= spread[2] else 2                  # its horizontal way across
            self.radius = max(math.dist(p, self.centre) for p in placed) or 1.0


class Look:
    """Ember on a mapped machine (rig.py's contract)."""

    def __init__(self, lights):
        self.lights = tuple(lights)
        self.devices, by_name = [], {}
        for i, light in enumerate(self.lights):
            if light.device not in by_name:
                by_name[light.device] = []
            by_name[light.device].append(i)
        for name, indices in by_name.items():
            if indices != list(range(indices[0], indices[0] + len(indices))):
                raise ValueError(f"the lights of {name} are not one after another")
            device = _Device(name, self.lights[indices[0]].kind, indices[0], [self.lights[i] for i in indices])
            self.devices.append(device)
            by_name[name] = device
        self.by_name = by_name
        self.salt = sum(device.salt for device in self.devices) & 0x7FFFFFFF    # this machine's own chance
        self.card = next((d for d in self.devices if d.kind == 'aorus'), None)
        placed = [device for device in self.devices if device.centre is not None]
        ys = [light.at[1] for device in placed for light in device.lights]
        xs = [light.at[0] for device in placed for light in device.lights]
        self.low, self.high = (min(ys), max(ys)) if ys else (0.0, 500.0)
        self.front, self.back = (max(xs), min(xs)) if xs else (200.0, -200.0)
        self._roles(placed)
        self._rows()

    # -- what part each device plays ------------------------------------------------------
    def _roles(self, placed):
        height = max(1.0, self.high - self.low)
        length = max(1.0, self.front - self.back)
        upright = [d for d in placed if d.kind in FAN_KINDS and not d.flat]
        stacks = []                                         # fans over one another: columns of flame
        for d in sorted(upright, key=lambda d: -d.centre[1]):
            for stack in stacks:
                c = stack[0].centre
                if abs(c[0] - d.centre[0]) < 30.0 and abs(c[2] - d.centre[2]) < 30.0:
                    stack.append(d)
                    break
            else:
                stacks.append([d])
        self.columns = []
        for stack in stacks:
            if len(stack) >= 2:
                self.columns.append(stack)
                continue
            d = stack[0]
            if d.centre[1] < self.low + 0.3 * height:
                d.role = 'bed'
            elif d.centre[0] < self.back + 0.12 * length:
                d.role = 'flue'
            else:
                self.columns.append(stack)                  # a fan alone in the middle: a short flame
        for d in placed:
            if d.kind in FAN_KINDS and d.flat:
                d.role = 'chimney' if d.centre[1] > self.low + 0.5 * height else 'bed'
            elif d.kind == 'titan':
                d.role = 'heart'
            elif d.kind == 'cap':
                d.role = 'rim'
        for k, stack in enumerate(self.columns):
            for d in stack:
                d.role, d.column = 'column', k
        for d in self.devices:
            if d.role is None:
                d.role = ('card' if d.kind == 'aorus' else 'loose' if d.kind in (*FAN_KINDS, 'titan', 'cap')
                          else 'glow')

    # -- every light's numbers that do not change ------------------------------------------
    def _rows(self):
        front, back = self.front, self.back
        self.rows = {}
        self.column_info = []
        for k, stack in enumerate(self.columns):
            ys = [light.at[1] for d in stack for light in d.lights]
            foot, top = min(ys), max(ys)
            salt = sum(d.salt for d in stack) & 0x7FFFFFFF
            dance = TWO_PI * hashf(salt, 1)
            x = sum(d.centre[0] for d in stack) / len(stack)
            self.column_info.append({'foot': foot, 'top': top, 'salt': salt, 'dance': dance,
                                     'lag': max(0.0, (front - x) / 1000.0 / BED_MPS),
                                     'roar': max(0.0, (front - x) / 1000.0 / ROAR_MPS),
                                     'names': {d.name for d in stack}, 'spots': []})
        bed = []
        for d in self.devices:
            if d.role == 'column':
                self.rows[d.name] = self._column_rows(d)
            elif d.role == 'bed':
                rows = self._bed_rows(d)
                self.rows[d.name] = rows
                bed += [(d.name, j) for j in range(len(rows['rows']))]
            elif d.role == 'flue':
                self.rows[d.name] = self._flue_rows(d)
            elif d.role == 'chimney':
                self.rows[d.name] = self._chimney_rows(d)
            elif d.role == 'heart':
                self.rows[d.name] = self._heart_rows(d)
            elif d.role == 'rim':
                self.rows[d.name] = self._rim_rows(d)
            elif d.role == 'loose':
                self.rows[d.name] = self._loose_rows(d)
        self.bed = tuple(bed)                               # every coal light, for the pops and the crackle
        # each column's lights by height, for the sparks: (h, device, j, body)
        for info, stack in zip(self.column_info, self.columns):
            spots = sorted((row[0], d.name, j, row[10]) for d in stack for j, row in enumerate(self.rows[d.name]))
            info['spots'] = spots
            info['heights'] = [s[0] for s in spots]
        chim = [d for d in self.devices if d.role == 'chimney']
        if chim:
            xs = [light.at[0] for d in chim for light in d.lights]
            zs = [light.at[2] for d in chim for light in d.lights]
            self.chimney_span = (max(xs), min(xs), min(zs), max(zs))
        else:
            self.chimney_span = None

    def _lag(self, x):
        return max(0.0, (self.front - x) / 1000.0 / BED_MPS), max(0.0, (self.front - x) / 1000.0 / ROAR_MPS)

    def _column_rows(self, d):
        info = self.column_info[d.column]
        foot, top = info['foot'], info['top']
        span = max(1.0, top - foot)
        rows = []
        outer = max(1.0, d.radius)
        for light in d.lights:
            h = (light.at[1] - foot) / span                 # 0 the foot of the column, 1 its top
            u = 1.0 - h
            s = (light.at[d.axis] - d.centre[d.axis]) / outer
            if d.axis == 2:
                s = -s
            back = light.face < 0
            inner = math.dist(light.at, d.centre) < 0.6 * outer
            phases = tuple(-TWO_PI * k * h + 1.2 * s * (j + 1) - (0.5 if back else 0.0)
                           for j, (k, _, _) in enumerate(LICKS))
            core = CORE[0] + CORE[1] * u + (CORE_DISC if inner else 0.0) - (CORE_BACK if back else 0.0)
            bank = BANK[0] + BANK[1] * u ** 1.5
            rows.append((h, s, 1 if back else 0, *phases, core - bank, bank,
                         1.0 / (SOFT * (1.0 + SOFT_TOP * h)), 0.05 + 0.12 * u, SPARK_BODY if inner else 1.0))
        return tuple(rows)

    def _rings(self, d):
        """The device's rings: [(ring number, its lights' indices in d.lights)]."""
        rings = {}
        for j, light in enumerate(d.lights):
            rings.setdefault(light.ring, []).append(j)
        return sorted(rings.items())

    def _angle(self, d, light):
        """Where a light is round its device, in radians clockwise from up, seen from the
        side its plane is seen from (a ring lying flat: from above, with the front up)."""
        dx = [light.at[k] - d.centre[k] for k in range(3)]
        if d.flat:
            return math.atan2(dx[2], dx[0])
        return math.atan2(dx[d.axis] * (1 if d.axis == 0 else -1), dx[1])

    def _bed_rows(self, d):
        rows = [None] * d.count
        lags, lags_at, lumps, lumps_at = [], {}, [], {}
        outer = max(1.0, d.radius)
        for r, members in self._rings(d):
            ring = [d.lights[j] for j in members]
            radius = sum(math.dist(l.at, d.centre) for l in ring) / len(ring)
            is_outer = radius > 0.6 * outer
            back = ring[0].face < 0
            pieces = (3 + (hashf(d.salt, r) < 0.5)) if is_outer else 2 if len(ring) >= 6 else 1
            turn = TWO_PI * hashf(d.salt, 10 + r)
            hearts = [turn + TWO_PI * (j + 0.5 * (hashf(d.salt, 20 + 7 * r + j) - 0.5)) / pieces for j in range(pieces)]
            widths = [(0.19 + 0.095 * hashf(d.salt, 40 + 7 * r + j)) * TWO_PI / pieces for j in range(pieces)]
            for j, light in zip(members, ring):
                a = self._angle(d, light)
                w, heart = max((math.exp(-(((a - c + math.pi) % TWO_PI) - math.pi) ** 2 / (2.0 * wd * wd)), n)
                               for n, (c, wd) in enumerate(zip(hearts, widths)))
                if is_outer:
                    heat, glow, gain = (c + (hh - c) * w for c, hh in zip(CRUST, HEART))
                    own, shimmer = OWN * w, SHIMMER * w
                else:
                    heat, glow, gain = DISC[0] + 0.06 * w, DISC[1], DISC[2]
                    own, shimmer = 0.5 * OWN, 0.6 * SHIMMER
                lag, roar = self._lag(light.at[0])
                x = (self.front - light.at[0]) / 600.0
                y = (self.high - light.at[1]) / 600.0
                late = 0.5 if back else 0.0
                p1, p2 = (TWO_PI * (kx * x + ky * y) + late for kx, ky, _, _ in GLOW)
                key = d.salt * 31 + r * 7 + heart
                if key not in lumps_at:
                    lumps_at[key] = len(lumps)
                    lumps.append((TWO_PI * (0.07 + 0.15 * hashf(key, 1)), TWO_PI * hashf(key, 2)))
                lag = round(lag * 10.0) / 10.0
                if lag not in lags_at:
                    lags_at[lag] = len(lags)
                    lags.append(lag)
                f0, f1 = SHIMMER_HZ
                rows[j] = (heat - (DEEP if back else 0.0), glow, p1, p2, lumps_at[key], own, lags_at[lag], gain, shimmer,
                           TWO_PI * (f0 + (f1 - f0) * hashf(d.salt * 64 + j, 3)), TWO_PI * hashf(d.salt * 64 + j, 4), roar)
        return {'rows': tuple(rows), 'lags': tuple(lags), 'lumps': tuple(lumps)}

    def _flue_rows(self, d):
        rings = self._rings(d)
        lag, roar = self._lag(d.centre[0])
        rows = [None] * d.count
        outer = max(1.0, d.radius)
        for r, members in rings:
            ring = [d.lights[j] for j in members]
            radius = sum(math.dist(l.at, d.centre) for l in ring) / len(ring)
            is_outer = radius > 0.6 * outer
            back = ring[0].face < 0
            which = (0 if not back else 1) if is_outer else (2 if not back else 3)
            heat, gain, trail = FLUE_RINGS[which]
            for j, light in zip(members, ring):
                rows[j] = (self._angle(d, light) + trail, heat, gain, len(ring) > 4)
        return {'rows': tuple(rows), 'lag': lag, 'roar': roar, 'salt': d.salt}

    def _chimney_rows(self, d):
        rows = []
        for light in d.lights:
            lag, roar = self._lag(light.at[0])
            rows.append((light.at[0], light.at[2], round(lag * 10.0) / 10.0, roar, TWO_PI * hashf(d.salt, light.index + 5)))
        return tuple(rows)

    def _heart_rows(self, d):
        rows = []
        lag, roar = self._lag(d.centre[0])
        outer = max(1.0, d.radius)
        for light in d.lights:
            side = (light.at[0] - d.centre[0]) / outer      # toward the front: the side the glass shows best
            up = (light.at[1] - d.centre[1]) / outer
            rows.append((side, up, math.atan2(side, up)))
        return {'rows': tuple(rows), 'lag': round(lag * 10.0) / 10.0, 'roar': roar}

    def _rim_rows(self, d):
        rows = []
        lag, roar = self._lag(d.centre[0])
        outer = max(1.0, d.radius)
        for light in d.lights:
            up = (light.at[1] - d.centre[1]) / outer
            side = (light.at[0] - d.centre[0]) / outer
            rows.append((up, side))
        return {'rows': tuple(rows), 'lag': round(lag * 10.0) / 10.0, 'roar': roar}

    def _loose_rows(self, d):
        """A fan with no place yet: a short flame of its own, as if it were screwed on upright."""
        rows = []
        for light in d.lights:
            count = sum(1 for l in d.lights if l.ring == light.ring)
            a = TWO_PI * light.index / max(1, count)
            rows.append((0.5 - 0.5 * math.cos(a), math.sin(a)))
        return tuple(rows)

    # -- the frame ------------------------------------------------------------------------
    def frame(self, t, devices=None, chosen=None):
        """The colours at show time `t` for the lights of `devices` (None: all), in the
        order of the lights, 0 to 255 (a colour sparks have driven past 255 is scaled down
        whole, keeping its hue, as the engine does). `chosen`: the show time ember was chosen
        at, when the caller knows it, so that the fire catches then on every machine at once."""
        out = self.paint(Moment(t, chosen), devices)
        for i, (r, g, b) in enumerate(out):
            most = r if r > g else g
            if b > most:
                most = b
            if most > 255.0:
                k = 255.0 / most
                out[i] = (min(255.0, r * k), min(255.0, g * k), min(255.0, b * k))
        return out

    def paint(self, m, devices=None):
        out = []
        for d in self.devices:
            if devices is not None and d.name not in devices:
                continue
            role = d.role
            if role == 'column':
                out += self._column(d, m)
            elif role == 'bed':
                out += self._bed(d, m)
            elif role == 'flue':
                out += self._flue(d, m)
            elif role == 'chimney':
                out += self._chimney(d, m)
            elif role == 'heart':
                out += self._heart(d, m)
            elif role == 'rim':
                out += self._rim(d, m)
            elif role == 'card':
                out += self._card(d, m)
            elif role == 'loose':
                out += self._loose(d, m)
            else:
                out += self._glow(d, m)
        return out

    # the columns of flame --------------------------------------------------------------
    def _lanes(self, k, m):
        """Column k's flame this frame: (edge for its front rings, for its far rings),
        its lean, the breath it holds, and its sparks [(h, env, colour, h a frame before)]."""
        got = m.columns.get(k)
        if got is not None:
            return got
        info = self.column_info[k]
        t = m.t
        b = bellows(t - info['lag'])
        dance = info['dance']
        d = m.dance
        (_, t0), (_, t1), (_, t2) = TIP_DANCE
        (_, s0), (_, s1) = SWAY
        rest = TIP + TIP_STOKE * m.stoke + TIP_BREATH * b
        leap = _leap(info['salt'], t, b, m.pokes.get(k))
        edges = []
        for lane, late in ((0, 0.0), (1, -0.4)):
            q = dance + late
            edge = rest + t0 * math.sin(d[0] + q)
            if leap:
                w, top = leap
                if top > edge:
                    edge += w * (top - edge)
            edges.append(edge + t1 * math.sin(d[1] + 1.7 * q) + t2 * math.sin(d[2] + 2.9 * q))
        lean = s0 * math.sin(d[3] + 1.3 * dance) + s1 * math.sin(d[4] + 2.3 * dance)
        R = max(roar_at(t, info['roar']), m.catch_at(info['roar']))
        got = m.columns[k] = (edges, lean, b, R, _sparks(info['salt'], t, m, info['roar']) + m.extra_sparks.get(k, []))
        return got

    def _column(self, d, m):
        edges, lean, breath_, R, sparks = self._lanes(d.column, m)
        lean *= 1.0 - 0.7 * R                               # a roar stands the flame up: the whole column burns
        (_, _, a0), (_, _, a1), (_, _, a2) = LICKS
        w0, w1, w2 = m.licks
        lift = TIP_ROAR * R
        tip0, tip1 = edges[0] + lift, edges[1] + lift
        reach, glow = LICK_REACH, LICK_GLOW * (1.0 + ROAR_LICK * R)
        add = STOKE_LIFT * m.stoke + ROAR_HEAT * R
        sin, heat_, top_ = math.sin, _HEAT, _TOP
        out = []
        for h, s, back, p0, p1, p2, span, bank, sharp, swell, _ in self.rows[d.name]:
            n = a0 * sin(p0 + w0) + a1 * sin(p1 + w1) + a2 * sin(p2 + w2)
            # A sheet of flame folds in the draught. Two hot edges climb
            # through a fan, separate, meet and fall away in the smoke.
            x = s - lean - 0.42 * sin(w0 - 9.1 * h + back * 0.8)
            fold = abs(x) - (0.27 + 0.20 * sin(w1 - 14.0 * h + lean))
            seam = 1.0 / (1.0 + 13.0 * fold * fold)
            q = ((tip1 if back else tip0) - POINT * x * x + reach * n - h) * sharp
            burning = 0.5 + 0.5 * q / (1.0 + abs(q))
            heat = (bank + (span - HOLLOW * x * x + 0.29 * seam) * burning
                    + swell * breath_ + glow * n + 0.085 * seam)
            if add > 0.0:
                y = heat + add
                heat = y if y <= ROAR_CAP else heat if heat > ROAR_CAP else ROAR_CAP
            i = int(heat * STEPS)
            out.append(heat_[0 if i < 0 else top_ if i > top_ else i])
        if sparks:
            self._spark_paint(d, out, sparks, m)
        return out

    def _spark_paint(self, d, out, sparks, m):
        """Sparks on one device of a column: each a fleck following the fold,
        drawn along the path it covered in the last frame (so a fast one is a streak, not
        a jump from light to light), its whole light kept, and softer at the fan's sides."""
        info = self.column_info[d.column]
        name = d.name
        heights, spots = info['heights'], info['spots']
        exp = math.exp
        s2 = 2.0 * SPARK_SIZE * SPARK_SIZE
        reach = 3.2 * SPARK_SIZE
        rows = self.rows[name]
        root = math.sqrt(TWO_PI) * SPARK_SIZE
        for hs, env, c, before in sparks:
            # Follow the moving air sideways as well as up. A spark
            # grazes one rim more strongly than the other.
            lane = 0.65 * math.sin(m.licks[0] - 9.1 * hs)
            path = hs - before
            lo, hi = bisect_left(heights, before - reach), bisect_right(heights, hs + reach)
            norm = root / (root + path)
            for k in range(lo, hi):
                h, dev, j, body = spots[k]
                if dev != name:
                    continue
                if h > hs:
                    dh = h - hs
                elif h < before:
                    dh = before - h
                else:
                    dh = 0.0
                side = rows[j][1] - lane
                w = env * exp(-dh * dh / s2) * body * norm * (0.18 + 0.82 * exp(-1.9 * side * side))
                if w < 0.02:
                    continue
                r, g, b = out[j]
                keep = 1.0 - SPARK_OCCLUDE * (w if w < 1.0 else 1.0)
                ar, ag, ab = c[0] * w * SPARK_GAIN, c[1] * w * SPARK_GAIN, c[2] * w * SPARK_GAIN
                most = ar if ar > ag else ag
                if ab > most:
                    most = ab
                if most > 255.0:
                    ar, ag, ab = ar * 255.0 / most, ag * 255.0 / most, ab * 255.0 / most
                out[j] = (r * keep + ar, g * keep + ag, b * keep + ab)

    # the coal bed -----------------------------------------------------------------------
    def _bed(self, d, m):
        t, sin = m.t, math.sin
        g1, g2 = m.glow
        a1, a2 = GLOW[0][3], GLOW[1][3]
        info = self.rows[d.name]
        resp = m.response
        held = [resp(lag) for lag in info['lags']]          # the breath each place holds, this frame
        breathe = [sin(rate * t + phase) for rate, phase in info['lumps']]     # each lump's own slow breath
        R_at = m.roar_delayed
        heat_, top_ = _HEAT, _TOP
        out = []
        roaring = m.roaring
        for heat, glow, p1, p2, lump, own, place, gain, shimmer, s_rate, s_phase, roar in info['rows']:
            g = 0.5 + a1 * sin(p1 - g1) + a2 * sin(p2 - g2)
            e = held[place]
            h = heat + glow * g * g + own * breathe[lump] + gain * e
            if e > SHIMMER_FROM:
                h += shimmer * e * sin(s_rate * t + s_phase)
            if roaring:
                y = h + COAL_ROAR * R_at(roar)
                h = y if y <= ROAR_CAP else h if h > ROAR_CAP else ROAR_CAP
            i = int(h * STEPS)
            out.append(heat_[0 if i < 0 else top_ if i > top_ else i])
        for j, w, hot in m.coal_flares(self, d.name):
            out[j] = toward(out[j], hot, w)
        return out

    # the flue ---------------------------------------------------------------------------
    def _flue(self, d, m):
        info = self.rows[d.name]
        lag, roar = info['lag'], info['roar']
        t = m.t
        b = bellows(t - lag)
        Rf = max(roar_at(t, roar), m.catch_at(roar))
        spin = (TWO_PI * FLUE_DRAFT * m.whirl_at(t) + FLUE_BREATH * drive(t - lag)
                + FLUE_ROAR * roar_area(t, roar) + m.flue_push + TWO_PI * hashf(info['salt'], 9)) % TWO_PI
        rise = ARM_RISE
        up, down = math.pi / rise, math.pi / (math.pi - rise)
        head = spin + rise
        lift = 0.12 * b + 0.25 * Rf
        cos, pi = math.cos, math.pi
        out = []
        sin_fold = math.sin(m.glow[0])
        for angle, heat, gain, sharp in info['rows']:
            # A broken curl, one side fuller, its inner light lagging.
            behind = (head - angle + 0.24 * sin_fold * cos(angle)) % pi
            if not sharp:
                arm = 0.5 + 0.5 * cos(2.0 * (behind - rise))
            elif behind < rise:
                arm = 0.5 - 0.5 * cos(up * behind)
            else:
                arm = 0.5 + 0.5 * cos(down * (behind - rise))
                arm *= arm
            out.append(colour(heat + gain * arm * (0.85 + 0.15 * cos(angle - spin)) + lift))
        return out

    # the chimney ------------------------------------------------------------------------
    def _chimney(self, d, m):
        t, sin = m.t, math.sin
        resp = m.response
        embers = m.embers(self)
        base, wave = CHIMNEY
        out = []
        for x, z, lag, roar, ph in self.rows[d.name]:
            shimmer = 0.5 + 0.5 * sin(TWO_PI * (x / 260.0 + t / 6.1) + ph * 0.3) * sin(TWO_PI * (z / 190.0 - t / 9.7) + 1.3)
            # The last place a hot fold shows, on the top row, under ash.
            curl = 0.5 + 0.5 * sin(x / 63.0 + m.glow[0] - 0.6 * sin(z / 37.0 + m.glow[1]))
            h = base + wave * shimmer + CHIMNEY_BREATH * resp(lag) + 0.27 * curl ** 5
            R = max(roar_at(t, roar), m.catch_at(roar)) if m.roaring else 0.0
            if R > 0.0:
                y = h + CHIMNEY_ROAR * R
                h = y if y <= CHIMNEY_CAP else h if h > CHIMNEY_CAP else CHIMNEY_CAP
            c = colour(h)
            for ex, ez, env, ec in embers:
                dd = (x - ex) * (x - ex) + (z - ez) * (z - ez)
                if dd < 9.0 * EMBER_SIZE * EMBER_SIZE:
                    w = env * math.exp(-dd / (2.0 * EMBER_SIZE * EMBER_SIZE))
                    if w > 0.02:
                        c = toward(c, ec, w)
            out.append(c)
        return out

    # the cooler: its ring the heart, its cap the window's rim ---------------------------
    def _heart(self, d, m):
        info = self.rows[d.name]
        t = m.t
        e = m.response(info['lag'])
        R = max(roar_at(t, info['roar']), m.catch_at(info['roar']))
        w0, w1, _ = m.licks
        rest, breath_, roar = HEART_HEAT
        base = min(0.97, rest + breath_ * e + roar * R)     # gold at the most: white-hot only where a spark goes by
        glint = 0.0
        if self.card is not None:
            rise, length, most = RISE_GLINT
            for _, at in _card_pops(self.card.salt, t, RISE[0] + length):
                glint = max(glint, most * flash(t - at - RISE[0], rise, length))
        sin, tanh, knee = math.sin, math.tanh, HEART_KNEE
        room = 1.0 - knee
        out = []
        for side, up, a in info['rows']:
            flick = 0.05 * sin(w0 + 1.3 * a) + 0.035 * sin(w1 - 2.1 * a)
            h = base + 0.06 * side - 0.05 * up + flick
            if h > knee:                                    # eases toward gold and stops there
                h = knee + room * tanh((h - knee) / room)
            out.append(colour(min(1.2, h + glint * (0.7 + 0.3 * side))))
        return out

    def _rim(self, d, m):
        info = self.rows[d.name]
        t = m.t
        e = m.response(info['lag'])
        R = max(roar_at(t, info['roar']), m.catch_at(info['roar']))
        w0, w1, w2 = m.licks
        foot, top = RIM
        sin = math.sin
        out = []
        knot = _logo_call(t - info['roar'] - roar_start(math.floor((t + LOGO_CALL) / ROAR_SLOT)))
        if m.chosen is not None:
            knot = max(knot, m.catch_at(info['roar']))
        for up, side in info['rows']:
            v = 0.5 - 0.5 * up                              # 1 at the window's foot, 0 at its top
            lick = sin(w0 - TWO_PI * 0.9 * (1.0 - v)) * 0.6 + sin(w1 - TWO_PI * 1.7 * (1.0 - v) + 2.0 * side) * 0.4
            h = top + (foot - top) * v + RIM_LICK * lick * (0.4 + 0.6 * v) + RIM_BREATH * e + RIM_ROAR * R
            # A pair of points lift round the glass, then draw together
            # as the flock on the other side of it gathers for the burst.
            wave = 0.5 + 0.5 * sin(w0 - 3.8 * up + 0.65 * side)
            out.append(colour(min(1.0, h + 0.21 * wave ** 4 + 0.22 * knot * (1.0 - v))))
        return out

    # the graphics card: three coals in a row and two logos ------------------------------
    def _card(self, d, m):
        t, sin = m.t, math.sin
        out = []
        g1, g2 = m.glow
        for j in range(d.count):
            part = j if d.count == 5 else min(4, j)
            lag = CARD_LAG[part]
            e = m.response(round(lag * 10.0) / 10.0)
            R = max(roar_at(t, lag * BED_MPS / ROAR_MPS), m.catch_at(lag * BED_MPS / ROAR_MPS)) if m.roaring else 0.0
            key = d.salt * 8 + j
            r1, r2 = TWO_PI / (4.5 + 9.5 * hashf(key, 1)), TWO_PI / (4.5 + 9.5 * hashf(key, 2))
            q1, q2 = TWO_PI * hashf(key, 3), TWO_PI * hashf(key, 4)
            if part < 3:                                    # a coal: each its own heat and its own slow breath
                h = (CARD_COAL[part] + 0.12 * sin(r1 * t + q1) + 0.07 * sin(r2 * t + q2) + 0.04 * sin(g1 + 2.1 * part)
                     + 0.22 * e)
                if R > 0.0:
                    y = h + 0.26 * R
                    h = y if y <= ROAR_CAP else h if h > ROAR_CAP else ROAR_CAP
                c = colour(h)
                flare = _card_pop(d.salt, part, t)
                if flare > 0.0:
                    c = toward(c, spark_color(1.12), flare)
            elif part == 3:                                 # the logo on its top edge, and the clear fin by it
                c = colour(min(ROAR_CAP, 0.60 + 0.04 * sin(r1 * t + q1) + 0.16 * e + 0.2 * R))
            else:                                           # the logo on its back
                c = colour(0.30 + 0.04 * sin(r1 * t + q1) + 0.10 * e + 0.12 * R)
            out.append(c)
        return out

    # what has no place ------------------------------------------------------------------
    def _loose(self, d, m):
        b, R = bellows(m.t), roar_at(m.t)
        edge = TIP + TIP_BREATH * b + TIP_ROAR * R
        out = []
        for h, _ in self.rows[d.name]:
            q = (edge - h) / SOFT
            heat = 0.2 + 0.45 * (0.5 + 0.5 * q / (1.0 + abs(q))) + 0.1 * b
            out.append(colour(min(ROAR_CAP, heat)))
        return out

    def _glow(self, d, m):
        c = colour(0.40 + 0.18 * bellows(m.t) + 0.2 * roar_at(m.t))
        return [c] * d.count


# -- what a frame shares --------------------------------------------------------------------

class Moment:
    """What every light of a frame reads, worked out once a frame (and once for each call
    of Look.frame: nothing of it is kept between frames). The knobs are this PC's only:
    `stoke` (0..1, a knob turned hard), `whirl` (turns of the fans' draft: the right
    knob's; None: the fans at half, as on a machine without knobs), `pokes` ({column:
    (s since a knob was pressed)}), `flue_push` (rad the knobs have pushed the flue round)
    `extra_sparks` ({column: [(h, env, colour, h a frame before)]}, sparks a knob threw) and `extra_flares`
    ({device: [(light, weight, colour)]}, glints a press of a knob made in the coals)."""

    def __init__(self, t, chosen=None, stoke=0.0, whirl=None, pokes=None, flue_push=0.0, extra_sparks=None,
                 extra_flares=None):
        self.t, self.chosen = t, chosen
        self.stoke, self.whirl, self.flue_push = stoke, whirl, flue_push
        self.pokes = pokes or {}
        self.extra_sparks = extra_sparks or {}
        self.extra_flares = extra_flares or {}
        self.b = bellows(t)
        n = math.floor(t / ROAR_SLOT)
        start = roar_start(n)
        self.roaring = start - 1.0 < t < start + ROAR_LONG + 2.5 or catching(t, chosen)
        self.R = max(roar_shape(t - start), catch_at(t, chosen))
        T = t + ROAR_PACE * roar_area(t)
        self.licks = tuple(TWO_PI * f * T for _, f, _ in LICKS)
        self.dance = tuple(TWO_PI * f * t for f, _ in TIP_DANCE + SWAY)
        pace = t + GLOW_PACE[0] * (drive(t) - BREATH_MEAN * t) + GLOW_PACE[1] * roar_area(t)
        self.glow = tuple(TWO_PI * f * pace for _, _, f, _ in GLOW)
        self.columns = {}
        self._resp = {}
        self._flares = None
        self._embers = None

    def whirl_at(self, t):
        return 0.5 * t if self.whirl is None else self.whirl

    def catch_at(self, delay=0.0):
        return catch_at(self.t, self.chosen, delay)

    def roar_delayed(self, delay):
        return max(roar_at(self.t, delay), catch_at(self.t, self.chosen, delay))

    def response(self, lag):
        """The breath as the coals `lag` s from where the air comes in hold it: caught at
        once and let go slowly (CATCH: a few looks back, each worth less)."""
        got = self._resp.get(lag)
        if got is None:
            t = self.t - lag
            got = 0.0
            for ago, weight in CATCH:
                v = bellows(t - ago) * weight
                if v > got:
                    got = v
            self._resp[lag] = got
        return got

    def coal_flares(self, look, name):
        """The pops and the crackle on the coal bed this frame, for one device: [(light in
        the device, weight, colour)]."""
        if self._flares is None:
            self._flares = _flares(look, self)
            for device, flares in self.extra_flares.items():
                self._flares.setdefault(device, []).extend(flares)
        return self._flares.get(name, ())

    def embers(self, look):
        if self._embers is None:
            self._embers = _embers(look, self)
        return self._embers


def _leap(salt, t, b, poked):
    """(weight, height) of the leap a column makes now, or None."""
    rise, length, power = LEAP_SHAPE
    best = None
    if poked is not None and poked < length:
        best = (flash(poked, rise, length, power), LEAP_TO[1])
    slot = math.floor(t / LEAP_SLOT)
    for n in (slot - 1, slot):
        got = _leap_slot(n, salt)
        if got is None:
            continue
        at, top = got
        age = t - at
        if 0.0 < age < length:
            w = flash(age, rise, length, power)
            if best is None or w * top > best[0] * best[1]:
                best = (w, top)
    return best


@functools.lru_cache(maxsize=64)
def _leap_slot(n, salt):
    """The leap a column makes in slot n, if it makes one: (when, how high)."""
    start = n * LEAP_SLOT
    if hashf(n, salt) >= LEAP_RATE * LEAP_SLOT * (1.0 + 2.0 * bellows(start)):
        return None
    return (start + hashf(n, salt + 1) * (LEAP_SLOT - LEAP_SHAPE[1] + 0.4),
            LEAP_TO[0] + (LEAP_TO[1] - LEAP_TO[0]) * hashf(n, salt + 2))


SPARK_BLUR = 0.0105             # s: a spark is drawn along the path it covers in this long (a frame at 95 a second)


def _spark_at(age, life, v, h0):
    """(h, env, colour, h a frame before) of a spark `age` s after its launch, or None
    once it has died."""
    if age <= 0.0 or age >= life:
        return None
    p = age / life
    h = h0 + v * SPARK_DRAG * (1.0 - math.exp(-age / SPARK_DRAG))
    back = max(0.0, age - SPARK_BLUR)
    before = h0 + v * SPARK_DRAG * (1.0 - math.exp(-back / SPARK_DRAG))
    env = smoothstep(age / 0.06) * (1.0 - max(0.0, (p - 0.6) / 0.4)) ** 1.5
    return (h, env, spark_color(1.2 - 0.8 * p), before)


@functools.lru_cache(maxsize=512)
def _spark_slot(n, salt, roar_delay, chosen):
    """The spark launched in slot n of a column, if one is: (when, speed, life, where it
    is born, and the one just behind it or None). A pure function of its arguments, kept
    only so that a slot is not asked again on each of the frames it lasts."""
    start = n * SPARK_SLOT
    rate = SPARK_RATE * (1.0 + 1.5 * bellows(start)) + ROAR_SPARKS * max(
        roar_at(start, roar_delay), catch_at(start, chosen, roar_delay))
    if hashf(n, salt + 11) >= rate * SPARK_SLOT:
        return None
    at = start + SPARK_SLOT * hashf(n, salt + 12)
    boost = 1.0 + 0.2 * roar_at(start, roar_delay)
    v = (SPARK_V[0] + (SPARK_V[1] - SPARK_V[0]) * hashf(n, salt + 13)) * boost
    life = SPARK_LIFE[0] + (SPARK_LIFE[1] - SPARK_LIFE[0]) * hashf(n, salt + 14)
    h0 = SPARK_FROM[0] + (SPARK_FROM[1] - SPARK_FROM[0]) * hashf(n, salt + 15)
    pair = 0.03 + 0.05 * hashf(n, salt + 17) if hashf(n, salt + 16) < SPARK_PAIR else None
    return at, v, life, h0, pair


def _sparks(salt, t, m, roar_delay):
    """A column's sparks now: launched in slots from the show time, more in a breath and
    a roar."""
    out = []
    slot = math.floor(t / SPARK_SLOT)
    for n in range(slot - int(SPARK_LIFE[1] / SPARK_SLOT) - 1, slot + 1):
        got = _spark_slot(n, salt, roar_delay, m.chosen)
        if got is None:
            continue
        at, v, life, h0, pair = got
        spark = _spark_at(t - at, life, v, h0)
        if spark is not None:
            out.append(spark)
        if pair is not None:
            spark = _spark_at(t - at - pair, life * 0.9, v * 0.85, h0)
            if spark is not None:
                out.append(spark)
    return out


def _flares(look, m):
    """{device: [(light, weight, colour)]}: the coal pops (a coal flaring toward white-hot,
    never white) and the crackle (quick glints on a coal and the ones beside it)."""
    bed = look.bed
    if not bed:
        return {}
    t, salt, out = m.t, look.salt, {}
    count = len(bed)
    slot = math.floor(t / POP_SLOT)
    for n in range(slot - int(POP_T / POP_SLOT) - 1, slot + 1):
        got = _pop_slot(n, salt, count)
        if got is not None:
            at, k = got
            age = t - at
            if 0.0 < age < POP_T:
                name, j = bed[k]
                out.setdefault(name, []).append((j, 0.85 * math.sin(math.pi * age / POP_T) ** 2, WHITE_HOT))
    slot = math.floor(t / CRACKLE_SLOT)
    hot = spark_color(CRACKLE_HEAT)
    rise, length = CRACKLE_FLICK
    for n in range(slot - 3, slot + 1):
        got = _crackle_slot(n, salt, count, m.chosen)
        if got is None:
            continue
        at, k, gaps = got
        name, j = bed[k]
        lights = look.by_name[name].count
        when = 0.0
        for g, gap in enumerate(gaps):
            w = flash(t - at - when, rise, length, window=0.0105)
            if w > 0.0:
                out.setdefault(name, []).append(((j + (g + 1) // 2 * (1 if g % 2 else -1)) % lights, 0.9 * w, hot))
            when += gap
    return out


@functools.lru_cache(maxsize=128)
def _pop_slot(n, salt, count):
    """A coal pop in slot n, if there is one: (when, which coal light of the bed)."""
    if hashf(n, salt + 21) >= POP_RATE * POP_SLOT:
        return None
    return (n + hashf(n, salt + 22)) * POP_SLOT, int(hashf(n, salt + 23) * count)


@functools.lru_cache(maxsize=128)
def _crackle_slot(n, salt, count, chosen):
    """A burst of crackle in slot n, if there is one: (when, which coal light, the gaps
    between its glints)."""
    start = n * CRACKLE_SLOT
    rate = CRACKLE_RATE * (1.0 + 2.0 * bellows(start) + 6.0 * max(roar_at(start, 0.3), catch_at(start, chosen, 0.3)))
    if hashf(n, salt + 31) >= rate * CRACKLE_SLOT:
        return None
    glints = 1 + int(3 * hashf(n, salt + 34))
    return (start + CRACKLE_SLOT * hashf(n, salt + 32), int(hashf(n, salt + 33) * count),
            tuple(0.03 + 0.09 * hashf(n * 4 + g, salt + 35) for g in range(glints)))


def _card_pops(salt, t, back):
    """The pops of the card's three coals in the last `back` s: [(part, the show time it
    popped)]. A pop throws a spark up through the case (RISE)."""
    out = []
    slot = math.floor(t / CARD_POP_SLOT)
    for n in range(slot - int(back / CARD_POP_SLOT) - 1, slot + 1):
        for part, at in _card_pop_slot(n, salt):
            if 0.0 < t - at < back:
                out.append((part, at))
    return out


@functools.lru_cache(maxsize=128)
def _card_pop_slot(n, salt):
    """The card's coals that pop in slot n: ((part, show time), ...); a roar shakes more loose."""
    rate = CARD_POP_RATE * (1.0 + CARD_ROAR_POPS * roar_at(n * CARD_POP_SLOT, 0.1)) * CARD_POP_SLOT
    return tuple((part, (n + hashf(n, salt + 44 + part)) * CARD_POP_SLOT) for part in range(3)
                 if hashf(n, salt + 41 + part) < rate)


def _card_pop(salt, part, t):
    """How much one of the card's coals flares now (a pop), 0..1."""
    best = 0.0
    for p, at in _card_pops(salt, t, POP_T):
        if p == part:
            best = max(best, 0.55 * math.sin(math.pi * (t - at) / POP_T) ** 2)
    return best


@functools.lru_cache(maxsize=64)
def _ember_slot(n, salt):
    """An ember carried out across the chimney from slot n, if there is one: (when, how
    long it lasts, its speed in mm a second, where across the chimney)."""
    rate = EMBER_RATE * (1.0 + 1.5 * bellows(n * EMBER_SLOT)) + 2.5 * roar_at(n * EMBER_SLOT)
    if hashf(n, salt + 51) >= rate * EMBER_SLOT:
        return None
    return ((n + hashf(n, salt + 52)) * EMBER_SLOT, EMBER_LIFE[0] + (EMBER_LIFE[1] - EMBER_LIFE[0]) * hashf(n, salt + 53),
            1000.0 * (EMBER_MPS[0] + (EMBER_MPS[1] - EMBER_MPS[0]) * hashf(n, salt + 54)), hashf(n, salt + 55))


def _embers(look, m):
    """Embers drawn up and out across the chimney toward the back: [(x, z, env, colour)]."""
    span = look.chimney_span
    if span is None:
        return []
    x0, x1, z0, z1 = span
    t, salt, out = m.t, look.salt, []
    slot = math.floor(t / EMBER_SLOT)
    for n in range(slot - int(EMBER_LIFE[1] / EMBER_SLOT) - 1, slot + 1):
        got = _ember_slot(n, salt)
        if got is None:
            continue
        at, life, speed, across = got
        age = t - at
        if not 0.0 < age < life:
            continue
        p = age / life
        x = x0 + 20.0 - speed * age
        z = z0 + (z1 - z0) * across + 18.0 * math.sin(3.1 * age + n)
        env = smoothstep(age / 0.25) * (1.0 - smoothstep((p - 0.55) / 0.45)) * (0.75 + 0.25 * math.sin(17.0 * age + n))
        out.append((x, z, 0.85 * env, spark_color(1.05 - 0.5 * p)))
    if look.card is not None:                               # the sparks the card's coals threw, arriving
        life = EMBER_LIFE[0]
        for part, at in _card_pops(look.card.salt, t, RISE[1] + life):
            age = t - at - RISE[1]
            if not 0.0 < age < life:
                continue
            p = age / life
            k = int(at * 100.0) & 0x7FFFFFFF
            x = x0 - (x0 - x1) * (0.72 - 0.22 * part) - 1000.0 * EMBER_MPS[0] * age
            z = z0 + (z1 - z0) * (0.3 + 0.4 * hashf(k, 56)) + 14.0 * math.sin(3.7 * age + part)
            env = smoothstep(age / 0.12) * (1.0 - smoothstep((p - 0.45) / 0.55))
            out.append((x, z, 0.9 * env, spark_color(1.15 - 0.6 * p)))
    return out


# -- this PC ----------------------------------------------------------------------------------
# This PC is not mapped the way a slave is (docs/THEMES.md): its themes paint on linkmap.py's
# sketch, and the 3D page stands the same fans from a layout of its own. Its fans are set
# here in the case's millimetres the way the page sets them (case-fans.js, setCaseFanPose and
# ledPositions): each fan's middle and its turn as the page's saved layout holds them
# (fan-layout.json in the state folder, which the owner sets on the page), a light on its ring
# at (r sin a, r cos a, 0) in the fan's own frame (a clockwise from the fan's up, seen from its
# lit face, linkmap's angle, the engine's ring datum), turned as three.js turns the fan. The
# Scene reads the saved layout itself, so the fire stands each fan where the page stands it;
# POSES stands in for that layout when there is none. Sizes: the QX and the front LX are
# 140s, the floor's LX-R 120s (case-fans.js mounts).
LAYOUT_FILE = 'fan-layout.json'     # in the state folder (fan_map.py, the page's layout)
LAYOUT_MM, LAYOUT_ORIGIN = 65.0, (0.0, 260.0, 0.0)  # case-fans.js MM_PER_LAYOUT_UNIT, CASE_LAYOUT_ORIGIN
# {channel: (its middle in case millimetres, its turn in degrees about x, y, z as three.js
# turns it, 'XYZ')}: each fan's middle from the build (looks.FAN_MM) and its turn on the stage
POSES = {ch: (FAN_MM[ch], turn) for ch, turn in (
    (1, (0.0, 90.0, 0.0)), (14, (0.0, 90.0, 0.0)), (16, (0.0, 90.0, 0.0)), (17, (0.0, 90.0, 0.0)),
    (2, (0.0, 0.0, 0.0)), (4, (0.0, 0.0, 0.0)), (6, (0.0, 0.0, 0.0)),
    (13, (0.0, 0.0, 0.0)), (15, (0.0, 0.0, 0.0)), (18, (0.0, 0.0, 0.0)),
    (3, (-90.0, 0.0, 0.0)), (5, (-90.0, 0.0, 0.0)))}
_SMALL = {3, 5}                 # the floor's two LX-R 120s; every other fan here is a 140


def _turned(turn):
    """The rotation three.js makes of an Euler turn in degrees, order 'XYZ' (Rx Ry Rz)."""
    a, b, c = (math.radians(v) for v in turn)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    return ((cb * cc, -cb * sc, sb),
            (ca * sc + sa * sb * cc, ca * cc - sa * sb * sc, -sa * cb),
            (sa * sc - ca * sb * cc, sa * cc + ca * sb * sc, ca * cb))


def saved_poses(path=None):
    """This PC's fans as the page's saved layout stands them, in POSES' form, or None when
    there is no saved layout or it is not whole (then POSES stands)."""
    if path is None:
        from ...engine.state import STATE_DIR
        path = STATE_DIR / LAYOUT_FILE
    try:
        held = json.loads(Path(path).read_text(encoding='utf-8'))
        if held['version'] != 2:
            return None
        out = {}
        for ch in POSES:
            fan = held['fans'][f'fan-{ch}']
            numbers = (*fan['position'], *fan['rotation'])
            if len(numbers) != 6 or not all(type(v) in (int, float) and math.isfinite(v) and abs(v) <= 10000 for v in numbers):
                return None
            out[ch] = (tuple(v * LAYOUT_MM + o for v, o in zip(fan['position'], LAYOUT_ORIGIN)),
                       tuple(float(v) for v in fan['rotation']))
        return out
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _this_pc(poses=None):
    """This PC's lights in strand order, placed by `poses` (POSES' form; None: POSES)."""
    from ...map.linkmap import FANS, LEDS
    poses = POSES if poses is None else poses
    turns = {ch: _turned(turn) for ch, (_, turn) in poses.items()}
    out = []
    for led in LEDS:
        ch = led.ch
        kind = FANS[ch][1]
        x0, y0, z0 = poses[ch][0]
        scale = 1.0 if ch in _SMALL else 7.0 / 6.0
        r = ((55.4 if kind == 'lx' else 54.0) if led.outer else 18.3) * scale
        u, v = r * math.sin(led.angle), r * math.cos(led.angle)     # in the fan's own frame: right, up
        (m00, m01, _), (m10, m11, _), (m20, m21, _) = turns[ch]
        at = (x0 + m00 * u + m01 * v, y0 + m10 * u + m11 * v, z0 + m20 * u + m21 * v)
        if kind == 'qx':
            ring = 0 if led.idx < 12 else 1 if led.idx < 24 else 2 if led.idx < 30 else 3
            first = (0, 12, 24, 30)[ring]
            face = -1 if ring in (1, 3) else 1
        else:
            ring = 0 if led.idx < 12 else 1
            first, face = (0, 12)[ring], 1
        out.append(Light(f'fan-{ch}', kind, ring, led.idx - first, tuple(round(v, 3) for v in at), face))
    return tuple(out)


# What the next two give is made of the twelve fans' stage (linkmap.py), when it is first asked for:
# a Scene asks, a Look never does. So a machine that loads this file for its Look alone (a slave, a
# PC whose hubs are lit by its own map) builds nothing of those fans and never loads linkmap.py.

@functools.lru_cache(maxsize=None)
def this_pc():
    """This PC's lights where POSES stands its fans, in strand order: this_pc()[i] is the light
    frame.buf[i] holds."""
    return _this_pc()


@functools.lru_cache(maxsize=None)
def desk_roar():
    """{a place on the desk: s after a roar comes in at this PC's front that it reaches it}:
    through the case to the nearest fan, then across the desk, at ROAR_MPS."""
    front = max(light.at[0] for light in this_pc())
    return {place: min((front - FAN_MM[ch][0]) / 1000.0 / ROAR_MPS + travel(ch, place) / ROAR_MPS for ch in FAN_MM)
            for place in PLACES}


def __getattr__(name):
    """THIS_PC and DESK_ROAR, the names this file gives this_pc() and desk_roar() by: each made
    when it is first asked for."""
    if name == 'THIS_PC':
        return this_pc()
    if name == 'DESK_ROAR':
        return desk_roar()
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


DESK_LAG = 0.45                 # s: the desk is lit by the fire, which takes this long to swell with a breath
ROAR_DESK = 0.8                 # what a roar adds to the breath on the mouse, the stand and the rings
# The four Corsair logos (the keyboard's in the middle of its bar, the mouse's under the palm,
# the pad's on its hub, the stand's on its post) are one voice of the fire: the same heat on
# all four at the same instant, wherever they are, and always a step ahead of the fire. The
# breath and the roar are curves of the show time, so what the fire does next is known, and
# the logos show it first. Between breaths they rest as one orange coal. A breath takes them
# toward gold LOGO_LEAD s before it reaches a flame. Before a roar, while no fan has moved
# yet, they climb together to white-hot over LOGO_CALL s, and are there as the roar begins;
# they hold it until the roar has left the desk's last light, and cool with it. They have no
# clock and no chance of their own: bellows and roar_start, read ahead, are all they go by.
LOGO_LEAD = 0.6                 # s the logos are ahead of the fire's breath
LOGO_REST = 0.54                # their heat between breaths
LOGO_AIR = 0.50                 # what a full breath adds: to gold
LOGO_HOT = 1.3                  # their heat in a roar: white-hot
LOGO_CALL = 2.4                 # s before a roar begins that they start to climb
LOGO_HOLD = ROAR_SHAPE[0] + ROAR_SHAPE[1] + 1.5     # s after it begins that they stay there: the roar's own rise and
                                                    # hold, and its way to the desk's last light (the pad's edge, DESK_ROAR)
# Each logo's brightness, for evening them out: by how bright, never by when. On the 3D page
# the four are drawn within about a sixth of each other at rest and white-hot, so all stand
# at 1; how the real four compare has not been looked at.
LOGO_LEVEL = {'kb': 1.0, 'mouse': 1.0, 'pad': 1.0, 'stand': 1.0}


def _logo_call(tau):
    """0..1: the logos' part in a roar, `tau` s after it began (before it, tau is less
    than 0): they climb ahead of it, stay while it blows and fall as it falls."""
    if tau <= -LOGO_CALL:
        return 0.0
    if tau < 0.0:
        p = 1.0 + tau / LOGO_CALL
        return p * p * (3.0 - 2.0 * p)
    tau -= LOGO_HOLD
    if tau <= 0.0:
        return 1.0
    fall = ROAR_SHAPE[2]
    if tau >= fall:
        return 0.0
    p = tau / fall
    return 1.0 - p * p * (3.0 - 2.0 * p)


def logo_heat(t, chosen=None):
    """The heat the four logos share at show time t (`chosen`: the show time ember was
    chosen at, so they catch with the fire). A curve of the show time and nothing else."""
    u = t + LOGO_LEAD
    b = 0.0
    for ago, weight in CATCH:               # as a coal holds a breath: caught at once, let go slowly
        v = bellows(u - ago) * weight
        if v > b:
            b = v
    r = _logo_call(t - roar_start(math.floor((t + LOGO_CALL) / ROAR_SLOT)))
    if chosen is not None:
        c = (max(_logo_call(t - at - CATCH_S) for at in chosen) if type(chosen) is tuple
             else _logo_call(t - chosen - CATCH_S))
        if c > r:
            r = c
    heat = LOGO_REST + LOGO_AIR * b
    return heat + (LOGO_HOT - heat) * r if heat < LOGO_HOT else LOGO_HOT


# the knobs (this PC only)
FLUE_STOKE = 6.0                # rad a second more the flue turns for a knob turned hard
STOKE_SPARKS = 5.0              # sparks a second a knob turned hard throws up the columns
POKE_SPARKS = (2, 3)            # sparks a press throws up its column, POKE_GAP s apart
POKE_GAP = 0.05
RING_STOKE = 0.35               # heat a dial ring gains at full stir
RING_SPARK_RATE, RING_SPARK_T = 8.0, 0.3
RING_POP_REACH = 0.18           # s: a press's flash reaching the far side of its ring

# escaping embers (this PC): a spark high in the side column drawn into the flue, once round
# it, and out onto the mouse pad's corner by the case; now and then on under the mouse
ESCAPE_SLOT, ESCAPE_JITTER = 27.5, 12.5     # s: one in each slot, so 15 to 40 s apart
ESCAPE_ROAR = (2, 3)            # and this many more in each roar
ESCAPE_RISE = 0.62              # s: up the side column
ESCAPE_DRAW = 0.18              # s: out of the column
ESCAPE_WHIP = 0.4               # s: once round the flue
ESCAPE_FLY = travel(1, 'pad-right') / 2.0   # s from the flue to the pad's corner, at 2 m/s
ESCAPE_ROLL = 0.2               # s on, under the mouse
ESCAPE_MOUSE = 0.3              # share that roll under it
ESCAPE_SALT = 0xE5CA

# One air pocket at most per slot. Its position in key widths is known to the
# wall even with the keyboard unplugged. The log catches at age "flight".
LIFT_SLOT = 1.72


@functools.lru_cache(maxsize=16)
def _lift(n):
    from .. import kb_looks as kb
    at = LIFT_SLOT * (n + 0.84 * hashf(n, 501))
    if hashf(n, 502) > 0.73 + 0.27 * bellows(at):
        return None
    x = 1.0 + (kb.W - 2.0) * hashf(n, 503)
    return (at, x, kb.H * (0.48 + 0.43 * hashf(n, 504)), x + 2.6 * (hashf(n, 505) - 0.5),
            1.25 + 0.53 * hashf(n, 506), 0.63 + 0.34 * hashf(n, 507))


def escapes(t):
    """The embers that escape by the flue around show time t: [(number, the show time it
    left the coals)], those that may still be on their way."""
    out = []
    slot = math.floor(t / ESCAPE_SLOT)
    for n in (slot - 1, slot):
        at = _escape_slot(n)
        if -0.01 < t - at < ESCAPE_SPAN:
            out.append((2 * n, at))
    r = math.floor(t / ROAR_SLOT)
    for n in (r - 1, r):
        for k, at in _roar_escapes(n):
            if -0.01 < t - at < ESCAPE_SPAN:
                out.append((k, at))
    return out


ESCAPE_SPAN = ESCAPE_RISE + ESCAPE_DRAW + ESCAPE_WHIP + ESCAPE_FLY + ESCAPE_ROLL + 1.0


@functools.lru_cache(maxsize=16)
def _escape_slot(n):
    return n * ESCAPE_SLOT + ESCAPE_JITTER * hashf(n, ESCAPE_SALT)


@functools.lru_cache(maxsize=16)
def _roar_escapes(n):
    """The embers roar number n throws into the flue: ((number, show time), ...)."""
    start = roar_start(n)
    count = ESCAPE_ROAR[0] + int((ESCAPE_ROAR[1] - ESCAPE_ROAR[0] + 1) * hashf(n, ESCAPE_SALT + 1))
    return tuple((2 * (n * 8 + j) + 1, start + 0.3 + (ROAR_LONG - 1.0) * (j + 0.6 * hashf(n * 8 + j, ESCAPE_SALT + 2)) / count)
                 for j in range(count))


class Scene:
    """Ember on this PC: the engine's scene (engine.run, anims.SCENES). Its fans are the
    fire of every machine (Look over THIS_PC, on the show time, frame.show), with what only
    this PC has: the knobs, and the embers that escape by its flue onto the desk. The desk
    lights take their moments from the same show time."""

    palette = staticmethod(EMBER_PALETTE)                   # keep the deck's wash
    RAM = ((0xFF, 0x28, 0x00), (0xFF, 0x8C, 0x00))          # the memory as it stands in ember: flame and amber (ram.py)
    ROAR_CAP = ROAR_CAP
    bellows = staticmethod(bellows)

    def __init__(self, layout=None):
        """`layout`: the page's saved layout to stand the fans by (a path; None: the one in
        the state folder)."""
        from .. import kb_looks
        from ...devices import lt100, mm700, nightsword, st100
        from ..anims import DECK_KEYS, KeyPainter
        from ..looks import RING_ANGLE
        self._kb = kb_looks
        self._towers = lt100
        self._mouse_leds = (nightsword.FRONT, nightsword.SCROLL, nightsword.LOGO, nightsword.REAR)
        self._pad_leds = (mm700.EDGE, mm700.RIGHT, mm700.LOGO)
        # the stand's band: (light, where the heat wave reaches it, its two slow clocks), and its logo
        self._band = tuple((led, TWO_PI * abs(st100.ANGLE[led] - 0.5) + (0.5 if st100.ANGLE[led] < 0.5 else 0.0),
                            TWO_PI * (0.07 + 0.15 * hashf(led, 61)), TWO_PI * hashf(led, 62),
                            TWO_PI * (0.25 + 0.25 * hashf(led, 63)), TWO_PI * hashf(led, 64), 2.3 * k)
                           for k, led in enumerate(st100.BAND))
        self._band_leds = tuple(st100.BAND)
        self._stand_logo = st100.LOGO
        self._kb_logo = kb_looks.LOGO
        self._logo_kept = None      # (show time, chosen, the logos' colour): kept so the four hooks of a frame work it out once
        self._ring_angle = RING_ANGLE
        self._deck_keys = DECK_KEYS
        self.desk_roar = desk_roar()    # when a roar reaches each place on the desk
        self.look = self._look(layout)
        names = self.look.by_name
        self.columns = (names['fan-14'].column, names['fan-15'].column)    # the left knob's column, the right's
        self.flue = [(j, row[0]) for j, row in enumerate(self.look.rows['fan-1']['rows']) if row[3]]
        self.flue_first = names['fan-1'].first
        self.bed_names = [d.name for d in self.look.devices if d.role == 'bed']
        # Keys across and down the bed, with each coal's phase and speed.
        self._keys = tuple((slot, x, y / kb_looks.H, hashf(slot, 401) * TWO_PI,
                            0.47 + hashf(slot, 402) * 0.65)
                           for slot, x, y in kb_looks.KEYS)
        self.chosen = None          # the show time ember was chosen at: its first frame (several: chosen_again)
        self.again = False          # chosen again since its last frame
        self.presses = [None, None]     # each knob's last press: the show time of it
        self.seen = [None, None]
        self.flue_push = 0.0        # rad the knobs have pushed the flue round
        self.thrown = []            # sparks a turn of a knob threw: (show time, column, number)
        self.thrown_n = 0
        self.ring_sparks = []       # [show time, ring, light]
        self.moment = None
        self.escaping = ()          # the embers escaping by the flue this frame (escapes)
        self.key_painter = KeyPainter()

    @staticmethod
    def _look(layout):
        """The fire over this PC's fans where the page's saved layout stands them, or where
        POSES does when there is no saved layout or the fire cannot stand on it (the knobs
        need a front and a side column, the flue and coals)."""
        poses = saved_poses(layout)
        if poses is not None:
            try:
                look = Look(_this_pc(poses))
                front, side = look.by_name['fan-14'].column, look.by_name['fan-15'].column
                if (front is not None and side is not None and front != side and look.by_name['fan-1'].role == 'flue'
                        and any(d.role == 'bed' for d in look.devices)):
                    return look
            except Exception:           # whatever a layout does to it, the fire stands on POSES
                pass
        return Look(this_pc())

    def roar_at(self, t, delay=0.0):
        """On the desk: the roar, and the fire catching, where it arrives `delay` s on."""
        r = roar_at(t, delay)
        c = catch_at(t, self.chosen, delay)
        return r if r > c else c

    # -- the fans ---------------------------------------------------------------------------
    def chosen_again(self):
        """engine.run: ember was chosen again while this fire still faded out under another
        theme, and it is this scene that comes back (engine.Switch.still). It catches again,
        CATCH_S after its next frame, as a fire made new would and as every other machine's
        does (theirs are told the time by the beat); a catch that still burns burns on."""
        self.again = True

    def render(self, frame, t, dt):
        show = frame.show
        chosen = self.chosen
        if chosen is None:
            self.chosen = show
        elif self.again:
            self.chosen = chosen_again(chosen, show)
        elif type(chosen) is tuple and not catching(show, chosen[0]):
            self.chosen = chosen[1:] if len(chosen) > 2 else chosen[1]      # its oldest catch is over: let go of it
        self.again = False
        m = self.moment = self._moment(frame, show, dt)
        self.escaping = escapes(show)
        frame.buf[:] = self.look.paint(m)
        if self.escaping:
            self._escapes(frame.buf, m)

    def _moment(self, frame, show, dt):
        dials = getattr(frame, 'dials', ())
        if len(dials) < 2:                          # a tool without knobs: the fans at half
            return Moment(show, self.chosen)
        left, right = dials[0], dials[1]
        stoke = max(0.5 * left.stir, right.stir)
        spin = max(0.5 * left.stir * min(1.0, abs(left.spin)), right.stir * min(1.0, abs(right.spin)))
        if stoke > 0.0:
            self.flue_push = (self.flue_push + FLUE_STOKE * stoke * dt) % TWO_PI
        pokes, sparks, flares = {}, {}, {}
        for e, dial in enumerate((left, right)):
            pressed = dial.pressed
            if pressed is not None and (self.seen[e] is None or pressed < self.seen[e]):
                self.presses[e] = show - pressed
            self.seen[e] = pressed
            if self.presses[e] is None:
                continue
            age = show - self.presses[e]
            col = self.columns[e]
            if age < LEAP_SHAPE[1]:
                pokes[col] = age
            if age < 1.6:
                self._poke(e, age, sparks.setdefault(col, []), flares)
        if spin > 0.0 and dt > 0.0 and hashf(int(show * 1000.0), 0x5701) < STOKE_SPARKS * spin * dt:
            self.thrown_n += 1
            self.thrown.append((show, self.columns[self.thrown_n % 2], self.thrown_n))
        if self.thrown:
            keep = []
            for at, col, n in self.thrown:
                got = _spark_at(show - at, 0.9 + 0.4 * hashf(n, 2), 1.6 + 0.5 * hashf(n, 3), 0.15)
                if got is not None:
                    sparks.setdefault(col, []).append(got)
                    keep.append((at, col, n))
                elif show - at < 0.0:
                    keep.append((at, col, n))
            self.thrown = keep
        return Moment(show, self.chosen, stoke, right.whirl, pokes, self.flue_push, sparks, flares)

    def _poke(self, e, age, sparks, flares):
        """A press of knob e, `age` s ago: a few sparks up its column (the left knob's the
        front one, the right's the side one) and two bursts of glints in the coals."""
        key = int(self.presses[e] * 1000.0) & 0x7FFFFFFF
        count = POKE_SPARKS[0] + int((POKE_SPARKS[1] - POKE_SPARKS[0] + 1) * hashf(key, 1))
        for j in range(count):
            got = _spark_at(age - 0.04 - POKE_GAP * j, 0.85 + 0.4 * hashf(key, 10 + j), 1.7 + 0.5 * hashf(key, 20 + j),
                            0.14)
            if got is not None:
                sparks.append(got)
        hot = spark_color(CRACKLE_HEAT)
        rise, length = CRACKLE_FLICK
        for burst in range(2):
            name = self.bed_names[int(hashf(key, 30 + burst) * len(self.bed_names))]
            count = self.look.by_name[name].count
            j0 = int(hashf(key, 40 + burst) * count)
            for g in range(3):
                w = flash(age - 0.05 * burst - 0.06 * g, rise, length, window=0.0105)
                if w > 0.0:
                    flares.setdefault(name, []).append(((j0 + g) % count, 0.9 * w, hot))

    def _escapes(self, buf, m):
        """The embers escaping by the flue, while they are in the case: up the side
        column, out of it, and once round the flue."""
        t = m.t
        side = self.columns[1]
        rise_end = ESCAPE_RISE + ESCAPE_DRAW
        for n, at in self.escaping:
            age = t - at
            if age < rise_end:
                got = _spark_at(age, 4.0, 2.1, 0.12)
                if got is None:
                    continue
                h, env, c, before = got
                if age > ESCAPE_RISE:
                    env *= 1.0 - smoothstep((age - ESCAPE_RISE) / ESCAPE_DRAW)
                for d in self.look.columns[side]:
                    out = buf[d.first:d.first + d.count]
                    self.look._spark_paint(d, out, [(h, env, c, before)], m)
                    buf[d.first:d.first + d.count] = out
            elif age < rise_end + ESCAPE_WHIP:
                p = (age - rise_end) / ESCAPE_WHIP
                env = smoothstep(p / 0.25) * smoothstep((1.0 - p) / 0.25)
                head = 1.5 * math.pi + TWO_PI * p
                c = spark_color(1.15 - 0.4 * p)
                first = self.flue_first
                for j, angle in self.flue:
                    d = (angle - head + math.pi) % TWO_PI - math.pi
                    w = env * (math.exp(-d * d / (2 * 0.45 * 0.45)) + (0.6 * math.exp(d / 1.2) * smoothstep(-d / 0.42) if d < 0.0 else 0.0))
                    if w > 0.02:
                        buf[first + j] = toward(buf[first + j], c, min(0.9, w))

    # -- the desk: the hearth's apron -------------------------------------------------------
    def _now(self, frame):
        m = self.moment
        if m is None or m.t != frame.show:
            m = self.moment = Moment(frame.show, self.chosen)
            self.escaping = escapes(frame.show)
        return m

    def _logo(self, show, light):
        """The colour of a Corsair logo at this show time: the one all four share
        (logo_heat), at that logo's own level (LOGO_LEVEL)."""
        kept = self._logo_kept
        if kept is None or kept[0] != show or kept[1] != self.chosen:
            kept = self._logo_kept = (show, self.chosen, colour(logo_heat(show, self.chosen)))
        level = LOGO_LEVEL[light]
        r, g, b = kept[2]
        return kept[2] if level == 1.0 else (r * level, g * level, b * level)

    def render_kb(self, frame, t, dt):
        """Wide, broken seams between banks of char. Each key has a slow
        life of its own inside the seam. A pop can cross the back log."""
        m = self._now(frame)
        kb, row, s = self._kb, frame.kb, m.t
        g, f = m.glow
        lag = self.desk_roar['keys']
        air = [m.response(round(DESK_LAG + (kb.W - i) * kb.KEY_M / BED_MPS, 1))
               for i in range(int(kb.W) + 1)]
        roar = m.roar_delayed(lag)
        for slot, x, y, phase, speed in self._keys:
            # Two crossing fronts shear the bed. Only their nearest edges
            # burn pale, leaving the wide caps and space bar readable.
            grain = math.sin(phase + s * speed)
            u = 0.87 * x + 3.4 * y + 0.69 * math.sin(f * 0.42 + y * 9.0) + 0.32 * grain
            vein = 0.5 + 0.5 * math.sin(u + g * 0.38)
            pocket = 0.5 + 0.5 * math.sin(1.23 * x - 5.0 * y - f * 0.29)
            h = (0.176 + 0.26 * y + 0.082 * grain + 0.32 * vein ** 3
                 + 0.16 * pocket ** 4 + 0.17 * air[int(x)] + 0.19 * roar)
            row[slot] = colour(min(0.99, h))
        for slot, x in kb.BAR:
            seam = 0.5 + 0.5 * math.sin(x * 0.81 + 0.42 * g + 0.58 * math.sin(f * 0.37 + x))
            row[slot] = colour(0.28 + 0.48 * seam * seam + 0.19 * air[int(x)] + 0.14 * roar)
        for at, origin, y, end, flight, strength in _recent(_lift, s, LIFT_SLOT, 3.8):
            age = s - at
            kb.spot(row, origin, y, colour(1.12), 0.86 * flash(age, 0.28, 1.8), 1.0, 0.84, caps=True)
            p = (age - 0.22) / flight
            if 0.0 < p < 1.0:
                q = p * (1.6 - 0.6 * p)
                x = origin + (end - origin) * q + 0.53 * math.sin(7.0 * q) * math.sin(math.pi * q)
                env = smoothstep(6.0 * p) * smoothstep(4.0 * (1.0 - p))
                kb.spot(row, x, y + (kb.BAR_Y - y) * q, colour(1.27 - 0.36 * p),
                        strength * env, 0.62, 0.86, caps=True)
            kb.bar_spot(row, end, colour(1.09), strength * flash(age - flight, 0.37, 1.85), 0.78)
        row[self._kb_logo] = self._logo(s, 'kb')

    def render_towers(self, frame, t, dt):
        """The feet catch light from the desk. On the wall behind the screen
        a broad plume rises, bending and thinning. An ember that cleared the
        log is lost in the smoke high up. The two plumes share the draught."""
        m = self._now(frame)
        kit, s = self._towers, m.t
        lifts = _recent(_lift, s, LIFT_SLOT, 8.0)
        top = len(kit.STRIP) - 1
        for side in range(kit.TOWERS):
            start = side * kit.PER_TOWER
            delay = self.desk_roar['pad-right' if side == 0 else 'pad-edge']
            b = m.response(delay)
            roar = m.roar_delayed(delay)
            g, f = m.glow
            drift = 0.63 * g + side * 2.1 + 0.51 * math.sin(0.29 * f)
            # Right half of the keyboard feeds the first tower.
            plumes = []
            for at, _, _, end, flight, strength in lifts:
                if (end < self._kb.W * 0.5) != bool(side):
                    continue
                p = (s - at - flight - 0.45) / 4.9
                if 0.0 < p < 1.0:
                    plumes.append((1.18 * p - 0.05, strength * math.sin(math.pi * p) ** 2))
            foot = 0.42 + 0.08 * math.sin(drift) + 0.18 * b + 0.16 * roar
            frame.towers[start + kit.BASE] = colour(foot)
            for j, led in enumerate(kit.STRIP):
                h = j / top
                fold = 0.5 + 0.5 * math.sin(drift - 7.4 * h + 0.58 * math.sin(f * 0.48 - 10.0 * h))
                plume = 0.20 * fold * fold + 0.06 * math.sin(f * 0.37 - 12.0 * h + side)
                for centre, energy in plumes:
                    plume += 0.23 * energy * math.exp(-24.0 * (h - centre) ** 2)
                # Across the wall a roar takes longer to rise than in the glass.
                wind = m.response(round(delay + h * 2.8, 1))
                flare = m.roar_delayed(delay + 0.93 * h)
                heat = 0.48 - 0.39 * h + plume + 0.18 * wind + (0.12 + 0.13 * h) * flare
                frame.towers[start + led] = colour(min(0.92, heat))

    def render_mouse(self, frame, t, dt):
        """A coal cupped in the hand. The wheel is the open seam."""
        front, wheel, logo, rear = self._mouse_leds
        m = self._now(frame)
        s, ms = m.t, frame.mouse
        g, f = m.glow
        heat = m.response(DESK_LAG) + ROAR_DESK * m.roar_delayed(self.desk_roar['mouse'])
        ms[front] = colour(0.41 + 0.20 * heat + 0.10 * math.sin(g - 0.74))
        ms[wheel] = colour(0.74 + 0.15 * heat + 0.09 * math.sin(g) + 0.042 * math.sin(f))
        ms[logo] = self._logo(s, 'mouse')
        ms[rear] = colour(0.33 + 0.16 * heat + 0.10 * math.sin(g + 0.82))
        for at, life, _ in _recent(_mouse_spark_slot, s, 0.5, 1.4):
            for led, lag in ((wheel, 0.0), (front, 0.38)):
                ms[led] = toward(ms[led], colour(1.13), 0.63 * flash(s - at - life * lag, 0.23, life))
        for n, at in self.escaping:
            if hashf(n, ESCAPE_SALT + 7) < ESCAPE_MOUSE:
                ms[rear] = toward(ms[rear], colour(1.0), 0.65 * flash(s - at - ESCAPE_SPAN + 1.0, 0.19, 0.94))

    def _bank(self, s):
        """A split coal under the post. Two lit edges creep round the foot
        at different speeds. A glint breaks off the brighter one."""
        b = bellows(s - DESK_LAG) + ROAR_DESK * self.roar_at(s, self.desk_roar['stand'])
        drift = 0.54 * s + 0.56 * drive(s)
        for led, dp, r1, q1, r2, q2, k in self._band:
            gap = 0.50 + 0.34 * math.sin(r1 * s + q1) + 0.16 * math.sin(0.5 * r2 * s + q2)
            edge = 0.5 + 0.5 * math.cos(dp - drift + 0.33 * math.sin(k + 0.7 * s))
            yield colour(0.23 + 0.32 * gap * gap + 0.32 * edge ** 3 + 0.19 * b)

    def _hottest_coal(self, s):
        return max(enumerate(self._bank(s)), key=lambda pair: pair[1][1])[0]

    def render_stand(self, frame, t, dt):
        s, st, band = frame.show, frame.stand, self._band_leds
        for led, c in zip(band, self._bank(s)):
            st[led] = c
        st[self._stand_logo] = self._logo(s, 'stand')
        for (at,) in _recent(_stand_spark_slot, s, 0.6, 1.25):
            k = self._hottest_coal(at)
            for n in (-1, 0, 1):
                led = band[(k + n) % len(band)]
                w = flash(s - at - abs(n) * 0.16, 0.21, 1.05)
                st[led] = toward(st[led], colour(1.15), (0.82 if not n else 0.33) * w)

    def render_pad(self, frame, t, dt):
        """Most of the rim is one light. Let its reflected red linger,
        and keep the small disturbances on the short end by the mouse."""
        edge, right, logo = self._pad_leds
        m = self._now(frame)
        s, pad = m.t, frame.pad
        g, f = m.glow
        for led, place, base, lift in ((edge, 'pad-edge', 0.31, 0.13), (right, 'pad-right', 0.47, 0.19)):
            lag = self.desk_roar[place]
            echo = 0.046 * math.sin(0.39 * g - lag) + 0.032 * math.sin(0.23 * f - lag)
            pad[led] = colour(base + echo + lift * (m.response(lag) + m.roar_delayed(lag)))
        pad[logo] = self._logo(s, 'pad')
        for light, w, c in _pad_glows(s, right, self.escaping):
            pad[light] = toward(pad[light], c, 0.63 * w)

    def render_rings(self, frame, t, dt, dials):
        """Two pockets in the grate. Heat gathers at the lower lip.
        A turn draws it round under the finger. A press runs round both sides."""
        m = self._now(frame)
        s, rings = m.t, frame.rings
        b = bellows(s - DESK_LAG) + ROAR_DESK * self.roar_at(s, self.desk_roar['rings'])
        g, f = m.glow
        for e in range(2):
            dial = dials[e] if e < len(dials) else None
            seam = 0.5 + 0.5 * math.sin(g * 0.57 + 2.1 * (e + 1) + 0.48 * math.sin(f * 0.32))
            stir = dial.stir if dial else 0.0
            tongue = spark_color(1.05 + 0.2 * stir)
            ember = spark_color(0.7 + 0.2 * stir)
            pop = dial.pressed if dial and dial.pressed is not None and dial.pressed < POP_T else None
            for j, a in enumerate(self._ring_angle):
                low = 0.5 - 0.5 * math.cos(TWO_PI * a + 0.71 * math.sin(g + e * 2.6))
                heat = 0.28 + 0.34 * low + 0.23 * seam * seam + 0.14 * b + 0.05 * math.sin(2.1 * j + f)
                col = colour(min(1.0, heat) + RING_STOKE * stir)
                if dial is None:
                    rings[4 * e + j] = col
                    continue
                head, trail = dial.ride(a)
                if trail > 0.0:
                    col = toward(col, ember, 0.8 * trail)
                if head > 0.0:
                    col = toward(col, tongue, head)
                if pop is not None:
                    d = abs((a - dial.angle + 0.5) % 1.0 - 0.5)
                    age = pop - 2.0 * d * RING_POP_REACH
                    if age > 0.0:
                        w = 0.9 * min(1.0, age / 0.04) * (1.0 - pop / POP_T) ** 1.5
                        col = toward(col, spark_color(1.3 - 0.9 * pop / POP_T), w)
                rings[4 * e + j] = col
            if (dt > 0.0 and len(self.ring_sparks) < 4 and stir > 0.0
                    and hashf(int(s * 1000.0) * 2 + e, 0x7193) < RING_SPARK_RATE * stir * min(1.0, abs(dial.spin)) * dt):
                self.ring_sparks.append([s, e, int(4 * hashf(int(s * 1000.0), 0x7194 + e)) % 4])
        if self.ring_sparks:
            keep = []
            for at, e, j in self.ring_sparks:
                age = s - at
                if 0.0 <= age < RING_SPARK_T:
                    keep.append([at, e, j])
                    env = min(1.0, age / 0.03) * (1.0 - age / RING_SPARK_T) ** 2
                    rings[4 * e + j] = toward(rings[4 * e + j], spark_color(1.3 - age), 0.9 * env)
            self.ring_sparks = keep

    def render_deck(self, frame, t, dt):
        """Glow seen through six openings in the grate. The two bare keys
        under the dials share a wandering hot edge with their rings."""
        m = self._now(frame)
        g, f = m.glow
        heat = m.response(DESK_LAG) + 0.85 * m.roar_delayed(self.desk_roar['rings'])
        want = {}
        for key in self._deck_keys:
            x, y = key % 3, key // 6
            crest = 0.5 + 0.5 * math.sin(g * 0.57 + 2.1 * x - 1.3 * y + 0.48 * math.sin(f * 0.32))
            want[key] = colour(0.39 + 0.12 * y + 0.38 * crest ** 2 + 0.17 * heat)
        self.key_painter.show(frame, want, dt)

    def render_case(self, s):
        """A seam climbing the two sticks, a split log under the fans and
        the three coals the board breathes on its own. Full brightness."""
        m = self.moment if self.moment and self.moment.t == s else Moment(s, self.chosen)
        g, f = m.glow
        b = m.response(0.8)
        roar = m.roar_delayed(0.24)
        sticks = []
        for side in range(2):
            row = []
            for i in range(5):                      # top first
                fold = 0.5 + 0.5 * math.sin(g * 0.77 + i * 1.04 - 1.62 * side + 0.51 * math.sin(f * 0.34))
                h = 0.26 + 0.045 * i + 0.46 * fold ** 3 + 0.16 * b + 0.22 * roar
                row.append(colour(min(0.98, h)))
            sticks.append(row)
        strip = []
        for i in range(15):                         # first three repeat round the button
            crack = 0.5 + 0.5 * math.sin(1.07 * i + 0.31 * g + 0.79 * math.sin(f * 0.41 - i * 0.56))
            h = 0.29 + 0.38 * crack ** 3 + 0.14 * m.response(0.0) + 0.19 * m.R
            strip.append(colour(h))
        # The case clocks 64 positions. Only the first 15 show.
        return strip + [strip[-1]] * (64 - len(strip)), sticks, [colour(0.52), colour(0.70), colour(0.83)]


def _swell(tau, rise, length):
    if tau < rise:
        q = tau / rise
        return q * q * (3.0 - 2.0 * q)
    q = 1.0 - (tau - rise) / (length - rise)
    return q * q if q > 0.0 else 0.0


def _recent(slot_of, t, slot, back):
    """The moments of a schedule that began in the last `back` s: slot_of(n) gives slot
    n's moment (a tuple whose first part is its show time) or None."""
    out = []
    first = math.floor((t - back) / slot)
    for n in range(first, math.floor(t / slot) + 1):
        got = slot_of(n)
        if got is not None and 0.0 < t - got[0] < back:
            out.append(got)
    return out


# the desk's own moments, each from the show time: (show time, ...) for slot n, or None
@functools.lru_cache(maxsize=16)
def _mouse_pop_slot(n):             # the pad's right end warms on it (_pad_glows); the mouse's logo is the logos' voice
    return (n + hashf(n, 0x3102),) if hashf(n, 0x3101) < 0.12 else None


@functools.lru_cache(maxsize=16)
def _mouse_spark_slot(n):
    start = n * 0.5
    if hashf(n, 0x3201) >= 0.35 * (1.0 + 1.5 * bellows(start)) * 0.5:
        return None
    return start + 0.5 * hashf(n, 0x3202), 0.5 + 0.4 * hashf(n, 0x3203), hashf(n, 0x3204) < 0.5


@functools.lru_cache(maxsize=16)
def _stand_spark_slot(n):
    start = n * 0.6
    if hashf(n, 0x3401) >= 0.25 * (1.0 + 1.5 * bellows(start)) * 0.6:
        return None
    return (start + 0.6 * hashf(n, 0x3402),)          # it leaves the coal that is hottest then (Scene._hottest_coal)


@functools.lru_cache(maxsize=16)
def _corner_pop_slot(n):
    return (2.0 * (n + hashf(n, 0x3502)),) if hashf(n, 0x3501) < 0.1 else None


def _pad_glows(t, right, escaping):
    """The moments of the pad's right end now: [(light, weight, colour)]. Heat runs down
    it on the desk's pop clock, half the mouse's sparks warm it as they land, the corner
    pops now and then on its own, and an escaped ember lands on the corner."""
    out = []

    def glow(tau, light, rise, length, weight, c):
        if 0.0 < tau < length:
            out.append((light, weight * _swell(tau, rise, length), c))

    for (at,) in _recent(_mouse_pop_slot, t, 1.0, 1.6):
        glow(t - at - 0.45, right, 0.35, 1.10, 0.4, spark_color(1.0))
    for at, life, lands in _recent(_mouse_spark_slot, t, 0.5, 2.0):
        if lands:
            glow(t - at - 0.85 * life - 0.25, right, 0.25, 0.90, 0.45, spark_color(0.9))
    for (at,) in _recent(_corner_pop_slot, t, 2.0, 0.7):
        glow(t - at, right, 0.35, 0.70, 0.8, WHITE_HOT)
    land = ESCAPE_RISE + ESCAPE_DRAW + ESCAPE_WHIP + ESCAPE_FLY
    for _, at in escaping:
        glow(t - at - land, right, 0.14, 0.70, 0.85, spark_color(1.15))
    return out

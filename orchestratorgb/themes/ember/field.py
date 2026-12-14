"""The draught shared by Ember's lights and two quite different pictures.

Everything here is indexed by the show, in seconds. Lengths are room mm.
An ordinary breath belongs to a single fire. A gale is a rare coincidence
of the two fires, with two distinct points of origin in the room.
"""
import math
from functools import lru_cache

from .. import room
from ..looks import hashf

TAU = math.tau
ROAR_SLOT = 105.0
ROAR_SHAPE = (0.5, 1.2, 3.2)
ROAR_LONG = sum(ROAR_SHAPE)
ROAR_AREA = 0.5 * ROAR_SHAPE[0] + ROAR_SHAPE[1] + 0.5 * ROAR_SHAPE[2]
CATCH_S = 1.2
_PUSH_ON = 0.3 ** (2.0 / 3.0)
# Periods, relative strengths and initial phases. Ember's original 8½ and
# 5.3 second bellows on this case. Slower draw and longer billows opposite.
BELLOWS = ((8.5, 5.3, 0.60, 0.0, 1.0),
           (10.173, 6.379, 0.57, 2.33, -0.85),
           (12.853, 7.417, 0.62, -1.97, 2.85))   # coals left on the desk
BED_SPEED = 350.0
CASE_SPEED = 1200.0
AIR_SPEED = 820.0
DILUTION = 1100.0


def breath(t, side=0):
    a, b, k, u, v = BELLOWS[side]
    return k * math.sin(TAU * t / a + u) + (1.0 - k) * math.sin(TAU * t / b + v)


def bellows(t, side=0):
    s = breath(t, side)
    return s * math.sqrt(s) if s > 0.0 else 0.0


def drive(t, side):
    """Integral of the slowly varying airflow. A quadratic in the bellows'
    push captures the strong positive half-cycle and the small residual draw.
    Integrate both fundamentals, both harmonics and the difference and sum.
    Phases never drift relative to the bellows even on a very long show.
    """
    a, b, k, u, v = BELLOWS[side]
    w, z, l = TAU / a, TAU / b, 1.0 - k
    A, B = w * t + u, z * t + v
    linear = -k * math.cos(A) / w - l * math.cos(B) / z
    square = (0.5 * (k*k + l*l) * t - k*k * math.sin(2*A) / (4*w)
              - l*l * math.sin(2*B) / (4*z)
              + k*l * (math.sin(A-B) / (w-z) - math.sin(A+B) / (w+z)))
    return 0.038 * t + 0.417 * linear + 0.48 * square


def _rising(due, side):
    """Ember's roar grows out of the next rising breath, to 0.2 ms."""
    before = breath(due, side)
    for k in range(1, 151):
        t = due + k * 0.2
        now = breath(t, side)
        if before < _PUSH_ON <= now:
            lo, hi = t - 0.2, t
            for _ in range(10):
                mid = 0.5 * (lo + hi)
                if breath(mid, side) < _PUSH_ON:
                    lo = mid
                else:
                    hi = mid
            return hi
        before = now
    return due + 30.0


def together(n):
    """One gust in a group of four, in a different slot each time."""
    return n % 4 == int(4 * hashf(n // 4, 0xF17E))


@lru_cache(maxsize=64)
def roar_start(n, side=0):
    base = n * ROAR_SLOT
    if not side:
        return _rising(base + 35.0 * hashf(n, 0x0E3BE2), 0)
    first = roar_start(n)
    if together(n):
        return first
    other = _rising(base + 53.0 * hashf(n, 0xB38C), 1)
    if abs(first - other) < 10.0:
        # Give a close pair room to be heard separately. Never move a roar
        # across the slot boundary, so the closed integral still applies.
        early = _rising(max(base, first - 26.0), 1)
        if other <= first and early <= first - 10.0:
            return early
        other = _rising(min(base + 64.0, first + 10.0), 1)
    return other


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


def gust_age(show):
    """Age since both hearths drew, or None outside a common gust."""
    n = math.floor(show / ROAR_SLOT)
    if together(n):
        age = show - roar_start(n)
        if 0.0 <= age < 12.0:
            return age
    return None


def middle(points):
    return tuple(sum(row) / len(row) for row in zip(*points))


def sub(p, q):
    return (p[0]-q[0], p[1]-q[1], p[2]-q[2])


def dot(p, q):
    return p[0]*q[0] + p[1]*q[1] + p[2]*q[2]


def unit(p):
    r = math.hypot(*p) or 1.0
    return tuple(x / r for x in p)


def mix(a, b, u):
    return tuple(x + u * (y-x) for x, y in zip(a, b))


def forward(table, side):
    """Where the case points after the room table has stood it on the desk."""
    if side and table:
        nose = room.place((1, 0, 0), table=table)
        if nose is not None:
            return unit(sub(nose, room.place((0, 0, 0), table=table)))
    return (1.0, 0.0, 0.0)


def _vents(table, side):
    """Find the lowest front inlet and the high rear exhaust from fan axes.

    Reject the little horizontal hub rings and the two rings round the cooler.
    No coordinates from a particular arrangement are baked in here.
    """
    groups = {}
    for led in room.lights(table, 'second' if side else 'this'):
        if led['at'] and (side or led.get('slot') == 'buf'):
            groups.setdefault(led['device'], []).append(led['at'])
    fans = []
    for pts in groups.values():
        c = middle(pts)
        if max(abs(p[1] - c[1]) for p in pts) > 40.0:
            fans.append(c)
    if not fans:
        return None
    axis = forward(table, side)
    inlet = max(fans, key=lambda p: dot(p, axis) - 0.66*p[1])
    exhaust = min(fans, key=lambda p: dot(p, axis) - 0.48*p[1])
    return inlet, exhaust


class Draft:
    """Two independent exits. A reference plane on each case starts a gust.
    The outward pulse travels at AIR_SPEED, diluted over a growing solid angle.
    Shader samples and the little glass use the same transit times.
    """
    def __init__(self, table=None):
        if table is None:
            table = room.read()
        self.vents = tuple(_vents(table, i) if table else None for i in (0, 1))
        self.sources = tuple((a, b, math.dist(a, b) / CASE_SPEED)
                             for pair in self.vents if pair for a, b in (pair,))

    def paths(self, p):
        return tuple((lag + d / AIR_SPEED, 1.0 / (1.0 + (d / DILUTION)**2))
                     for _, b, lag in self.sources for d in (math.dist(p, b),))


def pressure(age, paths):
    if age is None:
        return 0.0
    # The two spreading fronts can overlap. Limit the response without
    # flattening their peaks. Only their positive heat is taken up.
    cold = 1.0
    for delay, strength in paths:
        cold *= 1.0 - strength * roar_shape(age - delay)
    return 1.0 - cold

"""The parts of Firefly's night seen in more than one place.

All geometry in room millimetres. The argument of every clock here is
show time. A beat has an integer address, even a month into the show.
"""
from functools import lru_cache
from math import dist, floor, sin, tau

from .. import room
from ..looks import hashf, smoothstep

P0 = 3.4                    # Firefly's natural gathering beat, seconds
CYCLE = 100.0
SIGHT = 1170.0              # effective speed of a chain of replies, mm/s
REACT = .12                 # response at the far end, s
CATCH_RISE, CATCH_FADE = .221, .57
PORTS = 4


def story(t):
    """Firefly's gently wandering cycle, integer gathering and phase."""
    phi = (t / CYCLE + .06 * sin(tau * t / (3.3 * CYCLE))
           + .04 * sin(tau * t / (5.9 * CYCLE) + 1.0))
    k = floor(phi)
    return k, phi - k


def ramp(x, a, b):
    return smoothstep((x - a) / (b - a))


def middle(points):
    return tuple(sum(p[j] for p in points) / len(points) for j in range(3))


def _blades(table, pc):
    """Candidate callers visible to both machines, from the same table.

    Use the narrow inner rings. Grouping here only identifies the material
    under an insect. Routing, distance and timing use the actual points.
    """
    faces = {}
    for led in room.lights(table, pc):
        if led['at'] and (led.get('slot') == 'buf' or 'ring' in led):
            faces.setdefault(led['device'], []).append(tuple(led['at']))
    if not faces:
        return ()
    # Callers should be legible through the glass. Prefer broad faces
    # parallel to it over a floor or roof seen on edge. On the turned
    # machine the cooler gives that normal in room coordinates.
    screen = room.screens(table, pc).get('cooler')
    front = screen.out if screen else (0., 0., 1.)
    out, any_face = [], []
    for points in faces.values():
        c = middle(points)
        radius = max(dist(c, p) for p in points)
        if radius > 42:
            blades = [p for p in points if dist(p, c) < .55 * radius]
            any_face.extend(blades)
            depth = [sum(a * b for a, b in zip(p, front)) for p in points]
            if max(depth) - min(depth) < .50 * radius:
                out.extend(blades)
    out = out or any_face
    if not out:
        return ()
    lo, hi = min(p[1] for p in out), max(p[1] for p in out)
    return tuple(sorted(set(p for p in out if p[1] <= lo + .64 * (hi - lo))))


def _ports(points, other):
    # Let the first call come from the bank facing the other grove. Maximin
    # spacing with a distance penalty gives the next callers different homes.
    picked = []
    far = middle(other)
    for i in range(PORTS):
        def score(p):
            room_to_move = min((dist(p, q) for q in picked), default=0.)
            return room_to_move - (.32 if i else 1.) * dist(p, far)
        picked.append(max(points, key=score))
    return tuple(picked)


class Night:
    """The few exact appointments shared by the otherwise independent clocks."""

    def __init__(self, table):
        a, b = _blades(table, 'this'), _blades(table, 'second')
        self.routes = ()
        if a and b:
            exits, entries = _ports(a, b), _ports(b, a)
            self.routes = tuple((p, q, REACT + dist(p, q) / SIGHT) for p, q in zip(exits, entries))
        self.deck = room.screens(table).get('deck') if table else None
        # Optical centre of the lantern in the original 720 x 1280 plate.
        self.lantern = self.deck.at(261 / 720, 245 / 1280) if self.deck else None
        # All listeners ask for the same few immutable events.
        self.beat = lru_cache(maxsize=6)(self.beat)

    def pair(self, n):
        # Visit all four pairs once in a block. An even starting point
        # and odd stride also prevent repeats across a block boundary.
        block, turn = divmod(n, PORTS)
        direction = 1 if hashf(block, 853) < .5 else -1
        i = (2 * int(hashf(block, 852) * 2) + direction * turn) % PORTS
        return self.routes[i] if self.routes else (None, None, P0 * .5)

    def beat(self, k):
        """At a full exchange the two origins fire exactly one flight apart.

        Delay is a duration, never accumulated. As the two groves begin
        to flash together they meet at the midpoint of that interval.
        """
        t = k * P0
        n, u = story(t)
        p, q, delay = self.pair(n)
        # Two of each in either ABBA or BAAB order. The lead can
        # change hands inside a block without falling into a metronome.
        leading = ((n ^ (n >> 1)) & 1) ^ int(hashf(n // PORTS, 54) * 2)
        approach = ramp(u, .239, .34) * (1. - ramp(u, .435, .557))
        half = .5 * delay * approach
        once = u >= .374 and story(t - P0)[1] < .374
        whole = ramp(u, .457, .558) * (1. - ramp(u, .644, .739))
        train = 1
        if .552 <= u < .655:
            train = 2 + (hashf(k, 101) < .36)
        if leading:
            half = -half
        return u, whole, train, once, leading, ((p, t - half), (q, t + half))

    def passing(self, show):
        """Only one call in a gathering reaches the glass.

        Return its actual origin, answering place and age. Surfaces measure
        their own paths from there. The nearest insects flash first.
        """
        if self.routes:
            for k in (floor(show / P0), floor(show / P0) + 1, floor(show / P0) - 1):
                u = story(k * P0)[1]
                if .374 <= u < .425:
                    _, _, _, once, who, ends = self.beat(k)
                    if once:
                        start, t = ends[who]
                        age = show - t
                        if 0 <= age < 3.65:
                            return start, ends[1 - who][0], age
        return None


def passing_light(cue, p):
    """Short reflected light at p, with the peak at the path's arrival."""
    start, _, age = cue
    dt = age - dist(start, p) / SIGHT
    if dt < 0.:
        return ramp(dt, -CATCH_RISE, 0.)
    return 1. - ramp(dt, 0., CATCH_FADE)

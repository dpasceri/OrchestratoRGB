"""Small flights and delayed exchanges in a stand of grass.

A perch and a lamp are different things. The former moves continuously
through 3-space. The latter samples its direct light, diffuse skirt, and
the light left on a wet leaf. Nothing here knows a fan number or angle.
"""
from functools import lru_cache
from heapq import heappop, heappush
from math import asin, cos, dist, exp, floor, sin, tau

from ..looks import hashf
from .field import P0, ramp

# Firefly's scattered clocks, soft single flashes and occasional quick trains.
STRAY = .44 * P0 / asin(.98)
GAP = .594
RISE = .317
FADE = .79
GONE = 3.10
SEGMENTS = 8
STEPS = 5                    # integrating the wet afterimage
TAIL = (.918, .395)


def _kernel(r):
    # Wendland C2, with exactly zero value and derivative at support.
    if r >= 1.:
        return 0.
    a = 1. - r
    return a * a * a * a * (1. + 4. * r)


def _flash(age, short):
    # Time is relative to the crest. First derivative zero at both
    # joins, including for a pulse seen by a 30 Hz device.
    if age < 0.:
        # A cubic start lets several overlapping lanterns come up
        # together without a one-frame jump in their combined exposure.
        x = max(0., 1. + age / RISE)
        return x * x * x * (4. - 3. * x)
    return _kernel(age / TAIL[short])


def _arc(a, b, lift, side, bend, u):
    # A gentle departure followed by a small, wind-bent rise. The
    # endpoints are real perches. The centre can lie in empty air.
    s = u * (1.38 - .38 * u)
    s = s * s * (3. - 2. * s)
    h = 4 * s * (1. - s)
    return tuple(x + (y - x) * s + h * (l + bend * z)
                 for x, y, l, z in zip(a, b, lift, side))


def _doses(pulses, land):
    """Duhamel integral of the reflected light. A leaf at p obeys
    dH/dt = c L(p,t) - H/FADE. Factor out exp(-t/FADE), then accumulate
    the dose only as the lantern passes. Each interval uses the exact
    integral of the polynomial flash, with position at its midpoint.
    """
    last = GAP * (pulses - 1)
    fall = TAIL[pulses > 1]
    rate = SEGMENTS * (land if pulses == 1 else 1. / (last + .40))
    doses = []
    before = 1.
    for i in range(STEPS):
        age = fall * (i + .5) / STEPS
        u = (last + age) * rate
        a = min(int(u), SEGMENTS - 1)
        b = (i + 1) / STEPS
        remaining = (1. - b) ** 5 * (1. + 2. * b)
        weight = .154 * exp(age / FADE) * (before - remaining)
        doses.append((a, u - a, weight))
        before = remaining
    return doses


def _slope(a, b):
    # Harmonic mean of adjacent secants, zero across a turning point.
    return 2 * a * b / (a + b) if a * b > 0. else 0.


class Flight:
    """Sparse transfer of a moving source to every nearby lamp.

    Pre-integrate the footprint along an arc. Interpolate *irradiance*
    between neighbouring samples, including both sides of the support
    boundary. A dark tail always remembers its old place, even if another
    flight is already underway.
    """
    __slots__ = ('path', 'residue', 'land')

    def __init__(self, points, gain, scale, a, b, up, across, bend, strength):
        size = min(scale, .55 * scale + .36 * dist(a, b))
        lift = tuple(.29 * size * x for x in up)
        side = tuple(.22 * size * x for x in across)
        track = [_arc(a, b, lift, side, bend, i / SEGMENTS) for i in range(SEGMENTS + 1)]
        path = [[] for _ in range(SEGMENTS)]
        self.land = 1. / (1.09 + .21 * bend)
        tables = [_doses(n, self.land) for n in (1, 2, 3)]
        residue = [[], [], []]
        # Keep even very faint direct light. Only the brighter samples
        # leave a visible trace when the lantern goes out.
        nearby = dist(a, b) + 2.25 * scale
        for j, p in enumerate(points):
            if dist(p, a) > nearby:
                continue
            body = gain[j] * strength
            sample = []
            for q in track:
                d = dist(p, q) / scale
                sample.append(body * (1.49 * _kernel(d) + .178 * _kernel(.485 * d)))
            top = max(sample)
            if top < .0025:
                continue
            # Piecewise monotone cubic Hermite, with velocity continuous
            # across samples and no negative light leaking off the path.
            prev = 0.
            for h in range(SEGMENTS):
                left, right = sample[h], sample[h + 1]
                d = right - left
                slope = _slope(d, sample[h + 2] - right) if h + 1 < SEGMENTS else 0.
                if max(left, right) > .0025:
                    path[h].append((j, left, prev, 3 * d - 2 * prev - slope,
                                    prev + slope - 2 * d))
                prev = slope
            if top > .023:
                for n, table in enumerate(tables):
                    dose = 0.
                    row = [j, 0.]
                    for h, f, weight in table:
                        dose += weight * (sample[h] + f * (sample[h + 1] - sample[h]))
                        row.append(dose)
                    if dose > .003:
                        residue[n].append(tuple(row))
        self.path, self.residue = path, residue

    def shine(self, energy, age, pulses, carry):
        short = pulses > 1
        last = (pulses - 1) * GAP
        # The same animal gives all the strokes in a train. It moves
        # between them, even while the lamp is dark.
        env = _flash(age, short)
        if short:
            # Sum the tiny overlapping shoulders, never cut a pulse off.
            env += _flash(age - GAP, True)
            if pulses == 3:
                env += _flash(age - 2 * GAP, True)
        elif carry and age > 0.:
            # A few of the solitary flights keep a low lantern through
            # the arc. The light falls on the landing site just before
            # it dies. A shorter flight has a shorter second shoulder.
            v = age * self.land
            env += carry * ramp(v, 0., .37) * (1. - ramp(v, .71, 1.39))
        pace = SEGMENTS * (self.land if not short else 1. / (last + .40))
        if env > 0.:
            u = min(SEGMENTS - .00001, max(0., age * pace))
            h = int(u)
            f = u - h
            for j, a, b, c, d in self.path[h]:
                energy[j] += env * (a + f * (b + f * (c + f * d)))
        # Exponential relaxation of the leaves. The last pulse of a train
        # leaves the image. Keep the quiet blue gaps between its strokes.
        since = age - last
        if 0. < since < GONE:
            rem = exp(-since / FADE) * (1. - ramp(since, 2.35, GONE))
            u = min(since * STEPS / TAIL[short], STEPS)
            h = min(int(u), STEPS - 1)
            f = u - h
            for row in self.residue[pulses - 1]:
                energy[row[0]] += rem * (row[h + 1] * (1. - f) + row[h + 2] * f)


def _homes(points, weights, count, first, size, seed):
    """Density-weighted farthest point packing. Admit the port insects
    first, then fill holes in the population. Two faces at one position
    never count twice."""
    scores = [w * (.87 + .26 * hashf(seed, i)) for i, w in enumerate(weights)]
    sep = [size * 1.45] * len(points)
    chosen = []
    for n in range(min(count, len(points))):
        if n < len(first):
            i = first[n]
        else:
            i = max(range(len(points)), key=lambda j: sep[j] * scores[j])
            if sep[i] * scores[i] <= 0:
                break
        chosen.append(i)
        a = points[i]
        sep = [min(d, dist(a, b)) for d, b in zip(sep, points)]
    return chosen


def _delay_graph(homes, size):
    """Two different measures on the same constellation.

    Weak coupling is by visibility. A strong caller recruits along the
    earliest chain of short replies, with a reaction at every hop. Long
    crossings of unlit air are possible but increasingly expensive.
    """
    graph, seeing = [], []
    for i, p in enumerate(homes):
        row = sorted((dist(p, q), j) for j, q in enumerate(homes) if i != j)
        near = [(d, j, exp(-.48 * ((d - row[0][0]) / size) ** 2)) for d, j in row[:5]]
        mass = sum(w for _, _, w in near)
        seeing.append(tuple((j, w / mass, tau * (.034 + d / (12 * size)) / P0)
                            for d, j, w in near))
        graph.append([(.041 + d / (14.2 * size) + .113 * max(0., d / size - .95) ** 2, j)
                      for d, j in row])
    arrivals = []
    for root in range(len(graph)):
        # Min-plus closure of the delays, not the distance from a case centre.
        times = [float('inf')] * len(graph)
        times[root] = 0.
        queue = [(0., root)]
        while queue:
            t, i = heappop(queue)
            if t > times[i]:
                continue
            for wait, j in graph[i]:
                if t + wait < times[j]:
                    times[j] = t + wait
                    heappush(queue, (times[j], j))
        arrivals.append(tuple(.81 * t / (.81 + .44 * t) for t in times))
    return seeing, arrivals


class Swarm:
    """A finite score for each integer beat. Drawing a beat does not
    advance anything. The bounded memo only avoids solving the very same
    score at every LED refresh. Eviction or thread order changes nothing.
    """

    def __init__(self, night, bank, points, gains, weights, scale, count, up, across):
        self.night, self.bank = night, bank
        self.seed = seed = 2521 + bank * 997
        self.length = len(points)
        self.trees = bank < 2
        self.ports = {}
        first = []
        if self.trees and points:
            for pair in night.routes:
                p = pair[bank]
                j = min(range(len(points)), key=lambda x: dist(points[x], p))
                if dist(points[j], p) < .5 and j not in first:
                    self.ports[p] = len(first)
                    first.append(j)

        mounts = _homes(points, weights, count, first, scale, seed)
        homes = [points[j] for j in mounts]
        self.seeing, self.arrivals = _delay_graph(homes, scale)
        self.clocks, self.flights = [], []
        for n, home in enumerate(mounts):
            key = seed + 13 * n
            reach = 1.54 * scale
            # Insects in each layer live among its measured neighbours.
            # A sparse canopy has longer open flights. In dense places let
            # the light move in and out of the grass as well as along it.
            roost = points[home]
            neighbours = [(dist(roost, p), j) for j, p in enumerate(points) if weights[j] > 0.]
            close = [i for d, i in neighbours if .20 * scale < d < .72 * scale] or [home]
            far = [i for d, i in neighbours if .67 * scale <= d < reach] or close
            strength = .83 + .25 * hashf(key, 92)
            if weights[home] < .30:
                strength *= .61
            paths = []
            for j in range(7):
                start = home if j < 3 else close[int(hashf(key + 1, j) * len(close))]
                options = far if j % 3 or j == 0 else close
                end = options[int(hashf(key + 2, j) * len(options))]
                paths.append(Flight(points, gains, scale, points[start], points[end], up, across,
                                    2 * hashf(key, j) - 1, strength))
            self.flights.append(paths)
            self.clocks.append((tau / (45. + 50. * hashf(key, 74)), tau * hashf(key, 75),
                                .03 + .07 * hashf(key, 76)))
        self.score = lru_cache(maxsize=6)(self._score)

    def _score(self, k):
        """Solve the times of the crests in this beat.

        Use Firefly's wandering phase, with a delayed sine response to the
        surrounding insects. As they entrain, contract the residual phase
        to the travel times of the chosen leader. During the short double
        and triple bursts the remaining spread falls below a frame or two.
        """
        if not self.clocks:
            return ()
        u, together, pulses, _, _, ends = self.night.beat(k)
        bank, seed, t = self.bank, self.seed, k * P0
        patch = (.5 + .5 * cos(tau * t / (40.67 + 6.31 * bank) + seed)) ** 3
        if self.trees:
            caller, center = ends[bank]
            root = self.ports.get(caller, int(hashf(seed, floor(t / 39)) * len(self.clocks)))
            lock = ramp(u, .211 + .017 * bank, .334) * (1. - ramp(u, .657, .807 - .026 * bank))
            gather = lock + (1. - lock) * .56 * patch
            narrow = together
        else:
            # The near meadow can have a little gathering while both
            # groves are quiet. Join only the heart of a paired burst.
            root = int(hashf(seed, floor(t / 35.)) * len(self.clocks))
            lock = ramp(u, .526, .587) * (1. - ramp(u, .617, .688))
            gather = lock + (1. - lock) * .59 * patch
            narrow = lock
            center = t + .06 * lock
            if lock < .90:
                pulses = 1
        arrival = self.arrivals[root]
        stray = [STRAY * asin(.98 * sin(rate * t + phase)) for rate, phase, _ in self.clocks]
        omega = tau / P0
        score = []
        for i, free in enumerate(stray):
            tug = 0.
            if gather < 1.:
                # Kuramoto phase-response curve with a finite sight delay.
                # Use the same input phases for all rows (Jacobi step).
                for j, conductance, delay in self.seeing[i]:
                    tug += conductance * sin(omega * (stray[j] - free) + delay)
            delay = arrival[i] * (1. - .976 * narrow)
            if i != root:
                delay += self.clocks[i][2] * (1. - narrow)
            crest = center + gather * delay + (1. - gather) * (free + (.12 + .26 * patch) * tug)
            first = self.trees and i == root and lock > .99
            variant = int(hashf(seed + i, k) * (3 if first else len(self.flights[i])))
            carry = 0.
            if pulses == 1 and gather < .82:
                live = (.17, .16, .36, .47, .86)[bank] * (1. - gather)
                if hashf(seed + i + 500, k) < live:
                    carry = .36 + .26 * hashf(seed + i + 699, k)
            score.append((crest, self.flights[i][variant], pulses, carry))
        return tuple(score)

    def light(self, t):
        energy = [0.] * self.length
        now = floor(t / P0)
        for k in (now - 1, now, now + 1):
            for crest, flight, pulses, carry in self.score(k):
                age = t - crest
                if -RISE < age < (pulses - 1) * GAP + GONE:
                    flight.shine(energy, age, pulses, carry)
        return energy

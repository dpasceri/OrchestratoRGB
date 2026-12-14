"""Transport and deposition of an individual coal or spark, in mm and s."""
from bisect import bisect_right
import math

from .field import sub


def smooth(x):
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3.0 - 2.0 * x)


class Track:
    """Follow the rising air. A hop has a hot initial kick, linear drag and
    a terminal speed from the lift of the plume. The air can bend around a
    corner. Nonuniform cubic Hermite tangents keep velocity continuous even
    where a long flight meets a close turn by the flue.

    Motion is solved in distance along the chords of the streamline. The
    exponential gives both distance and speed without a mutable integrator.
    """
    def __init__(self, points, kick=590.0, lift=260.0, drag=0.54):
        self.lift, self.excess, self.drag = lift, kick - lift, drag
        knots = [points[0]]
        lengths = [0.0]
        for p in points[1:]:
            d = math.dist(p, knots[-1])
            if d > 1.0:
                knots.append(p)
                lengths.append(lengths[-1] + d)
        self.start, self.finish = knots[0], knots[-1]
        self.length = lengths[-1]
        self.ends, self.curves = lengths, []
        slope = []
        for i in range(len(knots)):
            a, b = max(0, i-1), min(len(knots)-1, i+1)
            length = lengths[b] - lengths[a] or 1.0
            slope.append(tuple(v / length for v in sub(knots[b], knots[a])))
        for i in range(len(knots)-1):
            h = lengths[i+1] - lengths[i]
            curve = []
            for a, b, m, n in zip(knots[i], knots[i+1], slope[i], slope[i+1]):
                curve.append((2*(a-b) + h*(m+n), 3*(b-a) - h*(2*m+n), h*m, a))
            self.curves.append((1.0 / h, *curve))
        self.life = self.arrival(self.length)

    def arrival(self, distance):
        """Age at a knot. One inverse solve when the path is made."""
        lo, hi = 0.0, distance / min(self.lift, self.lift + self.excess)
        for _ in range(18):
            t = (lo + hi) * 0.5
            if self.lift*t - self.excess*self.drag*math.expm1(-t/self.drag) < distance:
                lo = t
            else:
                hi = t
        return (lo + hi) * 0.5

    def influence(self, points):
        """Closest passage of this trajectory to each point, for the heat
        stored in the keyboard after a fleck passes. Bake the table once.
        """
        contact = {}
        for k, (inv, *coefs) in enumerate(self.curves):
            samples = max(2, math.ceil(0.125 / inv))   # at most 8 mm between samples
            for j in range(samples+1):
                f = j/samples
                p = tuple(((a*f+b)*f+c)*f+d for a, b, c, d in coefs)
                distance = self.ends[k] + f/inv
                for i, q in enumerate(points):
                    r = math.dist(p, q)
                    if r < 70.0 and (i not in contact or r < contact[i][0]):
                        contact[i] = r, distance
        return [(i, self.arrival(d), r*r) for i, (r,d) in contact.items()]

    def fly(self, grid, light, age, strength, rate=1.0, offset=0.0):
        """A hot fleck, with an angled shutter streak and a cooling wake."""
        # Integrate along the bent streamline as well as the local tangent.
        # This is important when a fast fleck turns into the exhaust.
        if not self.curves or age <= -0.06 or age*rate >= self.life + 0.09:
            return
        exposure = {}
        for delta, w in ((-0.054, 0.18), (-0.018, 0.32), (0.018, 0.32), (0.054, 0.18)):
            self._instant(grid, exposure, age+delta, strength*w, rate, offset)
        for i, (w, total) in exposure.items():
            if w > 0.0:
                overlay(light, i, w, total/w)

    def _instant(self, grid, light, age, strength, rate, offset):
        u = age * rate
        if not 0 < u < self.life:
            return
        e = math.exp(-u / self.drag)
        d = self.lift * u + self.excess * self.drag * (1.0 - e)
        k = min(len(self.curves) - 1, bisect_right(self.ends, d) - 1)
        inv, (a, b, c, x), (f, g, h, y), (j, l, m, z) = self.curves[k]
        t = (d - self.ends[k]) * inv
        v = (self.lift + self.excess * e) * inv * rate
        x += ((a*t + b)*t + c)*t
        y += ((f*t + g)*t + h)*t
        z += ((j*t + l)*t + m)*t
        vx = ((3*a*t + 2*b)*t + c)*v
        vy = ((3*f*t + 2*g)*t + h)*v
        vz = ((3*j*t + 2*l)*t + m)*v
        f = u / self.life
        env = smooth(age / 0.19) * smooth((self.life-u) / (0.36 * rate))
        if offset:
            # Small inertial drift around the centre of the plume.
            angle = 7.1*u + offset
            x += offset * math.cos(angle)
            z += offset * math.sin(angle)
            vx -= offset * (7.1 * rate) * math.sin(angle)
            vz += offset * (7.1 * rate) * math.cos(angle)
        grid.deposit(light, x, y, z, vx, vy, vz, env * strength, 1.20 - 0.34*f*f, True)


class Receivers:
    """A spatial hash of *all* the lights in reach, across device boundaries.

    A moving source has a soft footprint with covariance r² I + τ² v vᵀ.
    The rank-one inverse below stretches it only along the trajectory. The
    compact cubic kernel and its first two derivatives vanish on the edge.
    Integrating a fast particle this way avoids a staccato run of LEDs.
    """
    CELL = 112.0

    def __init__(self, points, radius=66.0, shutter=0.092, apertures=None):
        self.cells = {}
        self.radius2 = radius * radius
        self.shutter2 = shutter * shutter
        apertures = apertures or {}
        size = self.CELL
        # A QX can put front and rear LEDs at the same point. Share the
        # spatial query but keep their distinct underlying flame depths.
        groups = {}
        for i, p in enumerate(points):
            if p is not None:
                groups.setdefault((*p, apertures.get(i, radius)**2), []).append(i)
        for (x, y, z, lens), group in groups.items():
            indices = tuple(group)
            # Register only cubes whose nearest point lies within support.
            cx, cy, cz = math.floor(x/size), math.floor(y/size), math.floor(z/size)
            for a in range(cx-1, cx+2):
                for b in range(cy-1, cy+2):
                    for c in range(cz-1, cz+2):
                        q = (max(0, abs(a+0.5-x/size)-0.5)**2
                             + max(0, abs(b+0.5-y/size)-0.5)**2
                             + max(0, abs(c+0.5-z/size)-0.5)**2)
                        if q <= 1.0:
                            self.cells.setdefault((a, b, c), []).append((indices, x, y, z, lens))

    def deposit(self, light, x, y, z, vx, vy, vz, gain, hot, integrate=False):
        size = self.CELL
        pts = self.cells.get((math.floor(x/size), math.floor(y/size), math.floor(z/size)))
        if not pts or gain <= 0.0:
            return
        v2 = vx*vx + vy*vy + vz*vz
        r2 = self.radius2
        s2 = min(self.shutter2, (size*size - r2)/(v2 + 1.0))
        bound = r2 + s2*v2
        inv, spread = 1.0 / r2, s2 / bound
        for indices, a, b, c, lens in pts:
            dx, dy, dz = a-x, b-y, c-z
            radius = dx*dx + dy*dy + dz*dz
            if radius >= bound:
                continue
            along = dx*vx + dy*vy + dz*vz
            # The glass rim resolves a tighter point than a fan blade.
            factor = spread if lens == r2 else s2 / (lens + s2*v2)
            d2 = radius - along*along*factor
            if d2 < lens:
                f = 1.0 - d2 * (inv if lens == r2 else 1.0/lens)
                w = gain * f * f * f
                for i in indices:
                    if integrate:
                        u, total = light.get(i, (0.0, 0.0))
                        light[i] = w + u, total + hot*w
                    else:
                        overlay(light, i, w, hot)


def overlay(light, i, w, hot):
    # Combine optical coverage, not RGB. Crossing sparks share
    # a weighted temperature, with no abrupt swap of hue.
    old = light.get(i)
    if old:
        u, prev = old
        hot = (prev*u + hot*w)/(u+w)
        w += (1.0 - w)*u
    light[i] = w, hot


class Fall:
    """A flake clears the exhaust. The hot column no longer supports it.
    Unit gravity is 9810 mm/s². Linear drag in a moving stream carries the
    ember out over the desk and limits the descent to about a metre/s.

    Solve the floor intersection once. The last light of the landing is
    sampled over each lip of the pad and each opening of the mouse, with
    a wider pool around the hot point. No destination light is chosen.
    """
    def __init__(self, p, floor, direction, speed, air, tau=0.108):
        self.origin = p
        self.tau, self.terminal = tau, 9810.0*tau
        self.flow, self.slip = air, (speed-air)*tau
        self.x, _, self.z = direction
        height = max(0.0, p[1] - floor)
        lo, hi = 0.0, height/self.terminal + tau
        for _ in range(24):
            t = (lo+hi)*0.5
            if self.terminal*(t + tau*math.expm1(-t/tau)) < height:
                lo = t
            else:
                hi = t
        self.contact = hi
        self.y = floor
        self.range = air*hi - self.slip*math.expm1(-hi/tau)
        self.roll = 0.25 * (air + (speed-air)*math.exp(-hi/tau))

    def position(self, age):
        if age < self.contact:
            f = math.expm1(-age/self.tau)
            d = self.flow*age - self.slip*f
            y = self.origin[1] - self.terminal*(age + self.tau*f)
        else:
            d = self.range - self.roll*math.expm1(-(age-self.contact)/0.25)
            y = self.y
        return self.origin[0]+d*self.x, y, self.origin[2]+d*self.z

    def spill(self, points, age):
        if not 0 < age < self.contact + 1.8:
            return 0.0
        x, y, z = self.position(age)
        strength = smooth(age/0.22) * smooth((self.contact + 1.8-age)/1.8)
        hit = 0.0
        for p in points:
            r2 = (p[0]-x)**2 + (p[1]-y)**2 + (p[2]-z)**2
            hit = max(hit, 1.0/(1.0 + r2/11881.0))
        return strength * hit

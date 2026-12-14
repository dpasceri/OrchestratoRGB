"""Light and sparks passing the monitor, whether its picture is on or off."""
import math

from .. import room
from ..looks import hashf
from .embers import Track
from .field import dot, middle, sub, unit


class Glass:
    """The actual finite arc of the monitor in its own orthonormal frame.
    Use the same radius and basis as roomAt in the wallpaper. A ray can
    go under the picture, over the top or around either end.
    """
    def __init__(self, table):
        screen = room.screens(table).get('monitor') if table else None
        self.basis = None
        if screen:
            self.origin = screen.middle
            self.basis = screen.right, screen.up, screen.out
            w, h = screen.size
            r = self.bend = screen.radius
            self.width = r*math.sin(0.5*w/r) if r else 0.5*w
            self.height = h*0.5
        self.sources = [self._lamps(table, pc) if table else () for pc in ('this', 'second')]

    def local(self, p):
        if not self.basis:
            return p
        d = sub(p, self.origin)
        return tuple(dot(d, axis) for axis in self.basis)

    def blocked(self, p, q):
        """Segment in glass coordinates against x² + (z - r)² = r².
        Test both intersections. The shorter root can be outside the arc.
        """
        if not self.basis:
            return False
        x, y, z = p
        if y < -self.height and q[1] < -self.height:
            return False
        u, v, w = sub(q, p)
        r = self.bend
        if r:
            a = u*u + w*w
            b = x*u + (z-r)*w
            c = x*x + z*(z-2*r)
            disc = b*b - a*c
            if a < 1e-9 or disc < 0.0:
                return False
            s = math.sqrt(disc)
            roots = ((-b-s)/a, (-b+s)/a)
        elif w:
            roots = (-z/w,)
        else:
            return False
        for t in roots:
            if (0.0 < t < 1.0 and abs(x+t*u) <= self.width and abs(y+t*v) <= self.height
                    and (not r or z+t*w <= r)):
                return True
        return False

    def _lamps(self, table, pc):
        # Three samples per luminous opening give a soft penumbra where
        # part of a stack can be seen. Equal area for equal fixtures,
        # irrespective of how many LEDs the controller drives on each.
        grouped = {}
        for led in room.lights(table, pc):
            if led['at'] and (pc == 'second' or led.get('slot') == 'buf'):
                grouped.setdefault(led['device'], []).append(led['at'])
        samples = []
        for points in grouped.values():
            points.sort(key=lambda p: p[1])
            samples.extend(self.local(p) for p in (points[0], middle(points), points[-1]))
        return samples

    def light(self, point):
        p = self.local(point)
        amounts = []
        for sources in self.sources:
            flux = 0.0
            for q in sources:
                # Indirect light from the room survives in the shadow.
                gain = 0.20 if self.blocked(p, q) else 1.0
                flux += gain / (1.0 + (math.dist(p, q) / 496.0)**2)
            amounts.append(flux / max(1, len(sources)))
        return amounts

    def jets(self, n, p, centre, right, up, wall, top):
        """Possible continuations of a trace as it cracks open at the bar.
        The current fans out towards the wall and turns upwards there.
        Too steep a launch is stopped by the glass. Whether any receiver
        meets the rest of the flight is decided by the spatial hash.
        """
        back = unit((up[0], 0.0, up[2]))
        depth = dot(sub(wall, p), back)
        side = dot(sub(p, centre), right)
        count = 20
        jets = []
        for i in range(count):
            if depth <= 0.0:
                jets.append(None)
                continue
            k = n*count + i
            sign = (1 if i % 2 else -1) if abs(side) < 1.0 else (1 if side > 0 else -1)
            fan = (0.53 + 0.295*(2*hashf(k, 3240)-1)) * sign
            lift = 30.0 + 248.0*hashf(k, 3241)
            curl = 0.05*(2*hashf(k, 3242)-1)
            path = [p]
            last = self.local(p)
            for j in range(1, 7):
                t = j / 6
                q = tuple(c + depth*t*(a + (fan+curl*(1-t))*b) for c, a, b in zip(p, back, right))
                q = (q[0], q[1]+lift*t*(2-t), q[2])
                here = self.local(q)
                if self.blocked(last, here):
                    jets.append(None)
                    break
                path.append(q)
                last = here
            else:
                path.append((q[0], max(q[1]+35.0, top+40.0), q[2]))
                jets.append(Track(path, 842.0, 212.0, 0.31))
        return jets

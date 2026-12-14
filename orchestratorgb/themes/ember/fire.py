"""Ember's hearths. Both read the very same geometry and heat rules.

Front and back are along a case's own axis. Distances between things,
the particle paths, the positions of the coals and all the lighting
calculations live in the room frame. No fan-layout file or channel map.
"""
import math
import zlib
from functools import lru_cache

from ..looks import WHITE_HOT, flash, hashf, make_palette, toward
from ...map.kinds import PLAIN
from .field import (TAU, BED_SPEED, CASE_SPEED, ROAR_SLOT, ROAR_LONG, ROAR_AREA,
                    _area, bellows, catch_at, catching, drive, middle, mix, dot, sub,
                    roar_shape, roar_start)
from .embers import Track, Receivers, smooth

FAN_KINDS = ('qx', 'lx', 'rx', *PLAIN)     # the map's kinds of fan: a hub's three, and a plain fan of any size (one on a board's plug)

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


def gold(h):
    """Soft shoulder. A bank of hot coals must still show its cracks."""
    return h if h <= 0.73 else 0.73 + 0.27*math.tanh((h-0.73)/0.27)


def colour(heat):
    """The colour of a heat, from the one table (0 to 1.3)."""
    i = int(heat * STEPS)
    return _HEAT[0 if i < 0 else _TOP if i > _TOP else i]


LICKS = ((1.43, 0.34, 0.54), (2.48, 0.62, 0.31), (4.75, 1.35, 0.15))
ROAR_PACE = 0.85                 # the licks climb this much faster at the height of a roar
LICK_REACH = 0.19               # of a column: how far a crest lifts the edge
LICK_GLOW = 0.11                # heat a crest adds where it passes
ROAR_LICK = 0.6                 # and how much more in a roar
TIP = 0.58                      # the edge at rest: 0 the foot of a column, 1 its top
TIP_BREATH, TIP_ROAR = 0.18, 0.72
TIP_DANCE = ((0.17, 0.11), (0.43, 0.065), (0.87, 0.035))      # (a second, height): the edge's own dance
SWAY = ((0.14, 0.44), (0.33, 0.22))       # (a second, share of a fan's half width): the flame leans
POINT, HOLLOW = 0.19, 0.11      # the edge lower at a fan's side than under the tongue, the body cooler there
SOFT, SOFT_TOP = 0.12, 0.8      # the edge's softness, and how much softer at the top
CORE = (0.47, 0.22)             # heat in the body: at the top, and how much more at the foot
CORE_DISC, CORE_BACK = 0.115, 0.055   # more on the blades, less on a QX's far ring
BANK = (0.105, 0.22)             # heat above the edge: at the top, and how much more at the foot
ROAR_HEAT = 0.05                # heat a roar adds to the body (its lift is the edge's)
LEAP_SLOT = 1.6                 # s: at most one leap in each, in each column
LEAP_RATE = 0.16                # leaps a second in a column at rest (x (1 + 2 b))
LEAP_TO = (0.88, 1.12)          # how high: into the top fan, or past it
LEAP_SHAPE = (0.22, 1.1, 1.6)   # s up, s in all, how it falls back

CATCH = ((0.0, 1.0), (0.45, 0.72), (1.0, 0.47), (1.7, 0.25))
FLUE_DRAFT = 0.24                # turns for each turn of the fans' draft
FLUE_BREATH, FLUE_ROAR = 0.91, 1.65   # rad a second more at a full breath, and at the height of a roar
ARM_RISE = 0.8                  # rad: an arm comes up over this and cools away behind it
FLUE_RINGS = ((0.24, 0.65, 0.0), (0.14, 0.54, 0.45), (0.37, 0.35, -0.9), (0.27, 0.27, -0.5))   # (between, arm, trail)


CARD_COAL = (0.52, 0.73, 0.57)


class Moment:
    """What the whole hearth shares this instant. On a seek only the
    choice timestamp travels with the fire. A cache lives for one frame.
    """
    def __init__(self, t, chosen, side):
        self.t, self.chosen, self.side = t, chosen, side
        n = math.floor(t / ROAR_SLOT)
        self.age = t - roar_start(n, side)
        self.R = self.roar(0.0)
        # A re-selection can land while a previous catch still burns.
        # Keep the older one alive even on the exact frame of the new press.
        self.active = 0.0 <= self.age < ROAR_LONG + 3.0 or catching(t, chosen)
        self.b = bellows(t, side)
        self.draft = drive(t, side)
        self.area = n * ROAR_AREA + _area(self.age)
        # Integrate velocity. Multiplying the clock itself by a changing
        # speed would fling the flames backwards when the gust drops.
        self.flow = t + 0.64 * self.draft + ROAR_PACE * self.area
        self.licks = tuple(TAU * f * self.flow for _, f, _ in LICKS)
        self.dance = tuple(TAU * f * t for f, _ in TIP_DANCE + SWAY)
        pace = 0.87 * t + 0.8 * self.draft + 1.5 * self.area
        self.glow = TAU * pace / 5.2, TAU * pace / 3.3
        self.held = {}
        self.columns = {}

    def roar(self, delay):
        return max(roar_shape(self.age - delay), catch_at(self.t, self.chosen, delay))

    def response(self, lag):
        """A hot coal catches a breath at once, then releases it slowly."""
        got = self.held.get(lag)
        if got is None:
            got = 0.0
            t = self.t - lag
            for ago, weight in CATCH:
                v = bellows(t - ago, self.side) * weight
                if v > got:
                    got = v
            self.held[lag] = got
        return got


def _lag(distance):
    return round(distance / BED_SPEED * 12.0) / 12.0


def _salt(name):
    return zlib.crc32(str(name).encode('utf-8')) & 0x7FFFFFFF


@lru_cache(maxsize=128)
def _leap(n, salt, side):
    start = n * LEAP_SLOT
    if hashf(n, salt) >= LEAP_RATE * LEAP_SLOT * (1.0 + 2.0 * bellows(start, side)):
        return None
    return (start + hashf(n, salt + 1) * (LEAP_SLOT - LEAP_SHAPE[1] + 0.4),
            LEAP_TO[0] + (LEAP_TO[1] - LEAP_TO[0]) * hashf(n, salt + 2))


def _leap_at(t, salt, side):
    height, amount = 0.0, 0.0
    no = math.floor(t / LEAP_SLOT)
    for n in (no-1, no):
        leap = _leap(n, salt, side)
        if leap:
            at, top = leap
            w = flash(t - at, *LEAP_SHAPE)
            if w * top > amount * height:
                amount, height = w, top
    return amount, height


def _plus(p, axis, n):
    return (p[0] + n*axis[0], p[1] + n*axis[1], p[2] + n*axis[2])


def _across(pts, c, front):
    """Horizontal principal axis of the fitted ring plane. Stable even on
    the diagonal case and for opposite-facing stacks meeting in a corner.
    """
    xz = [(x-c[0], z-c[2]) for x, _, z in pts]
    a = 0.5 * math.atan2(2 * sum(x*z for x, z in xz), sum(x*x-z*z for x, z in xz))
    u = math.cos(a), 0.0, math.sin(a)
    direction = front if abs(dot(u, front)) > 0.5 else (-front[2], 0.0, front[0])
    return u if dot(u, direction) >= 0 else tuple(-x for x in u)


class _Device:
    """One device and its ring plane. The handed order is kept intact."""
    def __init__(self, name, kind, indices, lights, front):
        self.name, self.kind, self.indices = name, kind, indices
        self.lights = [lights[i] for i in indices]
        self.salt = _salt(name)
        pts = [p.at for p in self.lights if p.at is not None]
        self.centre = self.column = self.role = None
        self.radius, self.flat, self.axis = 1.0, False, front
        if pts and len(pts) == len(self.lights):
            self.centre = c = middle(pts)
            self.radius = max(math.dist(p, c) for p in pts) or 1.0
            self.flat = max(abs(p[1]-c[1]) for p in pts) < 0.22 * self.radius
            self.axis = _across(pts, c, front)


class Bed:
    """A broken bed of coals. Jittered 3-D Voronoi cells are shared by the
    low fans, strip and grate. The distance to the bisector of the two
    closest nuclei makes a seam of constant physical width. The interior of
    each piece takes up and loses heat with its own time constant.
    """
    def __init__(self, centre, spacing, salt):
        self.origin, self.spacing, self.salt = centre, spacing, salt
        self.nuclei, self.coals = {}, {}

    def _site(self, i, j, k):
        key = i, j, k
        got = self.nuclei.get(key)
        if got is None:
            tag = self.salt + 15485863*i + 32452843*j + 49979687*k
            q = tuple((coord + 0.12 + 0.76 * hashf(tag, a)) * self.spacing + self.origin[a]
                      for a, coord in enumerate(key))
            got = self.nuclei[key] = (q, tag)
        return got

    def row(self, p, body=0.0, shadow=0.0):
        x, y, z = (math.floor((v - o) / self.spacing) for v, o in zip(p, self.origin))
        sites = [self._site(i,j,k) for i in (x-1,x,x+1) for j in (y-1,y,y+1) for k in (z-1,z,z+1)]
        (d, q, tag), (e, r, _) = sorted((math.dist(p, s), s, tag) for s, tag in sites)[:2]
        boundary = (e*e - d*d) / (2.0 * math.dist(q, r))
        inside = smooth(boundary / (0.30 * self.spacing))
        chip = math.exp(-boundary / (0.062 * self.spacing))
        a, b, c = sub(p, self.origin)
        dist = math.dist(self.origin, q)
        if tag not in self.coals:
            num = len(self.coals)
            self.coals[tag] = (num, _lag(dist), dist / CASE_SPEED, TAU * hashf(tag, 81),
                               0.47 + 1.45 * hashf(tag, 82), 0.64 + 0.36 * hashf(tag, 83))
        idx = self.coals[tag][0]
        return (idx, inside, chip, body, shadow, a/66 + b/52 - c/44, c/31 - a/40 + b/89,
                TAU * hashf(tag, 84) + a/29 - c/38 + b/13)

    def heat(self, m):
        heat = []
        for _, lag, delay, ph, rate, oxygen in self.coals.values():
            held = m.response(lag)
            roar = m.roar(delay) if m.active else 0.0
            pulse = math.sin(m.t * rate + ph)
            heat.append((0.12 * oxygen * pulse + 0.20 * held + 0.24 * roar, 0.095 * held + 0.085 * roar))
        return heat

    @staticmethod
    def sample(row, numbers, m):
        idx, inside, chip, body, shadow, p, q, rough = row
        coal, light = numbers[idx]
        s = math.sin
        g, f = m.glow
        flicker = 0.030*s(rough + 16.3*m.t) * s(q - 9.2*m.t)
        glow = 0.118*s(g - p) + 0.077*s(q - f)
        core = 0.39 + 0.31*inside - 0.145*chip
        h = core + glow + light + (0.22 + 0.78*inside)*coal + flicker - shadow
        if body:
            h += body * (0.535 - 0.625*core - 0.35*glow)
        return 0.13 if h < 0.13 else gold(h)


class Hearth:
    """Ember's device roles, now fitted to the room's actual points."""
    def __init__(self, lights, side, axis, vents, window=None, extra=(), strips=()):
        self.side, self.axis = side, axis
        self.lights = tuple(lights)
        self.window = window
        groups = {}
        for i, light in enumerate(lights):
            groups.setdefault(light.device, []).append(i)
        self.devices = [_Device(name, lights[ix[0]].kind, ix, lights, axis) for name, ix in groups.items()]
        self.salt = sum(d.salt for d in self.devices) & 0x7FFFFFFF
        self.points = [v.at for v in lights] + list(extra)
        placed = [p for p in self.points if p is not None]
        self.mid = middle(placed) if placed else (0.0, 0.0, 0.0)
        self.low = min((p[1] for p in placed), default=0.0)
        self.high = max((p[1] for p in placed), default=1.0)
        self.height = max(1.0, self.high-self.low)
        self._roles()
        upright = [d.centre for d in self.devices if d.role in ('column', 'flue')]
        if vents:
            self.inlet, self.exhaust = vents
        else:
            self.inlet = max(upright, key=lambda p: dot(axis, p) - 0.66*p[1], default=self.mid)
            self.exhaust = min(upright, key=lambda p: dot(axis, p) - 0.48*p[1], default=self.mid)
        self.bed = Bed(self.inlet, 74.0, self.salt)
        self.glass = next((d for d in self.devices if d.role == 'rim'), None)
        self.lip = self.glass or next((d for d in self.devices if d.role == 'heart'), None)
        self.flue = next((d for d in self.devices if d.role == 'flue'), None)
        self.roof = sorted((d for d in self.devices if d.role == 'chimney' and d.radius > 38.0),
                           key=lambda d: -dot(self.axis, d.centre))
        self.card = next((d for d in self.devices if d.role == 'card'), None)
        self._card_rows()
        self._rows()
        apertures = {i: max(32.0, 1.12*d.radius) for d in self.devices
                     if d.role in ('heart', 'rim') for i in d.indices}
        self.grid = Receivers(self.points, apertures=apertures)
        self._paths(extra, strips)

    def _roles(self):
        fans = [d for d in self.devices if d.kind in FAN_KINDS and d.centre]
        upright = [d for d in fans if not d.flat]
        back = min((dot(d.centre, self.axis) for d in upright), default=0.0)
        front = max((dot(d.centre, self.axis) for d in upright), default=0.0)
        stacks = []
        for d in sorted(upright, key=lambda d: -d.centre[1]):
            for stack in stacks:
                a, b = stack[0].centre, d.centre
                if math.hypot(a[0]-b[0], a[2]-b[2]) < 0.53*d.radius:
                    stack.append(d)
                    break
            else:
                stacks.append([d])
        self.columns = []
        for stack in stacks:
            d = stack[0]
            if len(stack) == 1 and d.centre[1] < self.low + 0.30 * self.height:
                d.role = 'bed'
            elif len(stack) == 1 and dot(d.centre, self.axis) < back + 0.12*(front-back):
                d.role = 'flue'
            else:
                for d in stack:
                    d.role, d.column = 'column', len(self.columns)
                self.columns.append(stack)
        for d in self.devices:
            if d.kind == 'aorus':
                d.role = 'card'
            elif d.kind == 'titan' and d.centre:
                d.role = 'heart'
            elif d.kind == 'cap' and d.centre:
                d.role = 'rim'
            elif d in fans and d.flat:
                d.role = 'chimney' if d.centre[1] > self.low + 0.5 * self.height else 'bed'
            elif d.role is None:
                d.role = 'loose'

    def _card_rows(self):
        # Where the graphics card has no positions, its three coals sample
        # the length between the bottom of the intake and the flue side.
        # The logos have a wider, quieter view of the same heat.
        # Every card a machine has, not the first alone: a second one's lights
        # have no place either.
        for card in self.devices:
            if card.role != 'card':
                continue
            for j, i in enumerate(card.indices):
                if self.points[i] is None:
                    q = mix(self.exhaust, self.inlet, (0.18, 0.48, 0.78, 0.45, 0.33)[min(j,4)])
                    self.points[i] = (q[0], self.low + (0.25 if j < 3 else 0.35)*self.height, q[2])

    def _rows(self):
        self.lanes = []
        self.frequencies = []
        for stack in self.columns:
            ys = [p.at[1] for d in stack for p in d.lights]
            foot, top = min(ys), max(ys)
            salt = sum(d.salt for d in stack) & 0x7FFFFFFF
            # Buoyant flame frequency scales as sqrt(g/H). Ember's
            # original pace is the one for a 400 mm stack. The taller
            # case naturally rolls over more slowly, even between gusts.
            self.frequencies.append(math.sqrt(400.0 / max(210.0, top-foot)))
            self.lanes.append((foot, max(top-foot, 1.0), salt, TAU * hashf(salt, 1),
                               math.dist(stack[-1].centre, self.inlet) / BED_SPEED))
        for d in self.devices:
            distance = math.dist(d.centre or self.mid, self.inlet)
            d.lag, d.delay = _lag(distance), distance / CASE_SPEED
            d.rows = []
            for i, light in zip(d.indices, d.lights):
                p = self.points[i]
                if d.role == 'loose':
                    d.rows.append((TAU * hashf(d.salt, i), 0.35 + 0.55*hashf(d.salt, 700+i)))
                    continue
                if d.role == 'card':
                    part = min(4, len(d.rows))
                    key = d.salt * 8 + part
                    distance = math.dist(p, self.inlet)
                    d.rows.append((part, _lag(distance), distance/CASE_SPEED,
                                   TAU/(4.5 + 9.5*hashf(key, 1)), TAU/(4.5 + 9.5*hashf(key, 2)),
                                   TAU*hashf(key, 3), TAU*hashf(key, 4)))
                    continue
                arm = sub(p, d.centre)
                inner = math.hypot(*arm) < 0.60*d.radius
                far = light.face < 0
                delta = sub(p, self.inlet)
                travel = math.hypot(*delta) / CASE_SPEED
                if d.role == 'bed':
                    d.rows.append(self.bed.row(p, float(inner), 0.06 if far else 0))
                elif d.role == 'column':
                    foot, span, salt, _, _ = self.lanes[d.column]
                    h = (p[1] - foot) / span
                    s = dot(arm, d.axis) / d.radius
                    # A buoyant sheet accelerates upwards. The time to a
                    # height in a linear velocity gradient is logarithmic.
                    # Nearby planes see the same folds, with a phase delay
                    # across the depth of the flame.
                    height = math.log1p(0.83*h) / math.log(1.83)
                    cross = (delta[0]*0.010 + delta[2]*0.013 - 0.52*far)
                    phases = tuple(-TAU*k*height + (1.0+0.61*j)*cross + 0.68*s
                                   for j, (k, _, _) in enumerate(LICKS))
                    core = CORE[0] + CORE[1]*(1-h) + CORE_DISC*inner - CORE_BACK*far
                    bank = BANK[0] + BANK[1]*(1-h)**1.5
                    d.rows.append((h, height, s, int(far), *phases, core-bank, bank,
                                   1.0/(SOFT*(1.0 + SOFT_TOP*h)), 0.05 + 0.12*(1-h), travel))
                elif d.role == 'flue':
                    angle = math.atan2(dot(arm, d.axis), arm[1])
                    base, gain, trail = FLUE_RINGS[2*inner + far]
                    d.rows.append((angle + trail, base, gain, not inner))
                elif d.role == 'chimney':
                    # The underside and its smaller hub ring share the ember
                    # carried out across them, with the heat lag between them.
                    u = dot(delta, self.axis)
                    v = self.axis[0]*delta[2] - self.axis[2]*delta[0]
                    d.rows.append((u/47.0, v/38.0, delta[1]/63.0, _lag(travel*CASE_SPEED), travel,
                                   0.06 if d.radius < 38 else 0.0))
                else:
                    # Project on the *round glass*, even after the PC turns.
                    # Angles on the two planes line up across the air gap.
                    if self.window:
                        v = sub(p, self.window.middle)
                        x, y = dot(v, self.window.right), dot(v, self.window.up)
                    else:
                        x, y = dot(arm, d.axis), arm[1]
                    r = math.hypot(x, y) or 1.0
                    d.rows.append((x/r, y/r, math.atan2(x, y), travel))

    def _lanes(self, k, m):
        got = m.columns.get(k)
        if got is not None:
            return got
        _, _, salt, dance, lag = self.lanes[k]
        b = bellows(m.t - lag, self.side)
        ratio = self.frequencies[k]
        d = tuple(ratio*x for x in m.dance)
        (_, t0), (_, t1), (_, t2) = TIP_DANCE
        (_, s0), (_, s1) = SWAY
        rest = TIP + TIP_BREATH*b
        w, top = _leap_at(m.t, salt, self.side)
        edges = []
        for q in (dance, dance-0.4):
            tip = rest + t0*math.sin(d[0] + q)
            tip += w * max(0.0, top - tip)
            edges.append(tip + t1*math.sin(d[1] + 1.7*q) + t2*math.sin(d[2] + 2.9*q))
        lean = s0*math.sin(d[3] + 1.3*dance) + s1*math.sin(d[4] + 2.3*dance)
        got = m.columns[k] = edges, lean, b, tuple(ratio*x for x in m.licks)
        return got

    def _column(self, d, m):
        edges, lean, b, (w0, w1, w2) = self._lanes(d.column, m)
        (_, _, a0), (_, _, a1), (_, _, a2) = LICKS
        sin = math.sin
        out = []
        for h, y, s, back, p0, p1, p2, span, bank, sharp, swell, lag in d.rows:
            r = m.roar(lag) if m.active else 0.0
            n = a0*sin(p0 + w0) + a1*sin(p1 + w1) + a2*sin(p2 + w2)
            # Ember's twin folds meet, pull apart and shed a tongue.
            bend = lean * (1.0 - 0.7*r)
            x = s - bend - 0.42*sin(w0 - 9.1*y + back*0.8 + 0.21*n)
            fold = abs(x) - (0.27 + 0.20*sin(w1 - 14.0*y + bend))
            seam = 1.0 / (1.0 + 13.0*fold*fold)
            q = (edges[back] + TIP_ROAR*r - POINT*x*x + LICK_REACH*n - h)*sharp
            burning = 0.5 + 0.5*q / (1.0 + abs(q))
            heat = (bank + (span - HOLLOW*x*x + 0.29*seam)*burning
                    + swell*b + LICK_GLOW*(1.0 + ROAR_LICK*r)*n + 0.085*seam)
            out.append(0.09 if heat < 0.09 - ROAR_HEAT*r else gold(heat + ROAR_HEAT*r))
        return out

    def _flue(self, d, m):
        b = m.response(d.lag)
        r = m.roar(d.delay)
        spin = (TAU * FLUE_DRAFT * 0.5*m.t + FLUE_BREATH*drive(m.t-d.lag, self.side)
                + FLUE_ROAR*(m.area - _area(m.age) + _area(m.age-d.delay))
                + TAU*hashf(d.salt, 9)) % TAU
        rise = ARM_RISE
        up, down = math.pi/rise, math.pi/(math.pi-rise)
        head = spin + rise
        lift = 0.12*b + 0.25*r
        cos, pi = math.cos, math.pi
        out = []
        curl = 0.24 * math.sin(m.glow[0])
        for angle, heat, gain, sharp in d.rows:
            behind = (head - angle + curl*cos(angle)) % pi
            if not sharp:
                arm = 0.5 + 0.5*cos(2.0 * (behind-rise))
            elif behind < rise:
                arm = 0.5 - 0.5*cos(up*behind)
            else:
                arm = (0.5 + 0.5*cos(down*(behind-rise)))**2
            out.append(gold(heat + gain*arm*(0.85 + 0.15*cos(angle-spin)) + lift))
        return out

    def _chimney(self, d, m):
        sin, (g, f) = math.sin, m.glow
        out = []
        for u, v, y, lag, delay, in_hub in d.rows:
            shimmer = 0.5 + 0.5*sin(u+g) * sin(v-0.38*f+1.3)
            curl = 0.5 + 0.5*sin(u + 1.7*g - 0.6*sin(v + f) + 0.7*y)
            h = 0.225 + 0.20*shimmer + 0.17*m.response(lag) + 0.34*curl**5 + 0.63*in_hub
            out.append(gold(h + (0.255*m.roar(delay) if m.active else 0.0)))
        return out

    def _glass(self, d, m):
        sin, cos = math.sin, math.cos
        b = m.response(d.lag)
        w0, w1, _ = m.licks
        deep = d.role == 'heart'
        # A meniscus of molten gold at the foot. Its two lips creep up the
        # glass in the hotter draw. A falling edge trails the leading lip.
        boil = 0.52 + 0.43*sin(0.81*m.flow) + 0.19*sin(1.31*m.t + 2.7)
        out = []
        for x, y, angle, delay in d.rows:
            r = m.roar(delay) if m.active else 0.0
            foot = 0.5 - 0.5*y
            lick = 0.6*sin(w0 - 3.6*y + 0.78*x) + 0.4*sin(w1 - 5.3*y + 2.1*x)
            rise = 0.5 + 0.5*sin(w0 - 4.3*y + 0.74*x + (0.65 if deep else 0.0))
            level = 0.13 + 0.39*boil + 0.23*b + 0.29*r + 0.15*x*sin(m.t*1.62)
            line = foot + level - 1.0 + 0.09*lick
            molten = 0.5 + line / math.sqrt(0.065 + 4.0*line*line)
            # The surface is brightest on its lifted edge. Unequal
            # reflections climb the two sides and close over the top.
            crest = 1.0/(1.0 + 96.0*line*line)
            if deep:
                h = (0.43 + 0.32*molten + 0.085*x + 0.095*lick + 0.10*b + 0.135*r
                     + 0.13*cos(2.0*angle - 0.9*m.flow) + 0.16*rise**4 + 0.095*crest)
            else:
                h = (0.235 + 0.28*foot + 0.24*molten + 0.09*b + 0.15*r + 0.085*lick
                     + 0.32*rise**5 + 0.23*crest)
            if h > 0.85:
                h = 0.85 + 0.15*math.tanh((h-0.85)/0.15)
            out.append(h)
        return out

    def _card(self, d, m):
        t, sin = m.t, math.sin
        g, _ = m.glow
        out = []
        for part, lag, delay, r1, r2, q1, q2 in d.rows:
            held = m.response(lag)
            r = m.roar(delay) if m.active else 0.0
            if part < 3:
                h = (CARD_COAL[part] + 0.115*sin(r1*t+q1) + 0.065*sin(r2*t+q2) + 0.04*sin(g+2.1*part)
                     + 0.22*held + 0.26*r)
                if h < 0.48:
                    h = 0.48 + 0.075*math.tanh((h-0.48)/0.075)
            elif part == 3:
                h = 0.60 + 0.04*sin(r1*t+q1) + 0.16*held + 0.20*r
            else:
                h = 0.34 + 0.04*sin(r1*t+q1) + 0.10*held + 0.12*r
            out.append(gold(h))
        return out

    def sample(self, m):
        m.coals = self.bed.heat(m)
        m.sparks = {}
        self._sparks(m)

    def paint(self, m, devices=None):
        self.sample(m)
        out = [None] * len(self.lights)
        points = m.sparks.get
        for d in self.devices:
            if devices is not None and d.name not in devices:
                continue
            if d.role == 'column':
                row = self._column(d, m)
            elif d.role == 'bed':
                row = [Bed.sample(r, m.coals, m) for r in d.rows]
            elif d.role == 'flue':
                row = self._flue(d, m)
            elif d.role == 'chimney':
                row = self._chimney(d, m)
            elif d.role in ('heart', 'rim'):
                row = self._glass(d, m)
            elif d.role == 'card':
                row = self._card(d, m)
            else:
                row = [0.43 + 0.17*math.sin(m.t*w+p) + 0.15*m.b + 0.25*m.R for p, w in d.rows]
            for i, heat in zip(d.indices, row):
                base, fleck = colour(heat), points(i)
                # Exposure blends two radiances in the same fire gamut.
                # Driving a dark LED up the steep red part of the fuel
                # curve instead makes the front of a fast spark jump.
                if fleck and fleck[1] > heat:
                    base = toward(base, colour(fleck[1]), 0.92*fleck[0])
                out[i] = base
        return out if devices is None else [c for c in out if c is not None]

    def _paths(self, extra, strips):
        """Streamlines constructed from this arrangement of lights. A spark
        doesn't know about fans, sticks or rings. It lights whatever grazes
        its trajectory. Some paths leave the column, others recirculate.
        """
        self.rising, self.escaping, self.caught = [], [], []
        self.crackle = [p.at for d in self.devices if d.role == 'bed' for p in d.lights]
        self.crackle += list(strips)
        self.grate = list(strips)
        flue = self.flue
        sticks = extra[len(strips):]
        chimney = [d.centre for d in self.roof]
        if not self.crackle and self.columns:
            self.crackle = [p.at for stack in self.columns for p in stack[-1].lights]
        if flue:
            # A particle joins the vortex tangentially and peels off after
            # one curl. Use the measured radius and plane of the exhaust.
            centre = flue.centre
            turn = []
            for j in range(9):
                a = TAU*(j/8 - 0.135)
                u = (0.72 + 0.16*math.sin(2.0*a)) * flue.radius
                p = _plus(centre, flue.axis, -u*math.cos(a))
                turn.append((p[0], p[1] + u*math.sin(a), p[2]))
        else:
            turn = []
        for k, stack in enumerate(self.columns):
            salt = self.lanes[k][2]
            bottom = stack[-1]
            rows = []
            for lane in range(6):
                a = TAU*lane/6 + TAU*hashf(salt, 27)
                p = _plus(bottom.centre, bottom.axis, 0.54*bottom.radius*math.sin(a))
                start = p[0], p[1]-0.94*bottom.radius, p[2]
                path = [start]
                for j, d in enumerate(reversed(stack)):
                    axis, radius = d.axis, d.radius
                    p = _plus(d.centre, axis, 0.48*radius*math.sin(a+2.37*j))
                    path.append(p)
                    q = _plus(d.centre, axis, 0.83*radius*math.sin(a+2.37*j+1.12))
                    path.append((q[0], q[1]+radius*0.96, q[2]))
                rows.append(Track(path, 480 + 106*hashf(salt, 101+lane), 224.0, 0.58))
                if lane < 2 and (turn or chimney or sticks):
                    # The column nearest the strip can catch its spray.
                    # Draw along the top return through the actual roof or
                    # between the upper memory contacts into the flue.
                    line = list(path)
                    if strips:
                        start = min(strips, key=lambda q: math.dist(q, path[0]))
                        line.insert(0, start)
                    if chimney:
                        if lane:
                            line.extend((p[0], p[1]+32.0, p[2]) for p in chimney)
                        else:
                            line.extend(chimney)
                    if sticks:
                        bank = sorted(sticks, key=lambda p: -dot(p, self.axis))
                        direction = 1.0 if lane else -1.0
                        centre = middle(bank)
                        line.extend((p[0], centre[1]+direction*(p[1]-centre[1]), p[2])
                                    for p in (bank[1], bank[-2]))
                    if turn:
                        line.extend(turn)
                    self.escaping.append(Track(line, 650.0, 431.0, 0.58))
            self.rising.append((salt, rows))
        # The tall case also sheds flakes from the card. Different coals
        # pass opposite sides of the cooler window on their way to the roof.
        if self.lip and self.card:
            lip = self.lip
            for i, index in enumerate(self.card.indices[:3]):
                start = self.points[index]
                across = self.window.right if self.window else lip.axis
                r = lip.radius * (1.05 if i != 1 else 0.91)
                end = lip.centre
                path = [start]
                for j in range(5):
                    a = math.pi * j / 4.0
                    q = _plus(end, across, (1 if i == 2 else -1) * r*math.sin(a))
                    path.append((q[0], q[1]-r*math.cos(a), q[2]))
                if self.roof:
                    # Carry the flake right through the blades and the hub
                    # above them. At the end of a path the spark is cold.
                    # Cooling it at the roof would lose the last reflection.
                    roof = min(self.roof, key=lambda d: math.dist(d.centre, path[-2]))
                    drift = (1.0 if i == 2 else -1.0) * roof.radius
                    path.append(_plus(roof.centre, across, 0.48*drift))
                    tip = _plus(roof.centre, across, -0.20*drift)
                    path.append((tip[0], self.high+105.0, tip[2]))
                else:
                    path.append((end[0], self.high+105.0, end[2]))
                self.caught.append(Track(path, 438.0, 242.0, 0.53))

    def _sparks(self, m):
        t, grid, light = m.t, self.grid, m.sparks
        for salt, paths in self.rising:
            for at, lane, energy, pair, drift in _jet_slots(math.floor(t), salt, self.side, m.chosen):
                age = t - at
                paths[lane].fly(grid, light, age, 0.95, energy, drift)
                if pair:
                    paths[lane].fly(grid, light, age-pair, 0.66, 0.83*energy, -0.87*drift)

        if self.crackle:
            # Clusters of short, connected flare-ups inside the cracks.
            slot = math.floor(t * 3.0)
            for n in range(slot-2, slot+1):
                chance, at, frac = _pop(n, self.salt)
                age = t - at
                if 0 < age < 0.46 and chance < 0.197 + 0.28*bellows(at, self.side) + 0.47*_boost(at, self.side, m.chosen):
                    p = self.crackle[int(frac * len(self.crackle))]
                    w = smooth(age/0.18) * smooth((0.46-age)/0.28)
                    grid.deposit(light, *p, 0.0, 0.0, 0.0, 0.87*w, 1.14 - 0.30*age)

        if self.caught:
            for at, k in _lift_slots(math.floor(t), self.salt, self.side, m.chosen):
                track = self.caught[k % len(self.caught)]
                age = t-at
                if -0.18 < age < 0.43:
                    # Glow of the freshly exposed face as a coal splits.
                    w = smooth((age+0.18)/0.23) * smooth((0.43-age)/0.38)
                    grid.deposit(light, *track.start, 0.0, 0.0, 0.0, 0.70*w, 1.07)
                track.fly(grid, light, age, 0.96)

        if self.escaping:
            # Some flurries draw a single exceptionally long line. Their
            # launch and landing share the same index even if the desk and
            # case are rendered by different workers.
            for n, at, which in self.escapes(t):
                track = self.escaping[which]
                age = t-at
                if self.grate and -0.28 < age < 0.54:
                    w = smooth((age+0.28)/0.31) * smooth((0.54-age)/0.51)
                    grid.deposit(light, *track.start, 0.0, 0.0, 0.0, 0.83*w, 1.14)
                track.fly(grid, light, age, 1.0, offset=3.0)
                track.fly(grid, light, t-at-0.14, 0.59, offset=-7.0)

    def escapes(self, t):
        if not self.escaping:
            return
        n = math.floor(t/11.0)
        for j in (n-1, n, n+1):
            if hashf(j, self.salt+501) < 0.78:
                at = 11.0*j + 5.0*hashf(j, self.salt+502)
                k = int(len(self.escaping) * hashf(j, self.salt+503))
                if -0.28 < t-at < self.escaping[k].life + 4.5:
                    yield j, at, k


@lru_cache(maxsize=128)
def _pop(n, salt):
    return hashf(n,salt+45), (n+hashf(n,salt+46))/3.0, hashf(n,salt+47)


def _boost(t, side, chosen):
    n = math.floor(t/ROAR_SLOT)
    return max(roar_shape(t - roar_start(n, side)), catch_at(t, chosen))


@lru_cache(maxsize=192)
def _jet_slots(second, salt, side, chosen):
    rows = []
    # The shutter sees up to 54 ms across either side of a slot boundary.
    for n in range(5*(second-4), 5*(second+1)+1):
        at = (n + hashf(n, salt+12)) * 0.2
        roar = _boost(at, side, chosen)
        rate = 0.38 * (1.0 + 1.5 * bellows(at, side)) + 1.92*roar
        if hashf(n, salt+11) < 0.2*rate:
            pair = 0.11 + 0.13*hashf(n,salt+17) if hashf(n,salt+16) < 0.35 else 0.0
            rows.append((at, int(6*hashf(n,salt+13)), 0.87 + 0.22*hashf(n,salt+14) + 0.12*roar,
                         pair, 3 + 11*hashf(n,salt+19)))
    return tuple(rows)


@lru_cache(maxsize=64)
def _lift_slots(second, salt, side, chosen):
    out = []
    for n in range(2*(second-3), 2*(second+1)+1):
        at = (n + hashf(n, salt+721))*0.5
        if hashf(n,salt+720) < 0.114 + 0.32*_boost(at, side, chosen):
            out.append((at, int(3 * hashf(n, salt+722))))
    return tuple(out)

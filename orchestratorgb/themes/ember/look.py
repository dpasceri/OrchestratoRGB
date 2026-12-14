"""Ember • two hearths in one room.

Keep Ember's low bed of broken coals, the folds of flame climbing out of it,
the bellows and the sudden roar. One hearth draws through a split in its front
strip and sheds sparks past the memory into a curling flue. The taller fire
has its own air, a row of coals on the card, a crucible around the cooler
window and a chimney that takes the sparks. The desk is a banked grate of
its own. A seam opens between the keys, a hot coal sits in the hand, the pad
and stand catch the light, and two threads of updraught climb the wall.
Only low sparks clear the glass and find their way into them. The wood
fire on the monitor and the volcano under the deck's glass burn on
their own. Both hearths catch when chosen. Only an occasional deep draw
raises both together and sends a gust across the glass.
"""
import math

from .. import room
from ..looks import PLACES, RING_ANGLE, hashf, spark_color, toward
from ..rig import Light
from .embers import Receivers, Track, Fall, smooth
from .field import (TAU, CATCH_S, CASE_SPEED, ROAR_SLOT, ROAR_SHAPE, Draft, bellows,
                    chosen_again, dot, drive, forward, gust_age, middle, mix, pressure,
                    roar_shape, roar_start, sub, unit)
from .fire import Hearth, Moment, CATCH, colour, Bed, _CINDERS, gold
from .wall import Glass


def _this_pc():
    """What only this PC's own Scene is made of: the engine's stage, the keyboard's pictures,
    the deck's keys and the desk's devices. Loaded when a Scene is first made and not before:
    a mapped PC loads this file for its Look and takes nothing of the twelve fans (rig.py)."""
    global kb_looks, stage, DECK_KEYS, lt100, mm700, nightsword, st100
    from .. import kb_looks, stage
    from ..anims import DECK_KEYS
    from ...devices import lt100, mm700, nightsword, st100


LOGO_LEAD = 0.6                 # s the logos are ahead of the fire's breath
LOGO_REST = 0.54                # their heat between breaths
LOGO_AIR = 0.50                 # what a full breath adds: to gold
LOGO_HOT = 1.3                  # their heat in a roar: white-hot
LOGO_CALL = 2.4                 # s before a roar begins that they start to climb
LOGO_HOLD = ROAR_SHAPE[0] + ROAR_SHAPE[1] + 1.5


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
        v = bellows(u - ago, 2) * weight
        if v > b:
            b = v
    n = math.floor((t + LOGO_CALL) / ROAR_SLOT)
    r = max(_logo_call(t - roar_start(n)), _logo_call(t - roar_start(n, 1)))
    if chosen is not None:
        c = (max(_logo_call(t - at - CATCH_S) for at in chosen) if type(chosen) is tuple
             else _logo_call(t - chosen - CATCH_S))
        if c > r:
            r = c
    heat = LOGO_REST + LOGO_AIR * b
    return heat + (LOGO_HOT - heat) * r if heat < LOGO_HOT else LOGO_HOT


def _exposed(heat, spark):
    c = colour(heat)
    if spark and spark[1] > heat:
        return toward(c, colour(spark[1]), 0.86*spark[0])
    return c


class Look:
    """Ember on the other PC. No mutable per-frame state, even when several
    workers request different devices at the same show second.
    """
    def __init__(self, lights):
        table = room.read()
        self.lights = tuple(lights)
        points = [v._replace(at=(room.place(v.at, table=table) or v.at)
                             if table and v.at is not None else v.at) for v in self.lights]
        window = room.screens(table, pc='second').get('cooler') if table else None
        self.fire = Hearth(points, 1, forward(table, 1), Draft(table).vents[1], window)

    def frame(self, t, devices=None, chosen=0.0):
        # rig supplies the real selection timestamp (or explicitly None).
        # A standalone show starts with Ember chosen at show zero.
        return self.fire.paint(Moment(t, chosen, 1), devices)


def _fans(fans, points):
    """Keep channel wiring and face information. Every position is on the
    stage the room uses. There is no private sketch or set of fan sizes.
    """
    lights = []
    for v in fans:
        ring = (0 if v.outer else 2) + int(v.back) if v.kind == 'qx' else int(not v.outer)
        first = (0, 12, 24, 30)[ring]
        lights.append(Light(f'fan-{v.fan}', v.kind, ring, v.index - first, points[v.i], -1 if v.back else 1))
    return lights


class Map:
    """Keep every measured spot of a zone, including the linked button
    lamps on the strip. A channel with several windows is one electrical
    output, so it samples the incident light across its whole footprint.
    """
    def __init__(self):
        _this_pc()
        self.table = room.read()
        self.draft = Draft(self.table)
        self.fans = stage.fan_lights()
        self.slots = room.slots(self.table, self.fans)
        self.spots = {}
        if self.table:
            for p in room.lights(self.table, 'this'):
                if p.get('at') and p.get('slot'):
                    self.spots[p['slot'], p['i']] = tuple(map(tuple, p.get('spots') or (p['at'],)))
        self.glass = room.screens(self.table).get('deck') if self.table else None
        self.centre = middle(self.slots['buf'])

    def at(self, slot, i, fallback=None):
        known = self.slots.get(slot, ())
        return (known[i] if i < len(known) and known[i] else fallback or self.centre)

    def all(self, slot, i, fallback=None):
        return self.spots.get((slot, i)) or (self.at(slot, i, fallback),)


class Scene:
    """The twelve fans, the glass of the case, and the banked fire on the desk."""
    palette = staticmethod(_CINDERS)
    RAM = ((0xFF, 0x28, 0x00), (0xFF, 0x8C, 0x00))          # the memory as it stands in ember: flame and amber (ram.py)

    def __init__(self):
        self.map = layout = Map()
        self.chosen = None
        self.again = False
        self.moment = None
        fans = _fans(layout.fans, layout.slots['buf'])
        vents = layout.draft.vents[0]
        inlet, flue = vents or (layout.centre, layout.centre)
        strip = [layout.all('strip', i, inlet) for i in range(15)]
        extra = []
        self.strip = []
        for points in strip:
            start = len(fans) + len(extra)
            self.strip.append(tuple(range(start, start+len(points))))
            extra.extend(points)
        strip_points = tuple(extra)
        self.sticks = []
        for k in range(2):
            stick = []
            for j in range(5):
                stick.append(len(fans) + len(extra))
                extra.append(layout.at(f'ram-{k}', j, mix(layout.centre, flue, 0.45)))
            self.sticks.append(stick)
        self.fire = fire = Hearth(fans, 0, forward(layout.table, 0), vents,
                                  extra=extra, strips=strip_points)
        self.cracks = {i: fire.bed.row(fire.points[i]) for row in self.strip for i in row}
        self.stick_rows = []
        for stick in self.sticks:
            row = []
            for i in stick:
                p = fire.points[i]
                u, y, z = sub(p, fire.inlet)
                row.append((i, y/24.0 + u/19.0 + z/27.0, u/31.0 - z/36.0,
                            math.dist(p, fire.inlet)/CASE_SPEED, (p[1]-fire.low)/fire.height))
            self.stick_rows.append(row)
        # The board's three slowly fading zones have no LEDs on the map.
        # Use the steady reflected heat of the cavity at the memory bank,
        # the hot end looking into the fire and the far end in the shade.
        centre = middle(extra[len(strip_points):])
        view = 1.0/(1.0 + (math.dist(centre, fire.inlet)/fire.height)**2)
        self.board = [colour(h + 0.09*view) for h in (0.46, 0.62, 0.78)]
        self._desk(layout)

    def chosen_again(self):
        self.again = True

    def render(self, frame, t, dt):
        show = frame.show
        if self.chosen is None:
            # A control snapshot is present on a real selection in engine.run.
            # A seek into a free-standing show has its selection at show zero.
            # No knob value, engine time or frame interval drives the fire.
            self.chosen = show if frame.dials else 0.0
        elif self.again:
            self.chosen = chosen_again(self.chosen, show)
        self.again = False
        m = Moment(show, self.chosen, 0)
        frame.buf[:] = self.fire.paint(m)
        self.moment = m   # publish once complete, also read by the case worker

    def _now(self, s):
        m = self.moment
        if m is None or m.t != s:
            m = Moment(s, self.chosen if self.chosen is not None else 0.0, 0)
            self.fire.sample(m)
        return m

    def render_case(self, s):
        """A split coal behind the intake. A pair of thin tongues in the
        hot return. Both receive the same moving embers as the fans.
        """
        m = self._now(s)
        g, f = m.glow
        tips = m.sparks.get
        strip = []
        for zones in self.strip:
            samples = [_exposed(0.085 + 0.845*Bed.sample(self.cracks[i], m.coals, m), tips(i)) for i in zones]
            strip.append(samples[0] if len(samples) == 1 else middle(samples))
        sticks = []
        for rows in self.stick_rows:
            row = []
            for i, phase, side, delay, y in rows:
                fold = 0.5 + 0.5*math.sin(1.24*g - phase + 0.72*math.sin(0.68*f + side))
                h = (0.30 + 0.20*(1-y) + 0.49*fold**3 + 0.15*m.response(round(delay*3.4,1))
                     + 0.225*m.roar(delay) + 0.035*math.sin(f+phase))
                row.append(_exposed(gold(h), tips(i)))
            sticks.append(row)
        return strip + [strip[-1]] * (64-len(strip)), sticks, list(self.board)

    def _desk(self, layout):
        """Put the apron of the hearth in the plane of the real keys.
        Source distances are computed in 3-D, including the broad zones.
        """
        self.keys = tuple(i for i, _, _ in kb_looks.KEYS)
        self.bar = tuple(i for i, _ in kb_looks.BAR)
        right = layout.glass.right if layout.glass else (0.0, 0.0, -1.0)
        up = layout.glass.up if layout.glass else (-1.0, 0.0, 0.0)
        origin = middle([layout.at('kb', i, PLACES['keys']) for i in self.keys])
        self.rows, self.where = {}, {}
        pane = Glass(layout.table)
        positions = []
        for slot, indices, fallback in (
                ('kb', self.keys + self.bar, PLACES['keys']),
                ('deck_keys', DECK_KEYS, PLACES['keys']), ('rings', range(8), PLACES['rings']),
                ('mouse', range(nightsword.LED_COUNT), PLACES['mouse']),
                ('stand', range(st100.LED_COUNT), PLACES['stand']),
                ('pad', range(mm700.LED_COUNT), PLACES['pad-edge']),
                ('towers', range(lt100.LED_COUNT), PLACES['keys'])):
            for i in indices:
                group = []
                self.where[slot, i] = layout.at(slot, i, fallback)
                for p in layout.all(slot, i, fallback):
                    a, b = dot(sub(p, origin), right), dot(sub(p, origin), up)
                    group.append((len(positions), a, b, a/48.0 + b/32.0, a/29.0 - b/53.0,
                                  *pane.light(p), layout.draft.paths(p)))
                    positions.append(p)
                self.rows[slot, i] = group
        self.ash = Receivers(positions, 39.0, 0.154)
        self.traces = []
        # Fine splits travel obliquely from the front banks to the metal
        # bar, across whatever keys currently lie on that short line.
        keys = [self.where['kb', i] for i in self.keys]
        bar = [self.where['kb', i] for i in self.bar]
        facing = sorted(keys, key=lambda p: dot(p, up))
        front = sorted(facing[:max(1,len(keys)//4)], key=lambda p: dot(p, right))
        rear = sorted(bar, key=lambda p: dot(p, right))
        wall = [self.where['towers', i] for i in range(lt100.LED_COUNT)]
        self.drift = Receivers(wall, 85.0, 0.124)
        plane = middle((wall[1], wall[lt100.PER_TOWER+1]))
        high = max(p[1] for p in wall)
        for n in range(11):
            a = front[min(len(front)-1, int(len(front)*(n+0.5)/11))]
            b = rear[round((len(rear)-1)*((n*5) % 11)/10)]
            point = mix(a, b, 0.5)
            knee = min(keys, key=lambda p: math.dist(p, point))
            path = Track((a, knee, b), 201.0, 117.0, 0.59)
            jets = pane.jets(n, b, middle(bar), right, up, plane, high)
            self.traces.append((path, path.influence(keys+bar), jets))
        # Flecks leave the back of the case in a cone about the flue.
        # The floor and the warm edge below it are the measured ones.
        floor = min(p[1] for p in layout.all('pad', mm700.RIGHT, PLACES['pad-edge']))
        self.drop = []
        self.landing = {(slot, i): layout.all(slot, i) for slot, indices in (
            ('pad', (mm700.EDGE, mm700.RIGHT)),
            ('mouse', (nightsword.FRONT, nightsword.SCROLL, nightsword.REAR))) for i in indices}
        for k, path in enumerate(self.fire.escaping):
            tilt = 0.48 + 0.68*hashf(k, 953)
            heading = unit((-self.fire.axis[0], 0, tilt))
            speed = 1500 + 480*hashf(k, 954)
            air = 385 + 260*hashf(k, 955)
            self.drop.append(Fall(path.finish, floor, heading, speed, air))
        self.towers = []
        for side in range(2):
            foot = side * lt100.PER_TOWER
            indices = range(foot+1, foot+lt100.PER_TOWER)
            bottom = self.where['towers', foot][1]
            span = max(1.0, max(self.where['towers', i][1] for i in indices) - bottom)
            rows = []
            for i in indices:
                y = self.where['towers', i][1] - bottom
                h = y / span
                # Material time in a rising plume with velocity v0 + a*y.
                tau = math.log1p((0.57 + 0.12*side) * y/(111.0 + 17*side)) / (0.57 + 0.12*side)
                rows.append((i, h, tau))
            self.towers.append((foot, rows))
        self.rings = []
        for e in range(2):
            pts = [self.where['rings', j+4*e] for j in range(4)]
            centre = middle(pts)
            for j, p in enumerate(pts):
                u = sub(p, centre)
                angle = math.atan2(dot(u, right), dot(u, up))/TAU % 1.0 if any(u) else RING_ANGLE[j]
                self.rings.append(angle)

    def _apron(self, frame):
        """Evaluate the independent grate once for the current show time."""
        m = self._now(frame.show)
        if hasattr(m, 'brand'):
            return m
        s = m.t
        m.brand = colour(logo_heat(s, m.chosen))
        m.wind = bellows(s, 2)
        m.age_air = gust_age(s)
        flow = 0.85*s + 0.90*drive(s, 2)
        m.g, m.f = TAU*flow/7.41, TAU*flow/4.83
        other = roar_shape(s - roar_start(math.floor(s/ROAR_SLOT), 1))
        m.near = 0.065 + 0.19*m.b + 0.32*m.R
        m.far = 0.065 + 0.19*bellows(s, 1) + 0.32*other
        m.ash, m.fall, m.after, m.wall = {}, {}, {}, {}
        for _, at, k in self.fire.escapes(s):
            age = s - at - self.fire.escaping[k].life
            if 0 < age < self.drop[k].contact + 1.8:
                m.fall = {key: self.drop[k].spill(points, age) for key, points in self.landing.items()}
        slot = math.floor(s / 3.3)
        for k in (slot-2, slot-1, slot, slot+1):
            if hashf(k, 0x3682) < 0.87:
                at = 3.3*k + hashf(k, 0x3683)*2.2
                trace, contacts, jets = self.traces[int(len(self.traces)*hashf(k, 0x3684))]
                trace.fly(self.ash, m.ash, s-at, 0.84)
                trace.fly(self.ash, m.ash, s-at-0.23, 0.43, 0.93, 5)
                if s-at > trace.life:
                    jet = jets[int(len(jets)*hashf(k, 0x3685))]
                    if jet:
                        jet.fly(self.drift, m.wall, s-at-trace.life, 0.97)
                # A little of the spark's energy stays in the grate.
                # Two-dimensional heat kernel with loss to the room.
                if 0 < s - at < trace.life + 2.25:
                    for index, delay, r2 in contacts:
                        age = s-at-delay
                        if 0.0 < age < 2.25:
                            area = 530.0 + 1140.0*age
                            glow = (177.0/area * math.exp(-r2/area - age/1.5)
                                    * smooth(age/0.21) * smooth((2.25-age)/0.55))
                            m.after[index] = m.after.get(index, 0.0) + glow
        return m

    @staticmethod
    def _spill(row, m):
        light = row[5]*m.near + row[6]*m.far
        if m.age_air is not None:
            light += 0.29*pressure(m.age_air, row[7])
        return light

    @staticmethod
    def _seam(row, m):
        _, u, v, p, q, _, _, _ = row
        s = math.sin
        a = p + 0.48*s(q + m.g*0.63) - 0.85*m.g
        b = q - 0.56*s(p - m.f*0.57) + 0.39*m.f
        # A vent where two pieces of char part. The narrow luminous
        # throat and broader corona bend around the same broken seam.
        split = s(a) + 0.48*s(b) + 0.16*s(v/14.0 - m.g*1.34)
        crack = 1.0 / (1.0 + 7.2 * split*split)
        pocket = 0.5 + 0.5*s(0.66*b - 0.67*a - m.f*0.93)
        return (0.29 + 0.52*crack + 0.11*s(1.2*b-a) + 0.064*s(u/13.0 + v/9.0 + m.f)
                + 0.135*pocket*pocket)

    def render_kb(self, frame, t, dt):
        m, kb = self._apron(frame), frame.kb
        for i in self.keys:
            row = self.rows['kb', i][0]
            base = self._seam(row, m)
            h = base + (0.11*m.wind + self._spill(row, m))*(0.20 + 0.87*base) + m.after.get(row[0], 0.0)
            kb[i] = _exposed(gold(h), m.ash.get(row[0]))
        for i in self.bar:
            row = self.rows['kb', i][0]
            lick = 0.5 + 0.5*math.sin(row[1]/41.0 - m.f + 0.61*math.sin(m.g+row[2]/26.0))
            h = 0.31 + 0.40*lick**2 + 0.17*m.wind + self._spill(row, m) + m.after.get(row[0], 0.0)
            kb[i] = _exposed(gold(h), m.ash.get(row[0]))
        kb[kb_looks.LOGO] = m.brand

    def render_mouse(self, frame, t, dt):
        """A coal cupped in the hand. A smaller open seam at the wheel."""
        m = self._apron(frame)
        for i in (nightsword.FRONT, nightsword.SCROLL, nightsword.REAR):
            total = 0.0
            rows = self.rows['mouse', i]
            for row in rows:
                _, u, v, p, q, _, _, _ = row
                pulse = math.sin(0.72*m.t - p + 0.47*math.sin(1.15*m.t+q))
                sweep = 0.5 + 0.5*math.sin(v/48 - 0.53*m.g + u/83)
                h = 0.39 + 0.12*pulse + 0.22*sweep**2 + 0.12*m.wind + self._spill(row, m)
                if i == nightsword.SCROLL:
                    h += 0.20 + 0.084*math.sin(m.f-0.7*p)
                total += min(1.0, h)
            frame.mouse[i] = colour(gold(total/len(rows) + 0.38*m.fall.get(('mouse', i), 0.0)))
        frame.mouse[nightsword.LOGO] = m.brand

    def render_pad(self, frame, t, dt):
        m = self._apron(frame)
        edges = {}
        for i in (mm700.EDGE, mm700.RIGHT):
            rows = self.rows['pad', i]
            total = 0.0
            for row in rows:
                pool = 0.5 + 0.5*math.sin(0.117*row[3] - 0.39*m.g + 0.57*math.sin(0.14*row[4]+0.36*m.f))
                total += 0.20*pool*pool + self._spill(row, m)
            edges[i] = 0.315 + 0.105*m.wind + total/len(rows)
        for i, heat in edges.items():
            frame.pad[i] = colour(gold(heat + 0.49*m.fall.get(('pad', i), 0.0)))
        frame.pad[mm700.LOGO] = m.brand

    def render_stand(self, frame, t, dt):
        m = self._apron(frame)
        for i in st100.BAND:
            row = self.rows['stand', i][0]
            rib = 0.5 + 0.5*math.sin(0.62*row[3] + 0.69*m.g + 0.71*math.sin(row[4] - m.f*0.41))
            h = 0.29 + 0.37*rib**3 + 0.095*m.wind + self._spill(row, m)
            frame.stand[i] = colour(min(0.93, h))
        frame.stand[st100.LOGO] = m.brand

    def render_towers(self, frame, t, dt):
        """Wall wash from two independent flues. An ember thins, climbs
        faster as the air entrains it, and fades back into dark red ash.
        """
        m, out = self._apron(frame), frame.towers
        sin = math.sin
        for side, (foot, rows) in enumerate(self.towers):
            exposure = self.rows['towers', foot]
            pool = sum(self._spill(row, m) for row in exposure) / len(exposure)
            v = 0.88 + 0.16*side
            phase = 3.97*side
            time = m.t*v + phase
            b = 0.5 + 0.5*sin(0.89*time + 0.94*sin(0.42*time))
            out[foot] = _exposed(min(0.97, 0.38 + 0.34*b**2 + 0.09*m.wind + pool), m.wall.get(foot))
            slot = math.floor(time/3.65)
            flecks = []
            for n in (slot-1, slot):
                if hashf(n, 710+side) < 0.77:
                    age = time - n*3.65 - 1.27*hashf(n, 720+side)
                    if 0 < age < 3.0:
                        flecks.append(age)
            for i, h, lag in rows:
                u = time - lag
                billow = 0.5 + 0.5*sin(2.38*u + 1.15*sin(0.87*u) - 0.53*sin(m.t+phase))
                tip = 0.49 + 0.20*sin(0.87*u + 0.87*sin(0.42*u)) + 0.16*sin(1.62*u+phase)
                q = (tip + 0.13*billow - h) * 5.7
                flame = 0.5 + 0.5*q/(1.0+abs(q))
                shade = self._spill(self.rows['towers', i][0], m)
                heat = 0.18 + 0.13*(1-h) + 0.36*flame + 0.155*billow**2 + 0.067*m.wind + shade
                for age in flecks:
                    d = (age - lag) / 0.34
                    if -1.0 < d < 1.0:
                        heat += 0.38*smooth(age/0.30)*smooth((3.0-age)/0.56)*(1.0-d*d)**3
                out[i] = _exposed(gold(heat), m.wall.get(i))

    def render_deck(self, frame, t, dt):
        m = self._apron(frame)
        for key in DECK_KEYS:
            row = self.rows['deck_keys', key][0]
            h = 0.13 + 0.91*self._seam(row, m) + 0.12*m.wind + self._spill(row, m)
            frame.deck_keys[key] = colour(min(0.99, h))

    def render_rings(self, frame, t, dt, dials):
        """Ember's two pockets. A knob draws the heat under the fingertip.
        Its press runs both ways round the lip. Only the rings read input.
        """
        m = self._apron(frame)
        for i, a in enumerate(self.rings):
            e = i // 4
            dial = dials[e] if e < len(dials) else None
            row = self.rows['rings', i][0]
            stir = dial.stir if dial else 0.0
            low = 0.5 - 0.5*math.cos(TAU*a + 0.78*math.sin(m.g+e*2.6))
            heat = (0.17 + 0.37*low + 0.42*self._seam(row, m)
                    + 0.13*m.wind + self._spill(row, m))
            col = colour(min(1.0, heat) + 0.30*stir)
            if dial is not None:
                head, trail = dial.ride(a)
                if trail > 0.0:
                    col = toward(col, spark_color(0.70 + 0.19*stir), 0.8*trail)
                if head > 0.0:
                    col = toward(col, spark_color(1.05 + 0.2*stir), head)
                pop = dial.pressed
                if pop is not None and 0.0 <= pop < 1.03:
                    d = abs((a - dial.angle + 0.5) % 1.0 - 0.5)
                    age = pop - 0.36*d
                    w = 0.94*smooth(age/0.14)*(1.0-pop/1.03)**1.5
                    col = toward(col, spark_color(1.3-0.9*pop/1.03), w)
            frame.rings[i] = col

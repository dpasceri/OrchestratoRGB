"""Ember: a wood fire burning behind the gauges' glass.

The flames are two scrolling fields of tall noise cells, thresholded by how
far the fire reaches at each column, so tongues lick up, sway and tear off at
the tips; they run through the ember palette and throw their own soft light
up the room. The fire stands tallest in the gap between the gauges and in the
corners (the bare parts of the screen) and stays low behind the gauges'
labels, so through the frosted glass it reads as a warm glow. A slow,
irregular breath (the bellows) swells it; a hot bed of coals breathes along
the floor. Sparks rise on a shared turbulent draft, smeared a little along
their travel like a camera's shutter, cooling white-hot -> gold -> red
before they wink out; big slow embers and a few out-of-focus ones drift in
front; and every few seconds a coal pops: the fire flares there and throws a
flurry of sparks.

Cost: the soft light (flames, firelight) is composed at half size and scaled
up once; the sparks are cached sprites, drawn at 4x and scaled down. All
randomness comes from the backdrop's own Random, so the fan scenes' draws
from the module-level one stay as they were.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ..anims import Ember as _FanEmber, spark_color as _spark_color
from ...engine.stretch import nearest

W, H = 720, 384
K = 2                         # the soft light is composed at half size, then scaled up
LW, LH = W // K, H // K       # 360 x 192
FH = 120                      # rows of fire at the bottom of the light canvas
FY = LH - FH
TWO_PI = 2 * math.pi
MID = 360                     # the gap between the gauges
HZ = 18                       # the LCD's frame rate
SWAY = 8                      # the flames sway up to this many light-canvas px


def _stops(stops, v):
    for (v0, c0), (v1, c1) in zip(stops, stops[1:]):
        if v <= v1:
            f = (v - v0) / (v1 - v0) if v1 > v0 else 0.0
            return [a + (b - a) * f for a, b in zip(c0, c1)]
    return list(stops[-1][1])


def _luts(stops, curve=lambda i: i / 255):
    """Three 256-entry LUTs (r, g, b): index -> curve -> color stops."""
    out = ([], [], [])
    for i in range(256):
        for lut, x in zip(out, _stops(stops, max(0.0, min(1.0, curve(i))))):
            lut.append(max(0, min(255, round(x))))
    return out


FIRE = [(0.00, (0, 0, 0)), (0.12, (30, 2, 0)), (0.30, (130, 8, 0)),
        (0.48, (232, 40, 0)), (0.66, (255, 100, 4)), (0.82, (255, 158, 24)),
        (0.93, (255, 206, 92)), (1.00, (255, 236, 170))]


def _tile_noise(rng, w, h, octaves):
    """Seamlessly tiling value noise, w x h, L mode, contrast-stretched.
    octaves: [(cells across, cells down, weight)] with w, h multiples of the cells."""
    acc = Image.new("L", (w, h))
    total = 0.0
    for cx, cy, weight in octaves:
        grid = Image.new("L", (cx, cy))
        grid.putdata([rng.randrange(256) for _ in range(cx * cy)])
        big = Image.new("L", (cx * 3, cy * 3))
        for i in range(3):
            for j in range(3):
                big.paste(grid, (i * cx, j * cy))
        layer = big.resize((w * 3, h * 3), Image.BICUBIC).crop((w, h, 2 * w, 2 * h))
        total += weight
        acc = Image.blend(acc, layer, weight / total)
    lo, hi = acc.getextrema()
    return acc.point(lambda v: round(255 * (v - lo) / max(1, hi - lo)))


def _doubled(img, margin=0):
    """The tile twice across and down (plus margin columns), so any
    tile-sized window crops in one go."""
    w, h = img.size
    out = Image.new(img.mode, (2 * w + margin, 2 * h))
    for i in range(3):
        for j in range(2):
            out.paste(img, (i * w, j * h))
    return out


def _column(values, width, mode="L"):
    col = Image.new(mode, (1, len(values)))
    col.putdata(values)
    return nearest(col, (width, len(values)))


def _disc(S, c, r, fill=255):
    m = Image.new("L", (S, S))
    ImageDraw.Draw(m).ellipse((c - r, c - r, c + r, c + r), fill=fill)
    return m


def _spark(radius, k=4):
    """A spark as (glow, core) masks: a tight glow in a faint wide halo, and
    the small hot core that sits in it."""
    n = int(radius * 10 + 13) | 1
    S = n * k
    c = S / 2
    r = radius * k
    core = _disc(S, c, r)
    tight = _disc(S, c, r * 1.6).filter(ImageFilter.GaussianBlur(r * 1.1 + k))
    wide = _disc(S, c, r * 2.5).filter(ImageFilter.GaussianBlur(r * 2.4 + 2 * k))
    glow = ImageChops.lighter(tight.point(lambda v: min(255, v * 1.6)), wide.point(lambda v: v * 0.42))
    glow = ImageChops.lighter(glow, core)
    core = core.filter(ImageFilter.GaussianBlur(k * 0.3))
    return glow.resize((n, n), Image.LANCZOS), core.resize((n, n), Image.LANCZOS)


def _streak(length, angle, k=4):
    """A spark smeared over one frame's travel, as (glow, core) masks: a
    tapered line, brightest at its head, pointing along angle (degrees,
    screen coordinates), in a soft glow."""
    n = int(length + 16) | 1
    S = n * k
    c = S / 2
    m = Image.new("L", (S, S))
    d = ImageDraw.Draw(m)
    steps = max(8, int(length * 3))
    for j in range(steps + 1):
        s = j / steps                      # 0 tail .. 1 head
        x = c + (s - 0.5) * length * k
        r = (0.35 + 0.75 * s) * k
        d.ellipse((x - r, c - r, x + r, c + r), fill=int(40 + 215 * s ** 1.3))
    m = m.rotate(-angle, Image.BICUBIC)
    core = m.filter(ImageFilter.GaussianBlur(0.3 * k)).resize((n, n), Image.LANCZOS)
    glow = m.filter(ImageFilter.GaussianBlur(1.8 * k)).resize((n, n), Image.LANCZOS)
    glow = ImageChops.lighter(glow.point(lambda v: min(255, v * 3)), core)
    hi = core.getextrema()[1]
    return glow, core.point(lambda v: min(255, v * 255 // max(1, hi)))


def _bokeh(radius, k=4):
    """An out-of-focus ember: a soft round light, flat across its middle,
    melting away at the edge."""
    n = int(radius * 3 + 6) | 1
    S = n * k
    c = S / 2
    m = _disc(S, c, radius * k * 0.9).filter(ImageFilter.GaussianBlur(radius * k * 0.3))
    hi = m.getextrema()[1]
    return m.point(lambda v: v * 255 // max(1, hi)).resize((n, n), Image.LANCZOS)


def _flare(radius, k=2):
    """A wide soft light (a pop's flare)."""
    n = int(radius * 2) | 1
    S = n * k
    c = S / 2
    m = _disc(S, c, radius * k * 0.3).filter(ImageFilter.GaussianBlur(radius * k * 0.28))
    hi = m.getextrema()[1]
    m = m.point(lambda v: v * 255 // max(1, hi))
    return m.resize((n, n), Image.LANCZOS)


class _Masks:
    """Sprite masks at quantized opacity, built on first use (a few MB at
    most; the cap is only a backstop)."""
    LEVELS = 24
    CAP = 2600

    def __init__(self):
        self.cache = {}

    def get(self, key, base, level):
        m = self.cache.get((key, level))
        if m is None:
            if len(self.cache) >= self.CAP:
                self.cache.clear()
            f = level / self.LEVELS
            m = base if level >= self.LEVELS else base.point(lambda v: int(v * f))
            self.cache[(key, level)] = m
        return m


def _add_sprite(img, rgb_mask, color, level, cx, cy):
    """Add a sprite's light to img (not paint over it): rgb_mask is the
    sprite as a white RGB image, color scaled by level 0..1, centered at (cx, cy)."""
    w, h = rgb_mask.size
    x0, y0 = round(cx - w / 2), round(cy - h / 2)
    box = (max(0, x0), max(0, y0), min(img.width, x0 + w), min(img.height, y0 + h))
    if box[0] >= box[2] or box[1] >= box[3]:
        return
    sub = rgb_mask.crop((box[0] - x0, box[1] - y0, box[2] - x0, box[3] - y0))
    tint = Image.new("RGB", sub.size, tuple(int(c * level) for c in color))
    img.paste(ImageChops.add(img.crop(box), ImageChops.multiply(sub, tint)), box)


_HEAT = [tuple(int(c) for c in _spark_color(i / 100)) for i in range(161)]


def spark_color(heat):
    """The ember palette continued to white-hot (anims.spark_color), as a table."""
    return _HEAT[max(0, min(160, int(heat * 100)))]


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


class Backdrop:
    STREAK_ANGLES = 24
    STREAK_LENGTHS = (4, 6, 8, 11, 14, 18, 24)
    SPARK_RADII = (0.7, 0.9, 1.1, 1.4, 1.8, 2.3)
    BOKEH_RADII = (6, 8, 10, 13, 16)
    SHUTTER = 1.6 / HZ

    def __init__(self):
        rng = self.rng = random.Random(0xE3BE5)
        # the dark room: near-black at the top, banked red at the floor
        self.base = _column([tuple(round(c) for c in _stops(
            [(0.0, (3, 1, 1)), (0.5, (6, 2, 1)), (0.85, (16, 3, 1)), (1.0, (28, 5, 1))], y / (LH - 1)))
            for y in range(LH)], LW, "RGB")
        # flames: two scrolling noise fields of tall cells, thresholded by the
        # flames' reach, so tongues lick up and tear off at the tips
        self.noise_a = _doubled(_tile_noise(rng, LW, 240, [(30, 4, 1.0), (60, 10, 0.5), (120, 24, 0.25)]),
                                2 * SWAY)
        self.noise_b = _doubled(_tile_noise(rng, LW, 240, [(20, 4, 1.0), (40, 8, 0.5), (90, 20, 0.25)]),
                                2 * SWAY)
        # height above the floor per fire row, x2 (subtracted from 2 x the reach)
        self.yfloor = _column([min(255, 2 * (FH - 1 - y)) for y in range(FH)], LW)
        # the bed of the fire: a hot band along the floor...
        self.floor = _column([round(255 * max(0.0, 1 - (FH - 1 - y) / 14) ** 1.5) for y in range(FH)], LW)
        # ...breathing in patches that drift along it
        self.coals = _doubled(_tile_noise(rng, 180, 60, [(9, 3, 1.0), (18, 6, 0.4)]))
        self.fire_luts = _luts(FIRE, lambda i: i * 1.1 / 255)
        # sprites
        self.spark_masks = {r: _spark(r) for r in self.SPARK_RADII}
        self.bokeh_masks = {r: _bokeh(r).convert("RGB") for r in self.BOKEH_RADII}
        self.streaks = {(a, n): _streak(n, a * 360 / self.STREAK_ANGLES)
                        for a in range(self.STREAK_ANGLES) for n in self.STREAK_LENGTHS}
        self.flare = _flare(52).convert("RGB")
        self.masks = _Masks()
        self.light_luts = {}
        self.sparks = []
        self.embers = []
        self.pops = []
        self.last = None
        self.next_pop = rng.uniform(1.5, 4.0)

    # -- the fire's slow moods ----------------------------------------------
    bellows = staticmethod(_FanEmber.bellows)    # the fans' breath, so both swell together

    @staticmethod
    def flicker(t):
        return (0.5 * math.sin(TWO_PI * 1.9 * t) + 0.3 * math.sin(TWO_PI * 3.1 * t + 1.3)
                + 0.2 * math.sin(TWO_PI * 4.7 * t + 0.4))

    @staticmethod
    def wind(t):
        return 10 * math.sin(t / 9.0) + 6 * math.sin(t / 4.3 + 1.0)

    def heights(self, t, b):
        """The flames' reach per column of the light canvas, rows x 2, 90 samples:
        low behind the gauges' labels, tall in the gap and the corners."""
        out = []
        pops = [(p[0] / K, p[3]) for p in self.pops]
        for i in range(90):
            x = i * 4 + 2                                   # light-canvas column
            mid = math.exp(-((x - MID / K) / 28) ** 2)
            edge = math.exp(-(x / 44) ** 2) + math.exp(-((LW - x) / 44) ** 2)
            h = (10 + 62 * mid + 26 * edge
                 + 6 * math.sin(0.045 * x - 0.7 * t + 1.0)
                 + 4 * math.sin(0.11 * x + 1.3 * t)
                 + 8 * mid * math.sin(2.3 * t + 0.5) * math.sin(0.9 * t)
                 + (8 + 16 * mid + 8 * edge) * b)
            for px, env in pops:
                h += 26 * env * math.exp(-((x - px) / 16) ** 2)
            out.append(max(0, min(255, round((h + 24) * 2))))
        return out

    # 2 x rows below the flames' reach -> how much of the noise survives
    _shape_lut = [min(255, round(255 * (v / 120) ** 0.8)) for v in range(256)]
    _contrast_lut = [max(0, min(255, round(128 + (v - 128) * 1.6))) for v in range(256)]
    _coal_lut = [round(14 + 62 * (v / 255) ** 1.5) for v in range(256)]

    def render(self, t):
        dt = 0.0 if self.last is None else max(0.0, min(0.2, t - self.last))
        self.last = t
        b = self.bellows(t)
        fl = self.flicker(t)
        self._pops(t, dt)
        canvas = self.base.copy()

        # -- the flames (light canvas) --
        hrow = Image.new("L", (90, 1))
        hrow.putdata(self.heights(t, b))
        reach = nearest(hrow.resize((LW, 1), Image.BILINEAR), (LW, FH))
        shape = ImageChops.subtract(reach, self.yfloor).point(self._shape_lut)
        ya, xa = int(t * 21) % 240, int(t * 4) % 360
        yb, xb = int(t * 32) % 240, int(-t * 5) % 360
        n = ImageChops.add(self.noise_a.crop((xa, ya, xa + LW + 2 * SWAY, ya + FH)),
                           self.noise_b.crop((xb, yb, xb + LW + 2 * SWAY, yb + FH)), 2.0)
        n = n.point(self._contrast_lut)
        n = n.transform((LW, FH), Image.MESH, self._sway(t), Image.NEAREST)
        cx = int(t * 6) % 180
        coals = self.coals.crop((cx, 0, cx + 90, 1)).resize((LW, 1), Image.BILINEAR)
        coals = nearest(coals.point(self._coal_lut), (LW, FH))
        heat = ImageChops.add(ImageChops.add(n, shape, 1.0, -255), ImageChops.multiply(self.floor, coals))
        fire = Image.merge("RGB", tuple(heat.point(lut) for lut in self.fire_luts))

        # firelight: the flames' own light, wide and soft, breathing
        small = Image.new("L", (45, 24))
        small.paste(heat.resize((45, FH // 8), Image.BOX), (0, 24 - FH // 8))
        small = small.filter(ImageFilter.GaussianBlur(2.6)).resize((LW, LH), Image.BILINEAR)
        light = Image.merge("RGB", tuple(small.point(lut) for lut in self._light_luts(b, fl)))
        canvas = ImageChops.add(canvas, light)
        canvas.paste(ImageChops.add(canvas.crop((0, FY, LW, LH)), fire), (0, FY))

        # scaled up: the dark room above the fire is smooth enough for the
        # cheap way, the flames get the smooth one
        frame = nearest(canvas.crop((0, 0, LW, FY)), (W, FY * K))
        frame = frame.crop((0, 0, W, H))
        frame.paste(canvas.crop((0, FY, LW, LH)).resize((W, FH * K), Image.BILINEAR), (0, FY * K))

        # -- full resolution: flares, out-of-focus embers, sparks --
        for p in self.pops:
            if p[3] > 0.01:
                _add_sprite(frame, self.flare, (255, 132, 32), p[3], p[0], p[1] + 10)
        self._embers(frame, t, dt)
        self._sparks(frame, t, dt, b)
        return frame

    def _light_luts(self, b, fl):
        """The firelight's tint, scaled by the fire's breath (cached in 1 % steps)."""
        g = round(100 * (0.85 + 0.25 * b + 0.06 * fl))
        luts = self.light_luts.get(g)
        if luts is None:
            luts = self.light_luts[g] = tuple([min(255, int(v * k * g / 100)) for v in range(256)]
                                              for k in (1.25, 0.30, 0.04))
        return luts

    @staticmethod
    def _sway(t):
        """Mesh for a sideways ripple travelling up the flames, stronger higher up."""
        data = []
        rows = 10
        step = FH // rows

        def dx(k):
            y = k * step
            up = (FH - y) / FH
            return SWAY + up * up * (4.0 * math.sin(0.11 * y + 2.2 * t)
                                     + 2.0 * math.sin(0.23 * y - 3.1 * t + 1))
        for k in range(rows):
            y0, y1 = k * step, (k + 1) * step
            d0, d1 = dx(k), dx(k + 1)
            data.append(((0, y0, LW, y1), (d0, y0, d1, y1, LW + d1, y1, LW + d0, y0)))
        return data

    # -- pops: a coal bursts, the fire flares there and throws sparks -----------
    def _pops(self, t, dt):
        r = self.rng
        self.next_pop -= dt
        if self.next_pop <= 0:
            self.next_pop = r.uniform(3.5, 8.5)
            u = r.random()
            x = (MID + r.gauss(0, 20) if u < 0.6 else r.uniform(20, 80) if u < 0.8
                 else r.uniform(640, 700))
            lean = 0 if abs(x - MID) < 100 else (-12 if x < MID else 12)     # corners: up the edge
            y = r.uniform(352, 370)
            self.pops.append([x, y, 0.0, 0.0])
            for _ in range(r.randint(16, 24)):
                a = math.radians(-90 + lean + r.gauss(0, 24))
                v = r.uniform(200, 420) * r.uniform(0.6, 1.0)
                self._spawn(x + r.uniform(-9, 9), y - r.uniform(0, 12), v * math.cos(a), v * math.sin(a),
                            r.uniform(1.12, 1.28), r.uniform(2.6, 5.0), drag=0.55,
                            radius=r.choice(self.SPARK_RADII[1:5]), delay=r.uniform(0.0, 0.3) ** 1.5 * 1.6)
        keep = []
        for p in self.pops:
            p[2] += dt
            age = p[2]
            if age < 1.6:
                keep.append(p)
                p[3] = _smooth(age / 0.2) if age < 0.2 else math.exp(-(age - 0.2) / 0.28)
        self.pops = keep

    # -- bokeh: big out-of-focus embers drifting in front -----------------------
    def _embers(self, img, t, dt):
        r = self.rng
        if len(self.embers) < 4 and r.random() < 0.4 * dt:
            u = r.random()
            x = (MID + r.gauss(0, 25) if u < 0.35 else r.uniform(0, 100) if u < 0.65
                 else r.uniform(620, 720) if u < 0.95 else r.uniform(0, 720))
            self.embers.append([x, r.uniform(160, 330), r.uniform(-6, 6), -r.uniform(9, 20),
                                0.0, r.uniform(6.0, 11.0), r.choice(self.BOKEH_RADII),
                                r.uniform(0.5, 0.75), r.uniform(0.62, 0.8), r.uniform(0, TWO_PI)])
        wind = self.wind(t)
        keep = []
        for e in self.embers:
            e[4] += dt
            p = e[4] / e[5]
            if p >= 1.0:
                continue
            keep.append(e)
            e[0] += (e[2] + 0.5 * wind + 6 * math.sin(0.8 * e[4] + e[9])) * dt
            e[1] += e[3] * dt
            env = _smooth(p / 0.3) * (1 - _smooth((p - 0.6) / 0.4)) * e[7]
            if env > 0.01:
                _add_sprite(img, self.bokeh_masks[e[6]], spark_color(e[8] * (1 - 0.15 * p)), env, e[0], e[1])
        self.embers = keep

    # -- sparks -------------------------------------------------------------------
    def _spawn(self, x, y, vx, vy, heat, life, drag=1.6, radius=None, lift=40.0, delay=0.0):
        r = self.rng
        self.sparks.append([x, y, vx, vy, -delay, life, heat,
                            radius or r.choice(self.SPARK_RADII[:4]),
                            r.uniform(0, TWO_PI), r.uniform(0.4, 1.2), r.uniform(4, 12), drag,
                            r.uniform(0, TWO_PI), lift])

    def _sparks(self, img, t, dt, b):
        r = self.rng
        if r.random() < 9.0 * (1 + 1.2 * b) * dt and len(self.sparks) < 72:
            u = r.random()
            x = (MID + r.gauss(0, 26) if u < 0.4 else r.uniform(0, 100) if u < 0.55
                 else r.uniform(620, 720) if u < 0.7 else r.uniform(0, 720))
            self._spawn(x, r.uniform(320, 375), r.uniform(-12, 12), -r.uniform(40, 90),
                        r.uniform(1.05, 1.3), r.uniform(3.0, 7.5))
        if r.random() < 0.9 * dt and len(self.sparks) < 72:      # a big slow ember
            x = (MID + r.gauss(0, 30) if r.random() < 0.5
                 else r.choice((r.uniform(0, 110), r.uniform(610, 720))))
            self._spawn(x, r.uniform(300, 370), r.uniform(-8, 8), -r.uniform(25, 45),
                        r.uniform(1.0, 1.2), r.uniform(6.0, 9.0), radius=r.choice(self.SPARK_RADII[4:]),
                        lift=24.0)
        wind = self.wind(t)
        keep = []
        for s in self.sparks:
            x, y, vx, vy, age, life, heat0, rad, ph, wf, wa, tau, tw, lift = s
            age += dt
            p = age / life
            if p >= 1.0 or y < -30 or not -30 < x < W + 30:
                continue
            keep.append(s)
            if age < 0:                                     # a pop's straggler, not out yet
                s[4] = age
                continue
            drag = math.exp(-dt / tau)
            vx *= drag
            vy = vy * drag - lift * dt                     # buoyancy
            # the air: a slow flow everyone shares, plus each spark's own flutter
            air = (wind + 12 * math.sin(0.017 * y + 0.8 * t + 0.004 * x)
                   + 7 * math.sin(0.043 * y - 1.6 * t + 0.011 * x + 2.0)
                   + wa * math.sin(wf * TWO_PI * age + ph))
            ux = vx + air
            x += ux * dt
            y += vy * dt
            s[0], s[1], s[2], s[3], s[4] = x, y, vx, vy, age
            heat = heat0 * (1 - 0.62 * p ** 1.3)
            env = _smooth(age / 0.2) * (1 - _smooth((p - 0.62) / 0.38))
            env *= 0.8 + 0.2 * math.sin(9 * age + tw)       # tumbling
            level = round(env * _Masks.LEVELS)
            if level <= 0:
                continue
            # smeared over a little more than one frame's travel, like a camera's shutter
            fx, fy = ux * self.SHUTTER, vy * self.SHUTTER
            travel = math.hypot(fx, fy)
            if travel > 4.0:
                n = min(self.STREAK_LENGTHS, key=lambda L: abs(L - travel))
                a = round(math.degrees(math.atan2(fy, fx)) / 360 * self.STREAK_ANGLES) % self.STREAK_ANGLES
                level = max(4, level // 4 * 4)                    # fewer streak variants
                glow, core = self.streaks[(a, n)]
                m = self.masks.get(('s', a, n), glow, level)
                k = n / travel / 2
                ox, oy = round(x - fx * k - m.width / 2), round(y - fy * k - m.height / 2)
                img.paste(spark_color(heat - 0.3), (ox, oy), m)
                img.paste(spark_color(heat + 0.12), (ox, oy), self.masks.get(('sc', a, n), core, level))
            else:
                glow, core = self.spark_masks[rad]
                m = self.masks.get(('g', rad), glow, level)
                ox, oy = round(x - m.width / 2), round(y - m.height / 2)
                img.paste(spark_color(heat - 0.25), (ox, oy), m)
                if rad >= 1.0:                                  # small ones: the glow's core will do
                    img.paste(spark_color(heat + 0.3), (ox, oy), self.masks.get(('c', rad), core, level))
        self.sparks = keep

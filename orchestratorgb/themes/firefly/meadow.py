"""The meadow of firefly's deck screen as it is drawn: a summer night seen through the gauges' glass.
backdrop.py is what the deck takes: this meadow, its grain fixed to the glass and every
moment of it asked by the time alone.

Back to front: a deep navy sky that warms to teal at the horizon, a faint
milky way and a field of stars (the ones in the open twinkle), a crescent
moon top-left (where the gauges' gloss says the light comes from) that a
moonlit cloud drifts across now and then, a rare shooting star along the top,
a dark treeline with mist drifting at its foot, and meadow grass along the
bottom, swaying in slow gusts that roll across the screen.

Over the meadow live 36 fireflies at three depths: tiny ones by the trees,
mid ones in and over the grass, and a few close to the glass, big and soft.
Each flashes on its own clock (a soft glow with a little upward swoop) and
its light washes the meadow around it. Every flash nudges the others' clocks
once its light reaches them: a late firefly hurries, an early one holds back
(pulse-coupled oscillators, -eps * sin(2 pi phase), as on the fans). The
coupling comes and goes over 80 s, so the meadow drifts from scattered
twinkling into clusters, then waves of light rolling out across the screen
in unison from wherever the first firefly of each happens to be, then apart
again. Nothing is scripted, and the fireflies' clocks drift so a different
one leads each time.

Everything static is drawn once, supersampled; a frame is one copy of that
plate plus small cached sprites (pasted, or added as light), a low-res light
wash and one swaying grass mask, so it stays around a millisecond or two.
"""
import heapq
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ..anims import Firefly as _FanFirefly

W, H = 720, 384
TWO_PI = 2 * math.pi
DISKS = ((180, 196), (540, 196))     # the gauges' glass (orchestratorgb/devices/deck/gauges.py)
DISK_R = 158
HORIZON = 300                        # where the meadow meets the trees
MOON_AT = (60, 46)
MOON_R = 16

FLY = (175, 255, 20)                 # firefly light (anims.FLY)
FLY_CORE = (240, 255, 190)
FLY_HALO = (50, 130, 0)
STAR = (120, 145, 255)               # anims.STAR
WASH = (96, 190, 18)                 # the meadow lit by the fireflies
MIST = (70, 132, 130)

LEVELS = 24                          # light sprites are cached at this many levels

# -- the fireflies' clocks (as on the fans, retuned for 36 on a flat screen) ------
PERIOD = (3.0, 3.8)                  # natural flash periods, s
FLASH_T = 0.95                       # one flash: a 0.25 s rise, a long fall
REACT_S = 0.1                        # reaction time to a neighbour's flash
REACH = 380.0                        # px/s the nudge travels: waves, not a blink
KICK = 0.020                         # largest phase nudge per flash at full coupling
CYCLE = 80.0                         # s: scattered -> clusters -> waves -> apart
CYCLE_START = 16.0                   # first clusters ~10 s after the screen starts

# the light wash over the meadow, computed at 1/8 size
WASH_TOP, WASH_K = 216, 8


def _smooth(p):
    p = 0.0 if p < 0.0 else 1.0 if p > 1.0 else p
    return p * p * (3 - 2 * p)


def _bare(x, y, pad=0.0):
    """True if (x, y) is outside both gauges' glass by pad px."""
    return all(math.hypot(x - cx, y - cy) > DISK_R + pad for cx, cy in DISKS)


def _lerp(a, b, f):
    return tuple(int(round(p + (q - p) * f)) for p, q in zip(a, b))


def _ramp(stops, v):
    """Color at v along [(v, color)] stops."""
    if v <= stops[0][0]:
        return stops[0][1]
    for (v0, c0), (v1, c1) in zip(stops, stops[1:]):
        if v <= v1:
            return _lerp(c0, c1, (v - v0) / (v1 - v0))
    return stops[-1][1]


def _column(stops, h):
    """A 1 x h strip colored along stops (by row)."""
    col = Image.new("RGB", (1, h))
    col.putdata([_ramp(stops, y) for y in range(h)])
    return col


def _levels(img, n=LEVELS):
    """img scaled to 0/n .. n/n brightness (index 0 is unused)."""
    out = [None]
    for lv in range(1, n + 1):
        out.append(img if lv == n else img.point([i * lv // n for i in range(256)] * len(img.getbands())))
    return out


def _radial(n, fn):
    """An n x n RGB sprite from fn(dx, dy) -> (r, g, b) floats, d in px from the center."""
    c = (n - 1) / 2
    data = []
    for y in range(n):
        for x in range(n):
            data.append(tuple(min(255, max(0, int(ch))) for ch in fn(x - c, y - c)))
    img = Image.new("RGB", (n, n))
    img.putdata(data)
    return img


def _add(img, sprite, x, y):
    """Add sprite's light onto img with its top-left at (x, y); clips at the edges."""
    box = (x, y, x + sprite.width, y + sprite.height)
    img.paste(ImageChops.add(img.crop(box), sprite), box)


class Backdrop:
    def __init__(self):
        self.rng = rng = random.Random(0x5EED_F1)
        self.base = self._sky()
        self._treeline()
        self._moon()
        self.base = self._dither(self.base)
        self._stars()
        self._cloud_sprite()
        self._meteor_sprites()
        self._mist_textures()
        self._grass()
        self._fly_sprites()
        self._spawn_flies()
        self.last = None
        self.clock = 0.0              # sim time: advances by the clamped dt
        self.kicks = []               # heap of (due clock, fly index, nudge)
        self.wind = 0.0               # how far the grass wave has rolled (cycles)
        self.meteor = None
        self.next_meteor = rng.uniform(8.0, 16.0)
        self.cloud = None
        self.next_cloud = rng.uniform(25.0, 45.0)

    # -- the static plate ----------------------------------------------------------
    def _sky(self):
        """Navy overhead to teal at the horizon, moonlight around the moon, a
        faint milky way from the top-right down through the gap, faint stars."""
        sky = _column([(0, (4, 10, 46)), (90, (3, 20, 58)), (175, (1, 40, 66)),
                       (245, (0, 58, 70)), (HORIZON - 6, (2, 86, 80)), (H, (2, 86, 80))], H).resize((W, H))
        lw, lh = 90, 48
        rng = random.Random(7)
        noise = Image.new("L", (lw, lh))
        noise.putdata([rng.randrange(256) for _ in range(lw * lh)])
        noise = noise.filter(ImageFilter.GaussianBlur(1.4))
        npx = noise.load()
        lo, hi = min(noise.getdata()), max(noise.getdata())
        light = Image.new("RGB", (lw, lh))
        px = light.load()
        mx, my = MOON_AT[0] / 8, MOON_AT[1] / 8
        ax, ay, bx, by = 87.5, -2.5, 37.5, 41.25          # the band's spine, low-res units
        ux, uy = bx - ax, by - ay
        ln = math.hypot(ux, uy)
        ux, uy = ux / ln, uy / ln
        for y in range(lh):
            for x in range(lw):
                d = math.hypot(x - mx, y - my)
                moon = 0.9 * math.exp(-d / 9.0) + 0.25 * math.exp(-d / 26.0)
                across = (x - ax) * -uy + (y - ay) * ux
                band = math.exp(-(across / 5.6) ** 2)
                n = (npx[x, y] - lo) / max(1, hi - lo)
                band *= 0.3 + 1.1 * n * n
                fade = _smooth((HORIZON / 8 - y) / 10)
                px[x, y] = (int(20 * moon + 24 * band * fade),
                            int(30 * moon + 40 * band * fade),
                            int(64 * moon + 58 * band * fade))
        light = light.resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
        sky = ImageChops.add(sky, light)
        # faint stars everywhere (behind the glass they become a texture)
        k = 3
        canvases = {c: Image.new("L", (W * k, H * k)) for c in ((200, 215, 255), (150, 170, 255), (255, 236, 205))}
        draws = {c: ImageDraw.Draw(m) for c, m in canvases.items()}
        colors = list(canvases)
        for i in range(560):
            if i < 220:                                     # more of them in the milky way
                s = rng.uniform(0.0, 1.0)
                x = 700 + (300 - 700) * s + rng.gauss(0, 32)
                y = -20 + (330 + 20) * s + rng.gauss(0, 32)
            else:
                x, y = rng.uniform(0, W), rng.uniform(0, HORIZON)
            if not (0 <= x < W and 0 <= y < HORIZON - 12):
                continue
            r = rng.choice((0.45, 0.5, 0.55, 0.6, 0.7, 0.85))
            v = int(255 * rng.uniform(0.25, 0.75) * _smooth((HORIZON - 10 - y) / 60))
            c = rng.choices(colors, (5, 4, 1))[0]
            draws[c].ellipse(((x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k), fill=v)
        for c, m in canvases.items():
            sky.paste(c, (0, 0), m.resize((W, H), Image.LANCZOS))
        return sky

    def _treeline(self):
        """A dark treeline on the horizon, leafy crowns and a few spruces, its
        moon side rim-lit, and the meadow floor in front of it."""
        k = 3
        oy = 200
        rng = random.Random(11)
        m = Image.new("L", (W * k, (H - oy) * k))
        d = ImageDraw.Draw(m)

        def disc(x, y, r):
            d.ellipse(((x - r) * k, (y - oy - r) * k, (x + r) * k, (y - oy + r) * k), fill=255)

        def crown(x, top, w):
            """A leafy crown from top down to the horizon, lumpy at its edge."""
            h = HORIZON + 4 - top
            cy = top + h / 2
            for _ in range(int(w * h / 14) + 8):
                a = rng.uniform(0, TWO_PI)
                rr = rng.uniform(0, 1) ** 0.5
                disc(x + math.cos(a) * rr * (w / 2 - 2.5), cy + math.sin(a) * rr * (h / 2 - 2.5),
                     rng.uniform(2.4, 4.6))

        def spruce(x, h):
            """A spruce: a jagged spire, its branches drooping in tiers."""
            top = HORIZON - h
            left, right = [], []
            tiers = max(5, int(h / 5))
            for i in range(tiers + 1):
                f = i / tiers
                y = top + h * f
                w = (0.8 + h * 0.27 * f ** 1.1) * rng.uniform(0.85, 1.12)
                left += [(x - w * 0.6, y - 2.0), (x - w, y + 1.6)]
                right += [(x + w * 0.6, y - 2.0), (x + w, y + 1.6)]
            pts = [(x, top - 3)] + right + left[::-1]
            d.polygon([(px * k, (py - oy) * k) for px, py in pts], fill=255)

        def open_at(x):        # how open the screen is here: taller trees where they show
            return max(_smooth((80 - x) / 60), _smooth((x - 640) / 60), _smooth(1 - abs(x - 360) / 80))

        x = -16.0
        while x < W + 16:
            o = open_at(x)
            w = rng.uniform(16, 28) + 8 * o
            top = HORIZON - rng.uniform(16, 26) - 24 * o * rng.uniform(0.5, 1.0)
            crown(x, top, w)
            x += w * rng.uniform(0.4, 0.7)
        for x in (20, 52, 150, 312, 401, 566, 664, 703):
            o = open_at(x)
            spruce(x + rng.uniform(-4, 4), rng.uniform(30, 38) + 24 * o * rng.uniform(0.6, 1.0))
        # the meadow floor, with tufts of far grass breaking its edge (smaller
        # the farther they are), drawn a little softer than the trees
        tm = Image.new("L", m.size)
        d = ImageDraw.Draw(tm)
        for _ in range(700):
            y = HORIZON + 30 * rng.random() ** 1.6
            x = rng.uniform(-4, W + 4)
            hgt = 1.5 + (y - HORIZON) * 0.16 + rng.uniform(0, 2.5)
            for b in range(3):
                lx = x + rng.uniform(-2, 2)
                lean = rng.uniform(-1.6, 1.6)
                d.polygon([((lx - 0.7) * k, (y - oy) * k), ((lx + 0.7) * k, (y - oy) * k),
                           ((lx + lean) * k, (y - hgt - oy) * k)], fill=255)
        d = ImageDraw.Draw(m)
        d.rectangle((0, (HORIZON - 3 - oy) * k, W * k, (HORIZON + 1 - oy) * k), fill=255)
        m = ImageChops.lighter(m, tm.point(lambda v: v * 0.7))
        rim = ImageChops.subtract(m, ImageChops.offset(m, 2 * k, 2 * k)).filter(ImageFilter.GaussianBlur(k * 0.8))
        m = m.resize((W, H - oy), Image.LANCZOS)
        rim = rim.resize((W, H - oy), Image.LANCZOS)
        hz = HORIZON - oy
        trees = _column([(0, (1, 13, 20)), (hz + 2, (1, 15, 20)), (hz + 34, (1, 20, 21)),
                         (H - oy, (1, 18, 17))], H - oy).resize((W, H - oy))
        floor = _column([(0, (2, 28, 28)), (hz, (2, 28, 28)), (hz + 40, (3, 44, 40)),
                         (H - oy, (2, 34, 30))], H - oy).resize((W, H - oy))
        region = self.base.crop((0, oy, W, H))
        region.paste(floor.crop((0, hz, W, H - oy)), (0, hz))
        region.paste(trees, (0, 0), m)
        region.paste((48, 88, 120), (0, 0), rim.point(lambda v: v * 0.3))
        self.base.paste(region, (0, oy))

    def _moon(self):
        """A crescent with earthshine and a cool halo, top-left."""
        k = 4
        n = MOON_R * 2 + 8
        S = n * k
        c = S / 2
        r = MOON_R * k
        disc = Image.new("L", (S, S))
        ImageDraw.Draw(disc).ellipse((c - r, c - r, c + r, c + r), fill=255)
        bite = Image.new("L", (S, S))
        off = r * 0.5
        ImageDraw.Draw(bite).ellipse((c - r - off, c - r - off * 0.75, c + r - off, c + r - off * 0.75), fill=255)
        lit = ImageChops.subtract(disc, bite).filter(ImageFilter.GaussianBlur(k * 0.45))
        rng = random.Random(3)
        tex = Image.new("L", (S, S), 255)
        td = ImageDraw.Draw(tex)
        for _ in range(10):
            x, y, rr = rng.uniform(c - r, c + r), rng.uniform(c - r, c + r), rng.uniform(0.12, 0.3) * r
            td.ellipse((x - rr, y - rr, x + rr, y + rr), fill=rng.randint(196, 228))
        lit = ImageChops.multiply(lit, tex.filter(ImageFilter.GaussianBlur(k * 1.2)))
        disc = disc.resize((n, n), Image.LANCZOS)
        lit = lit.resize((n, n), Image.LANCZOS)
        x0, y0 = MOON_AT[0] - n // 2, MOON_AT[1] - n // 2
        def halo_at(dx, dy):
            d = math.hypot(dx, dy)
            v = 46 * math.exp(-d / 8) + 24 * math.exp(-d / 28) + 9 * math.exp(-d / 70)
            return (0.55 * v, 0.75 * v, v)
        hn = 220
        halo = _radial(hn, halo_at)
        _add(self.base, halo, MOON_AT[0] - hn // 2, MOON_AT[1] - hn // 2)
        self.base.paste((86, 100, 150), (x0, y0), disc.point(lambda v: v * 0.42))     # earthshine
        self.base.paste((236, 241, 255), (x0, y0), lit)

    @staticmethod
    def _dither(img):
        """A whisper of noise so the long gradients don't band on the LCD."""
        noise = Image.effect_noise((W, H), 1.2)
        return ImageChops.add(img, Image.merge("RGB", (noise,) * 3), 1.0, -128)

    # -- sprites -------------------------------------------------------------------
    def _stars(self):
        """Stars in the open sky that twinkle: (x, y, masks by level, color, base,
        rates, phases)."""
        rng = self.rng
        sprites = {}
        for size in (0, 1, 2):
            k = 4
            n = 9 if size < 2 else 15
            S = n * k
            c = S / 2
            m = Image.new("L", (S, S))
            r = (0.55, 0.8, 1.05)[size] * k
            ImageDraw.Draw(m).ellipse((c - r, c - r, c + r, c + r), fill=255)
            halo = m.filter(ImageFilter.GaussianBlur(r * 1.6)).point(lambda v: min(255, v * 2.2))
            m = ImageChops.lighter(m, halo)
            if size == 2:          # the brightest get a faint four-point glint
                spark = Image.new("L", (S, S))
                sd = ImageDraw.Draw(spark)
                sd.line((c - S * 0.48, c, c + S * 0.48, c), fill=150, width=k)
                sd.line((c, c - S * 0.48, c, c + S * 0.48), fill=150, width=k)
                m = ImageChops.lighter(m, spark.filter(ImageFilter.GaussianBlur(k * 0.7)))
            m = m.resize((n, n), Image.LANCZOS)
            sprites[size] = [None] + [m.point([i * lv // 16 for i in range(256)]) for lv in range(1, 17)]
        stars = []
        tries = 0
        while len(stars) < 56 and tries < 5000:
            tries += 1
            x, y = rng.uniform(4, W - 4), rng.uniform(3, HORIZON - 40)
            if not _bare(x, y, 5) or math.hypot(x - MOON_AT[0], y - MOON_AT[1]) < MOON_R + 14:
                continue
            if any(abs(x - s[0]) + abs(y - s[1]) < 16 for s in stars):
                continue
            size = rng.choices((0, 1, 2), (6, 4, 1))[0]
            color = rng.choice(((205, 220, 255), (170, 190, 255), STAR, (255, 240, 215)))
            base = rng.uniform(0.45, 0.95) * _smooth((HORIZON - 30 - y) / 70)
            stars.append((x, y, size, color, base, rng.uniform(0.6, 1.9), rng.uniform(2.3, 4.1),
                          rng.uniform(0, TWO_PI), rng.uniform(0, TWO_PI)))
        self.stars = []
        for x, y, s, c, b, f1, f2, p1, p2 in stars:
            n = sprites[s][1].width
            self.stars.append((round(x - n / 2), round(y - n / 2), sprites[s], c, b, f1, f2, p1, p2))

    def _cloud_sprite(self):
        """Wisps of cloud (mask) and the moonlight that silvers them near the moon."""
        k = 2
        w, h = 200, 56
        rng = random.Random(5)
        m = Image.new("L", (w * k, h * k))
        d = ImageDraw.Draw(m)
        for _ in range(34):
            x = rng.gauss(w / 2, w * 0.2)
            y = rng.gauss(h / 2, h * 0.11) + (x - w / 2) * 0.06
            rx, ry = rng.uniform(16, 46), rng.uniform(2.5, 6.5)
            d.ellipse(((x - rx) * k, (y - ry) * k, (x + rx) * k, (y + ry) * k), fill=rng.randint(60, 150))
        m = m.filter(ImageFilter.GaussianBlur(3 * k))
        holes = Image.new("L", (w // 6, h // 6))
        holes.putdata([rng.randint(110, 255) for _ in range((w // 6) * (h // 6))])
        holes = holes.resize((w * k, h * k), Image.BICUBIC).filter(ImageFilter.GaussianBlur(2 * k))
        m = ImageChops.multiply(m, holes).resize((w, h), Image.LANCZOS)
        self.cloud_mask = m.point(lambda v: min(255, int(v * 2.3)))
        # moonlight falling on it, by distance from the moon (centered sprite)
        n = 2 * 150 + 1
        light = Image.new("L", (n, n))
        light.putdata([int(255 * math.exp(-math.hypot(x - 150, y - 150) / 26.0))
                       for y in range(n) for x in range(n)])
        self.moonlight = light

    def _meteor_sprites(self):
        """Shooting-star streaks, head toward the lower right: by angle (deg) ->
        (sprite, head position in it)."""
        k = 4
        L = 96
        out = {}
        for ang in (7, 12, 17):
            a = math.radians(ang)
            w = int(L * math.cos(a)) + 12
            h = int(L * math.sin(a)) + 12
            m = Image.new("L", (w * k, h * k))
            d = ImageDraw.Draw(m)
            hx, hy = w - 6, h - 6
            steps = 90
            for i in range(steps, -1, -1):
                s = i / steps
                x = hx - math.cos(a) * L * s
                y = hy - math.sin(a) * L * s
                r = (1.25 - 1.0 * s) * k
                d.ellipse((x * k - r, y * k - r, x * k + r, y * k + r), fill=int(255 * (1 - s) ** 1.6))
            glow = m.filter(ImageFilter.GaussianBlur(3 * k)).point(lambda v: min(255, v * 2))
            core = m.filter(ImageFilter.GaussianBlur(0.4 * k)).resize((w, h), Image.LANCZOS)
            glow = glow.resize((w, h), Image.LANCZOS)
            tint = Image.merge("RGB", [glow.point(lambda v, g=g: v * g) for g in (0.25, 0.35, 0.6)])
            rgb = ImageChops.add(Image.merge("RGB", (core, core, core)), tint)
            out[ang] = (rgb, (hx, hy))
        self.meteor_sprites = out

    @staticmethod
    def _mist_band(seed, tw, th, center, width, gain):
        """A soft band of mist, tileable sideways (a tile plus a screen wide)."""
        rng = random.Random(seed)
        lw, lh = tw // 8, max(4, th // 8)
        waves = [(rng.randint(1, 9), rng.uniform(0, TWO_PI), rng.uniform(0.3, 1.0)) for _ in range(7)]
        total = sum(a for _, _, a in waves)
        data = []
        for y in range(lh):
            prof = math.exp(-((y - lh * center) / (lh * width)) ** 2)
            for x in range(lw):
                v = sum(a * math.sin(TWO_PI * n * x / lw + p + 0.7 * y / lh * n) for n, p, a in waves)
                data.append(int(255 * prof * _smooth((0.5 + 0.5 * v / total) * 1.3 - 0.15)))
        lo = Image.new("L", (lw, lh))
        lo.putdata(data)
        tex = lo.resize((tw, th), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
        full = Image.new("L", (tw + W, th))
        full.paste(tex, (0, 0))
        full.paste(tex.crop((0, 0, W, th)), (tw, 0))
        return full.point(lambda v: int(v * gain))

    def _mist_textures(self):
        self.mist_hi = self._mist_band(9, 1440, 64, 0.48, 0.26, 0.32)     # at the trees' foot
        self.mist_lo = self._mist_band(19, 1200, 72, 0.5, 0.3, 0.16)      # low over the meadow

    GRASS_TOP = 270
    GRASS_PHASES = 24

    def _grass(self):
        """The front meadow: blades, seed heads and a few umbels, rendered at
        every phase of a wind wave rolling left to right (the wave tiles the
        screen)."""
        rng = random.Random(13)
        top = self.GRASS_TOP
        gh = H - top
        stems = []
        x = -6.0
        while x < W + 6:
            o = max(_smooth((90 - x) / 70), _smooth((x - 630) / 70), 0.8 * _smooth(1 - abs(x - 360) / 70))
            tall = rng.random() < 0.3 + 0.55 * o
            h = rng.uniform(9, 24) + (rng.uniform(18, 72) * (0.35 + 0.65 * o) if tall else 0)
            w = rng.uniform(1.6, 3.0) * (1 + 0.35 * h / 90)
            head = None
            if h > 46 and rng.random() < 0.3:
                head = rng.choice(("seed", "seed", "umbel"))
            stems.append((x, h, w, rng.gauss(0, 0.2), rng.gauss(0, 0.28), head, rng.uniform(0.6, 1.0),
                          rng.uniform(0, TWO_PI)))
            x += rng.uniform(1.4, 4.2) * (1.0 - 0.45 * o)
        k = 3
        self.grass_masks = []
        for ph in range(self.GRASS_PHASES):
            phi = ph / self.GRASS_PHASES
            m = Image.new("L", (W * k, gh * k))
            d = ImageDraw.Draw(m)
            for bx, h, w, lean, curl, head, give, jit in stems:
                sway = (0.12 * math.sin(TWO_PI * (2 * bx / W - phi))
                        + 0.05 * math.sin(TWO_PI * (3 * bx / W - 2 * phi) + jit * 0.3)) * give * (0.5 + h / 120)
                left, right = [], []
                n = 8
                tipx = tipy = 0.0
                for j in range(n + 1):
                    s = j / n
                    bend = (lean + sway) * s + curl * s * s
                    px = bx + h * math.sin(bend) * s
                    py = H - h * s * math.cos(bend * 0.6)
                    half = (w * (1 - s) ** 0.9 * 0.5 + 0.15) if head is None else max(0.45, w * 0.22)
                    left.append(((px - half) * k, (py - top) * k))
                    right.append(((px + half) * k, (py - top) * k))
                    tipx, tipy = px, py
                d.polygon(left + right[::-1], fill=255)
                if head == "seed":
                    rx, ry = 1.9, 4.2
                    d.ellipse(((tipx - rx) * k, (tipy - ry * 1.6 - top) * k,
                               (tipx + rx) * k, (tipy + ry * 0.3 - top) * k), fill=255)
                elif head == "umbel":
                    for a in range(-3, 4):
                        ex = tipx + a * 2.6
                        ey = tipy - 5.5 + 0.35 * a * a
                        d.line((tipx * k, (tipy - top) * k, ex * k, (ey - top) * k), fill=255, width=k)
                        d.ellipse(((ex - 1.7) * k, (ey - 1.3 - top) * k, (ex + 1.7) * k, (ey + 1.0 - top) * k),
                                  fill=255)
            d.rectangle((0, (gh - 5) * k, W * k, gh * k), fill=255)
            self.grass_masks.append(m.resize((W, gh), Image.LANCZOS))
        self.grass_color = _column([(0, (2, 20, 18)), (gh - 50, (1, 14, 13)), (gh, (0, 6, 6))], gh).resize((W, gh))

    def _fly_sprites(self):
        """Light sprites per depth: far, mid, near (each at LEVELS levels), a
        soft orb for the ones right by the glass, and the wash's blob."""
        def fly(core, sig_in, sig_out, out_gain):
            n = int(sig_out * 3.3) * 2 + 1

            def fn(dx, dy):
                r = math.hypot(dx, dy)
                c = _smooth((core + 0.6 - r) / 1.2)
                i = math.exp(-0.5 * (r / sig_in) ** 2)
                o = math.exp(-0.5 * (r / sig_out) ** 2) * out_gain
                return [c * a + i * b * 0.85 + o * h for a, b, h in zip(FLY_CORE, FLY, FLY_HALO)]
            return _radial(n, fn)

        def orb(rb):
            n = int(rb * 4.4) | 1

            def fn(dx, dy):
                r = math.hypot(dx, dy)
                disc = _smooth((rb - r) / 3.0) * (0.5 + 0.5 * (min(r, rb) / rb) ** 5)
                glow = math.exp(-0.5 * (r / (rb * 0.85)) ** 2)
                return [disc * 0.42 * a + glow * h * 1.1 for a, h in zip((150, 235, 45), FLY_HALO)]
            return _radial(n, fn)

        self.fly_sprites = [
            _levels(fly(0.8, 2.4, 7.5, 0.55)),      # far, by the trees
            _levels(fly(1.4, 4.4, 15.0, 0.75)),     # mid, in the meadow
            _levels(fly(2.0, 6.2, 22.0, 0.8)),      # near
            _levels(orb(13.0)),                     # right by the glass, out of focus
        ]
        # a firefly between flashes: a barely-there ember
        k = 4
        m = Image.new("L", (5 * k, 5 * k))
        ImageDraw.Draw(m).ellipse((1.6 * k, 1.6 * k, 3.4 * k, 3.4 * k), fill=255)
        self.ember = m.filter(ImageFilter.GaussianBlur(k * 0.4)).resize((5, 5), Image.LANCZOS)
        # the wash: a wide soft blob at 1/8 size, as L levels
        bw, bh = 37, 23
        blob = Image.new("L", (bw, bh))
        blob.putdata([int(255 * math.exp(-0.5 * (((x - bw // 2) / 6.0) ** 2 + ((y - bh // 2) / 3.4) ** 2)))
                      for y in range(bh) for x in range(bw)])
        self.wash_blobs = _levels(blob)
        self.wash_gain = (0.25, 0.55, 0.75, 0.9)        # how much each depth lights the meadow
        # light adds up but the wash saturates softly
        self.wash_curve = [int(120 * (1 - math.exp(-v / 110))) for v in range(256)]
        lw, lh = W // WASH_K, (H - WASH_TOP) // WASH_K
        fade = Image.new("L", (1, lh))
        fade.putdata([int(255 * _smooth((y + 0.5) / 7.0)) for y in range(lh)])
        self.wash_fade = fade.resize((lw, lh))

    def _spawn_flies(self):
        """Where the fireflies live: mostly low over the meadow, a few by the
        trees, a few up in the open sky of the corners and the gap, and a couple
        right by the glass."""
        rng = self.rng
        homes = []
        for _ in range(8):                                   # far, by the treeline
            homes.append((0, rng.uniform(10, W - 10), rng.uniform(HORIZON - 26, HORIZON + 6), 50))
        for i in range(10):                                  # mid, low along the bottom
            homes.append((1, (i + rng.uniform(0.1, 0.9)) * W / 10, rng.uniform(328, 374), 36))
        for side in (0, 1, 0, 1, 0, 1):                      # mid, the low corners
            x = rng.uniform(8, 58)
            homes.append((1, x if side == 0 else W - x, rng.uniform(262, 350), 8))
        for _ in range(4):                                   # mid, the gap
            homes.append((1, rng.uniform(338, 382), rng.uniform(200, 330), 6))
        for x, y in ((rng.uniform(330, 390), rng.uniform(60, 120)), (rng.uniform(674, 706), rng.uniform(100, 180)),
                     (rng.uniform(14, 40), rng.uniform(120, 200))):
            homes.append((1, x, y, 10))                      # a few up high
        for x in (rng.uniform(20, 120), rng.uniform(600, 700), rng.uniform(320, 400)):
            homes.append((2, x, rng.uniform(340, 372), 40))  # near
        for x in (rng.uniform(4, 40), rng.uniform(680, 716)):
            homes.append((3, x, rng.uniform(300, 360), 6))   # by the glass
        self.flies = []
        for depth, hx, hy, roam in homes:
            amp = (6, 14, 20, 24)[depth]
            fq = (0.03, 0.05, 0.06, 0.035)[depth]
            self.flies.append({
                "depth": depth, "hx": hx, "hy": hy,
                # over minutes each one roams its patch, so the same spots don't keep lighting
                "roam": (roam, 1 / rng.uniform(90, 200), rng.uniform(0, TWO_PI)),
                "front": depth >= 2 or (depth == 1 and rng.random() < 0.4),
                "w": [(amp * rng.uniform(0.6, 1.0), fq * rng.uniform(0.6, 1.5), rng.uniform(0, TWO_PI)),
                      (amp * rng.uniform(0.3, 0.6), fq * rng.uniform(1.7, 2.9), rng.uniform(0, TWO_PI)),
                      (amp * rng.uniform(0.3, 0.6), fq * rng.uniform(0.6, 1.4), rng.uniform(0, TWO_PI)),
                      (amp * rng.uniform(0.15, 0.3), fq * rng.uniform(1.7, 2.9), rng.uniform(0, TWO_PI))],
                "phase": rng.random(), "period": rng.uniform(*PERIOD),
                "drift": (1 / rng.uniform(70, 140), rng.uniform(0, TWO_PI)),   # the clock wanders slowly
                "flash": None, "x": hx, "y": hy,
                "swoop": (rng.uniform(-6, 6), rng.uniform(10, 16) * (0.5 + 0.25 * depth)),
            })

    # -- motion ----------------------------------------------------------------------
    def coupling(self, clock):
        c = (clock + CYCLE_START) % CYCLE
        return KICK * (_smooth((c - 26.0) / 12.0) - _smooth((c - 62.0) / 6.0))

    def step(self, dt):
        """Advance the fireflies' positions and clocks by dt."""
        self.clock += dt
        clock = self.clock
        flies = self.flies
        sin = math.sin
        for f in flies:
            (a1, f1, p1), (a2, f2, p2), (a3, f3, p3), (a4, f4, p4) = f["w"]
            ra, rf, rp = f["roam"]
            f["x"] = (f["hx"] + ra * sin(TWO_PI * rf * clock + rp)
                      + a1 * sin(TWO_PI * f1 * clock + p1) + a2 * sin(TWO_PI * f2 * clock + p2))
            f["y"] = f["hy"] + a3 * sin(TWO_PI * f3 * clock + p3) + a4 * sin(TWO_PI * f4 * clock + p4)
            rate, ph = f["drift"]
            f["phase"] += dt / (f["period"] * (1 + 0.04 * sin(TWO_PI * rate * clock + ph)))
        kicks = self.kicks
        while kicks and kicks[0][0] <= clock:
            _, j, nudge = heapq.heappop(kicks)
            # a flash seen late in the cycle hurries the clock, one seen early
            # holds it back: both pull toward flashing together
            ph = flies[j]["phase"]
            flies[j]["phase"] = max(0.0, ph - nudge * sin(TWO_PI * ph))
        eps = self.coupling(clock)
        for j, f in enumerate(flies):
            if f["phase"] < 1.0:
                continue
            f["phase"] = 0.0
            f["flash"] = 0.0
            if eps > 0.0:
                for k, other in enumerate(flies):
                    if k != j:
                        d = math.hypot(other["x"] - f["x"], other["y"] - f["y"])
                        heapq.heappush(kicks, (clock + REACT_S + d / REACH, k, eps))
        for f in flies:
            if f["flash"] is not None:
                f["flash"] += dt
                if f["flash"] >= FLASH_T:
                    f["flash"] = None

    gust = staticmethod(_FanFirefly.gust)         # the fans' wind

    # -- a frame -----------------------------------------------------------------------
    def render(self, t):
        dt = 0.0 if self.last is None else max(0.0, min(0.2, t - self.last))
        self.last = t
        self.step(dt)
        clock = self.clock
        img = self.base.copy()
        sin = math.sin

        for x, y, sprites, color, base, f1, f2, p1, p2 in self.stars:
            v = base * (0.62 + 0.26 * sin(f1 * clock + p1) + 0.12 * sin(f2 * clock + p2))
            lv = int(v * 16 + 0.5)
            if lv > 0:
                img.paste(color, (x, y), sprites[lv])

        self._meteor_frame(img, dt)
        self._cloud_frame(img, dt)

        off = int(clock * 6.0) % (self.mist_hi.width - W)       # mist drifting at the trees' foot
        img.paste(MIST, (0, HORIZON - 40), self.mist_hi.crop((off, 0, off + W, self.mist_hi.height)))

        lights = []
        ember = self.ember
        for f in self.flies:
            if f["depth"] in (1, 2):         # between flashes, a barely-there ember
                img.paste((70, 110, 30), (round(f["x"]) - 2, round(f["y"]) - 2), ember)
            a = f["flash"]
            if a is None:
                continue
            p = a / FLASH_T
            env = _smooth(p / 0.26) if p < 0.26 else (1.0 - (p - 0.26) / 0.74) ** 2
            sx, sy = f["swoop"]
            lights.append((f["depth"], f["front"], f["x"] + sx * p, f["y"] + 3 - sy * p ** 1.3, env))

        if lights:
            self._wash(img, lights)
        for depth, front, x, y, env in lights:
            if not front:
                self._light(img, depth, x, y, env)

        off = int(self.mist_lo.width - W - 1 - (clock * 4.0) % (self.mist_lo.width - W))   # drifting the other way
        img.paste(MIST, (0, 312), self.mist_lo.crop((off, 0, off + W, self.mist_lo.height)))

        # the meadow in front, swaying
        self.wind += dt * (0.10 + 0.08 * self.gust(clock))
        u = (self.wind % 1.0) * self.GRASS_PHASES
        i = int(u)
        masks = self.grass_masks
        m = Image.blend(masks[i], masks[(i + 1) % self.GRASS_PHASES], u - i)
        img.paste(self.grass_color, (0, self.GRASS_TOP), m)

        for depth, front, x, y, env in lights:
            if front:
                self._light(img, depth, x, y, env)
        return img

    def _light(self, img, depth, x, y, env):
        lv = int(env * LEVELS + 0.5)
        if lv <= 0:
            return
        s = self.fly_sprites[depth][min(LEVELS, lv)]
        _add(img, s, round(x - s.width / 2), round(y - s.height / 2))

    def _wash(self, img, lights):
        """The flashes' light on the meadow and the mist: soft, wide, low-res."""
        K = WASH_K
        lw, lh = W // K, (H - WASH_TOP) // K
        acc = Image.new("L", (lw, lh))
        blobs = self.wash_blobs
        bw, bh = blobs[LEVELS].size
        any_ = False
        for depth, front, x, y, env in lights:
            lv = int(env * self.wash_gain[depth] * LEVELS + 0.5)
            if lv <= 0 or y < WASH_TOP - 40:
                continue
            any_ = True
            bx, by = round(x / K - bw / 2), round((y - WASH_TOP) / K - bh / 2 + 1)
            box = (bx, by, bx + bw, by + bh)
            acc.paste(ImageChops.add(acc.crop(box), blobs[lv]), box)
        if any_:
            acc = ImageChops.multiply(acc.point(self.wash_curve), self.wash_fade)
            m = acc.resize((W, H - WASH_TOP), Image.BILINEAR)
            img.paste(WASH, (0, WASH_TOP), m)

    def _meteor_frame(self, img, dt):
        rng = self.rng
        if self.meteor is None:
            if self.clock < self.next_meteor:
                return
            right = rng.random() < 0.5
            self.meteor = {"x": rng.uniform(150, 420) if right else rng.uniform(300, 570),
                           "y": rng.uniform(2, 16), "age": 0.0, "life": rng.uniform(0.55, 0.8),
                           "ang": rng.choice((7, 12, 17)), "dir": 1 if right else -1,
                           "speed": rng.uniform(380, 480)}
        mt = self.meteor
        mt["age"] += dt
        if mt["age"] >= mt["life"]:
            self.meteor = None
            self.next_meteor = self.clock + rng.uniform(16.0, 38.0)
            return
        a = math.radians(mt["ang"])
        mt["x"] += mt["dir"] * math.cos(a) * mt["speed"] * dt
        mt["y"] += math.sin(a) * mt["speed"] * dt
        p = mt["age"] / mt["life"]
        env = _smooth(p / 0.25) * (1 - _smooth((p - 0.55) / 0.45))
        sprite, (hx, hy) = self.meteor_sprites[mt["ang"]]
        if mt["dir"] < 0:
            sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
            hx = sprite.width - 1 - hx
        sprite = sprite.point([int(i * env) for i in range(256)] * 3)
        _add(img, sprite, round(mt["x"] - hx), round(mt["y"] - hy))

    def _cloud_frame(self, img, dt):
        rng = self.rng
        if self.cloud is None:
            if self.clock < self.next_cloud:
                return
            self.cloud = {"x": MOON_AT[0] + 160.0, "speed": rng.uniform(5.0, 7.0),
                          "y": MOON_AT[1] + rng.uniform(-10, 8)}
        cl = self.cloud
        cl["x"] -= cl["speed"] * dt
        if cl["x"] < MOON_AT[0] - 180.0:
            self.cloud = None
            self.next_cloud = self.clock + rng.uniform(60.0, 120.0)
            return
        p = (MOON_AT[0] + 160.0 - cl["x"]) / 340.0
        env = _smooth(p / 0.2) * (1 - _smooth((p - 0.8) / 0.2))
        m = self.cloud_mask if env >= 0.99 else self.cloud_mask.point(lambda v: int(v * env))
        x0, y0 = round(cl["x"] - m.width / 2), round(cl["y"] - m.height / 2)
        # the body veils the stars and the moon, then the moon silvers it
        img.paste((22, 30, 66), (x0, y0), m.point(lambda v: v * 3 // 4))
        lx, ly = x0 - MOON_AT[0] + 150, y0 - MOON_AT[1] + 150
        lit = ImageChops.multiply(m, self.moonlight.crop((lx, ly, lx + m.width, ly + m.height)))
        img.paste((168, 182, 230), (x0, y0), lit)

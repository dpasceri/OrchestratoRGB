"""Firefly's deck screen: a summer night meadow seen through the gauges' glass.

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
again. The insects keep their own positions and clocks.

The sky, trees, crescent, sprites and stems are meadow.py's, its seeded
illustration taken intact. Only the LCD grain and the moving layers are changed
here, so that any moment of the picture can be asked for, the very first frame too.
"""
from bisect import bisect_right
import math

from PIL import Image, ImageChops

from .meadow import (
    Backdrop as _Meadow, CYCLE, FLASH_T, H, HORIZON, LEVELS, MIST, MOON_AT,
    TWO_PI, W, WASH, WASH_K, WASH_TOP, _add, _smooth,
)
from ..looks import hashf


def _wind(t):
    """Integral of Firefly's grass speed, 0.10 + 0.08 gust(t), from 0 to t."""
    a, b = TWO_PI / 17., TWO_PI / 7.3
    return .144 * t + .018 * (
        (math.sin((a - b) * t - .4) + math.sin(.4)) / (a - b)
        - (math.sin((a + b) * t + .4) - math.sin(.4)) / (a + b))


class Backdrop(_Meadow):
    @staticmethod
    def _dither(img):
        # Fix the fine grain to the LCD. A small triangular dither tile avoids
        # session-dependent noise on repeated visits to this picture.
        grain = Image.new("L", (131, 137))
        grain.putdata([round(128 + 3 * (hashf(i, 164) - hashf(i, 165)))
                       for i in range(grain.width * grain.height)])
        noise = Image.new("L", (W, H))
        for y in range(0, H, grain.height):
            for x in range(0, W, grain.width):
                noise.paste(grain, (x, y))
        return ImageChops.add(img, Image.merge("RGB", (noise,) * 3), 1.0, -128)

    def __init__(self):
        super().__init__()
        # Solve the original delayed pulse-coupled system at the LCD's
        # native tick once at setup. Only the times of actual discharges
        # matter, so six different gatherings fit in a few KiB. A frame
        # never steps this simulation or depends on which frame came first.
        self.gatherings = []
        for _ in range(6):
            series = [[] for f in self.flies]
            dt = 1.0 / 18
            for tick in range(round(CYCLE * 18)):
                self.step(dt)
                if tick < 56 * 18:  # by now the last nudge has arrived
                    for times, f in zip(series, self.flies):
                        if f["flash"] == dt:
                            times.append((tick + 1) * dt)
            self.gatherings.append(series)
        self.kicks.clear()
        self.rng = None

    def _flashes(self, t):
        # Until the first flash and after the last, the clocks are free.
        # Join two arbitrarily chosen gatherings with an integral number
        # of natural periods. Even a flash spanning the join stays whole.
        k, u = divmod(t, CYCLE)
        def score(n):
            return self.gatherings[0 if n == 0 else int(hashf(int(n), 887) * len(self.gatherings))]
        a, b, c = score(k - 1), score(k), score(k + 1)
        for i, f in enumerate(self.flies):
            times = b[i]
            if u < times[0] or u >= times[-1]:
                if u < times[0]:
                    if not k:
                        yield f, FLASH_T
                        continue
                    start, end = a[i][-1] - CYCLE, times[0]
                else:
                    start, end = times[-1], c[i][0] + CYCLE
                gap = end - start
                age = (u - start) % (gap / round(gap / f["period"]))
            else:
                age = u - times[bisect_right(times, u) - 1]
            yield f, age

    @staticmethod
    def _position(f, clock):
        sin = math.sin
        (a1, f1, p1), (a2, f2, p2), (a3, f3, p3), (a4, f4, p4) = f["w"]
        ra, rf, rp = f["roam"]
        x = (f["hx"] + ra * sin(TWO_PI * rf * clock + rp)
                  + a1 * sin(TWO_PI * f1 * clock + p1) + a2 * sin(TWO_PI * f2 * clock + p2))
        y = f["hy"] + a3 * sin(TWO_PI * f3 * clock + p3) + a4 * sin(TWO_PI * f4 * clock + p4)
        return x, y

    def render(self, t):
        clock = t
        img = self.base.copy()
        sin = math.sin

        for x, y, sprites, color, base, f1, f2, p1, p2 in self.stars:
            v = base * (0.62 + 0.26 * sin(f1 * clock + p1) + 0.12 * sin(f2 * clock + p2))
            lv = int(v * 16 + 0.5)
            if lv > 0:
                img.paste(color, (x, y), sprites[lv])

        self._meteor_frame(img, clock)
        self._cloud_frame(img, clock)

        off = int(clock * 6.0) % (self.mist_hi.width - W)       # mist drifting at the trees' foot
        img.paste(MIST, (0, HORIZON - 40), self.mist_hi.crop((off, 0, off + W, self.mist_hi.height)))

        lights = []
        ember = self.ember
        for f, a in self._flashes(clock):
            x, y = self._position(f, clock)
            if f["depth"] in (1, 2):         # between flashes, a barely-there ember
                img.paste((70, 110, 30), (round(x) - 2, round(y) - 2), ember)
            if a >= FLASH_T:
                continue
            p = a / FLASH_T
            env = _smooth(p / 0.26) if p < 0.26 else (1.0 - (p - 0.26) / 0.74) ** 2
            sx, sy = f["swoop"]
            lights.append((f["depth"], f["front"], x + sx * p, y + 3 - sy * p ** 1.3, env))

        if lights:
            self._wash(img, lights)
        for depth, front, x, y, env in lights:
            if not front:
                self._light(img, depth, x, y, env)

        off = int(self.mist_lo.width - W - 1 - (clock * 4.0) % (self.mist_lo.width - W))   # drifting the other way
        img.paste(MIST, (0, 312), self.mist_lo.crop((off, 0, off + W, self.mist_lo.height)))

        # the meadow in front, swaying
        u = (_wind(clock) % 1.0) * self.GRASS_PHASES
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

    def _meteor_frame(self, img, clock):
        if clock < self.next_meteor:
            return
        k, age = divmod(clock - self.next_meteor, 27.5)
        k = int(k)
        age -= 11 * hashf(k, 51) if k else 0
        life = .55 + .25 * hashf(k, 52)
        if not 0 <= age < life:
            return
        right = hashf(k, 53) < .5
        angle = (7, 12, 17)[int(3 * hashf(k, 54))]
        s = age * (380 + 100 * hashf(k, 55))
        x = (150 if right else 300) + 270 * hashf(k, 56)
        x += (1 if right else -1) * s * math.cos(math.radians(angle))
        y = 2 + 14 * hashf(k, 57) + s * math.sin(math.radians(angle))
        p = age / life
        env = _smooth(p / .25) * (1 - _smooth((p - .55) / .45))
        sprite, (hx, hy) = self.meteor_sprites[angle]
        if not right:
            sprite = sprite.transpose(Image.FLIP_LEFT_RIGHT)
            hx = sprite.width - 1 - hx
        sprite = sprite.point([int(i * env) for i in range(256)] * 3)
        _add(img, sprite, round(x - hx), round(y - hy))

    def _cloud_frame(self, img, clock):
        if clock < self.next_cloud:
            return
        k, age = divmod(clock - self.next_cloud, 147.)
        k = int(k)
        age -= 22 * hashf(k, 62) if k else 0
        p = age * (5 + 2 * hashf(k, 63)) / 340
        if not 0 <= p < 1:
            return
        x = MOON_AT[0] + 160 - 340 * p
        y = MOON_AT[1] - 10 + 18 * hashf(k, 65)
        env = _smooth(p / 0.2) * (1 - _smooth((p - 0.8) / 0.2))
        m = self.cloud_mask if env >= 0.99 else self.cloud_mask.point(lambda v: int(v * env))
        x0, y0 = round(x - m.width / 2), round(y - m.height / 2)
        # the body veils the stars and the moon, then the moon silvers it
        img.paste((22, 30, 66), (x0, y0), m.point(lambda v: v * 3 // 4))
        lx, ly = x0 - MOON_AT[0] + 150, y0 - MOON_AT[1] + 150
        lit = ImageChops.multiply(m, self.moonlight.crop((lx, ly, lx + m.width, ly + m.height)))
        img.paste((168, 182, 230), (x0, y0), lit)

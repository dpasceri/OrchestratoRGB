"""Beads: the deck screen as candy paint.

A glossy candy tube runs along the top edge and drips: drips creep down,
their heads swell, tremble and snap off as beads that fall with real gravity
(stretching and streaking as they speed up), changing color with height like
the case's drip fade (teal crown -> cyan -> royal -> violet -> neon pink).
They land in a glossy neon-pink pool along the bottom: a crown of droplets,
a jet, rings running out over its surface. Behind it all, slow candy light
drifts like a lava lamp, deep and out of focus, so the gauges' glass glows.

Everything glossy is lit per pixel once, at build time, into four masks
(body, shadow, candy light, specular). A frame paints them through
height-graded color images, so color always follows height. The soft light
is drawn at 1/4 size and scaled up. The action lives where the screen is bare
(the top and bottom margins, the corners, the gap between the gauges).
"""
import colorsys
import math
import random
from collections import OrderedDict

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ...map.linkmap import palette
from ...engine.stretch import nearest

W, H = 720, 384
LOW = 4                         # the soft light is drawn at 1/4 size
LW, LH = W // LOW, H // LOW
GRAVITY = 560.0                 # px/s^2
LIGHT = (-0.48, -0.62, 0.62)    # from the top-left, like the gauges
POOL_TOP = 350                  # the pool strip's first row
FAR = 357.0                     # the pool's far edge at rest
JET_S = 0.8                     # how long a splash's jet stands, s


def _norm(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return v[0] / n, v[1] / n, v[2] / n


L_DIR = _norm(LIGHT)
H_DIR = _norm((L_DIR[0], L_DIR[1], L_DIR[2] + 1.0))
H_TUBE = {'v': _norm((H_DIR[0], 0.0, H_DIR[2])), 'h': _norm((0.0, H_DIR[1], H_DIR[2]))}


def _clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def _smooth(p):
    p = _clamp(p)
    return p * p * (3 - 2 * p)


def _t_of_y(y):
    """The drip fade: palette position by screen height."""
    return _clamp(0.03 + (y - 4.0) / 360.0)


def _pal(t):
    return tuple(int(c) for c in palette(t))


def _candy(c, sat, val):
    h, s, v = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
    r, g, b = colorsys.hsv_to_rgb(h, _clamp(s * sat), _clamp(v * val))
    return int(r * 255), int(g * 255), int(b * 255)


def _vgrad(fn, shift=0.0):
    col = Image.new("RGB", (1, H))
    px = col.load()
    for y in range(H):
        px[0, y] = fn(palette(min(1.0, _t_of_y(y) + shift)))
    return nearest(col, (W, H))


# -- lighting -----------------------------------------------------------------------

def _shade(nx, ny, nz, tube=None):
    """(shadow, candy light, specular), each 0..1, for a surface normal. A tube
    ('v' vertical, 'h' horizontal) has its highlight drawn out along its length:
    the half vector is taken in its cross-section."""
    lam = nx * L_DIR[0] + ny * L_DIR[1] + nz * L_DIR[2]
    lam = lam if lam > 0 else 0.0
    hx, hy, hz = H_DIR if tube is None else H_TUBE[tube]
    nh = nx * hx + ny * hy + nz * hz
    nh = nh if nh > 0 else 0.0
    spec = nh ** 70 * 1.25 + nh ** 14 * 0.22
    # light refracts through the candy and gathers inside the far (bottom-right) rim
    away = nx * 0.5 + ny * 0.87
    away = away if away > 0 else 0.0
    edge = 1 - nz
    caustic = away ** 3 * (1 - edge ** 6) * 1.5
    shadow = _clamp(0.92 - 1.10 * lam + 0.60 * edge ** 2 - 1.0 * caustic)
    light = _clamp(caustic * 0.9 + 0.35 * lam ** 4)
    return shadow, light, _clamp(spec)


def _sprite(width, height, cx, half_width, top, bottom, tube=None):
    """A lit surface of revolution about the vertical line x = cx, its silhouette
    half_width(v) for rows v in (top, bottom). Returns the four masks (body,
    shadow, light, specular): coverage antialiased, two subrows per pixel."""
    body = Image.new("L", (width, height))
    shd = Image.new("L", (width, height))
    lit = Image.new("L", (width, height))
    spc = Image.new("L", (width, height))
    pb, ps, pl, pp = body.load(), shd.load(), lit.load(), spc.load()
    for y in range(height):
        rows = []
        for v in (y + 0.25, y + 0.75):
            if top < v < bottom:
                hw = half_width(v)
                if hw > 0:
                    e = 0.3
                    d = (half_width(min(bottom - 1e-4, v + e))
                         - half_width(max(top + 1e-4, v - e))) / (2 * e)
                    rows.append((hw, d))
        if not rows:
            continue
        for x in range(width):
            u = x + 0.5 - cx
            cov = 0.0
            acc0 = acc1 = acc2 = 0.0
            n = 0
            for hw, d in rows:
                c = _clamp(hw - abs(u) + 0.5)
                if c <= 0:
                    continue
                cov += c
                uu = min(abs(u), hw - 0.05)
                h = math.sqrt(max(0.09, hw * hw - uu * uu))
                gx = -math.copysign(uu, u) / h
                gy = hw * d / h
                s = _shade(*_norm((-gx, -gy, 1.0)), tube)
                acc0 += s[0]
                acc1 += s[1]
                acc2 += s[2]
                n += 1
            if n:
                pb[x, y] = int(255 * cov / 2)
                ps[x, y] = int(255 * acc0 / n)
                pl[x, y] = int(255 * acc1 / n)
                pp[x, y] = int(255 * acc2 / n)
    return body, shd, lit, spc


def _drop_sprite(r, up, down=None, point=0.0):
    """A drop: radius r across, reaching up px above its center and down px
    below (an ellipsoid, or a teardrop when point > 0). Returns masks and the
    drop's center inside them."""
    down = r if down is None else down

    def hw(v):                         # v from the drop's center
        if v >= 0:
            q = v / down
            return r * math.sqrt(max(0.0, 1 - q * q))
        q = -v / up
        return r * math.sqrt(max(0.0, 1 - q * q)) * (1 - point * q ** 1.5)
    w = int(2 * r + 4)
    c_y = int(up + 2)
    h = c_y + int(down + 3)
    masks = _sprite(w, h, w / 2, lambda v: hw(v - c_y), c_y - up, c_y + down)
    return masks, (w / 2, c_y)


def _neck_sprite(w_root, w_neck, length, pinch):
    """A drip's neck: flared where it leaves the coat, pinched near its lower
    end by pinch (0..1). Rows 0..length."""
    w = int(w_root + 4)

    def hw(v):
        s = _clamp(v / length)
        flare = (w_root - w_neck) / 2 * (1 - s) ** 3
        nip = math.exp(-((s - 0.84) / 0.12) ** 2) * pinch
        return max(0.0, (w_neck / 2) * (1 - 0.8 * nip) + flare)
    return _sprite(w, length, w / 2, hw, -1.0, float(length) + 1, 'v'), w / 2


def _soft(size, sigma=0.42):
    """A round soft light (gaussian), size px."""
    m = Image.new("L", (size, size))
    px = m.load()
    c = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / (size / 2)
            px[x, y] = int(255 * math.exp(-d * d / (2 * sigma * sigma)) * _clamp((1 - d) * 4))
    return m


def _ring(rx, ry, blur):
    """A ripple seen from above at a low angle: a bright crest outline and a
    dark trough just inside it, antialiased (4x, LANCZOS down) and softened."""
    k = 4
    w, h = int(2 * rx + 8), int(2 * ry + 8)
    out = []
    for grow, width in ((0.0, 1.5), (-2.6, 2.4)):
        m = Image.new("L", (w * k, h * k))
        c = (w * k / 2, h * k / 2)
        a, b = (rx + grow) * k, (ry + grow * 0.4) * k
        ImageDraw.Draw(m).ellipse((c[0] - a, c[1] - b, c[0] + a, c[1] + b),
                                  outline=255, width=max(1, round(width * k)))
        m = m.resize((w, h), Image.LANCZOS)
        out.append(m.filter(ImageFilter.GaussianBlur(blur)) if blur > 0.2 else m)
    return out


# -- drips --------------------------------------------------------------------------

class Drip:
    """One drip off the coat. Releasing drips cycle grow -> tremble -> snap ->
    recoil; the others creep down and back, swelling and settling."""

    def __init__(self, x, root, reach, r_max, w_neck, releases, rng):
        self.x, self.root = x, root    # root: where the neck leaves the coat
        self.reach = reach             # how low its head may hang
        self.r_max, self.w_neck = r_max, w_neck
        self.releases = releases
        self.rng = rng
        self.phase = 'grow'
        self.age = rng.uniform(0.0, 4.0) if releases else 0.0
        self.dur = rng.uniform(4.0, 6.5)
        self.len0 = 3.0
        self.len_snap = self.len0
        self.target = rng.uniform(0.4, 1.0)
        self.level = rng.uniform(0.3, 0.9)
        self.length, self.r, self.pinch, self.wob = self.len0, 3.0, 0.0, 0.0

    def max_len(self):
        return max(4.0, self.reach - self.root - self.r_max)

    def head_y(self):
        return self.root + self.length

    def update(self, t, dt, spawn):
        self.age += dt
        if not self.releases:          # creep toward a slowly changing level
            if self.age > self.dur:
                self.age, self.dur = 0.0, self.rng.uniform(4.0, 8.0)
                self.target = self.rng.uniform(0.35, 1.0)
            self.level += (self.target - self.level) * (1 - math.exp(-dt / 2.5))
            lv = self.level
            self.length = self.len0 + (self.max_len() - self.len0) * lv
            self.r = 3.0 + (self.r_max - 3.0) * math.sqrt(lv)
            self.wob = 0.035 * math.sin(t * 1.9 + self.x)
            return
        if self.phase == 'grow':
            p = _clamp(self.age / self.dur)
            self.length = self.len0 + (self.max_len() - self.len0) * p ** 1.7
            self.r = 2.4 + (self.r_max - 2.4) * math.sqrt(p)
            self.pinch, self.wob = 0.0, 0.0
            if p >= 1.0:
                self.phase, self.age = 'tremble', 0.0
        elif self.phase == 'tremble':  # heavy now: it shivers, the neck thins, it lets go
            p = _clamp(self.age / 0.75)
            self.length = self.max_len() + 4.0 * _smooth(p)
            self.r = self.r_max
            self.pinch = _smooth(p)
            self.wob = 0.08 * math.sin(self.age * 2 * math.pi * 3.0) * (1 - 0.5 * p)
            if p >= 1.0:
                spawn(self.x, self.head_y(), self.r)
                self.len_snap = self.length - self.r
                self.phase, self.age = 'recoil', 0.0
                # what stays behind this very frame: a thin thread, its tip a droplet
                self.length, self.r, self.pinch, self.wob = self.len_snap, 2.0, 0.5, 0.0
        else:                            # the thread draws back up, viscous, a little bounce
            p = _clamp(self.age / 1.9)
            q = 1 - (1 - p) ** 2
            bounce = 0.08 * math.sin(p * math.pi * 2.0) * (1 - p)
            self.length = self.len_snap + (self.len0 - self.len_snap) * (q + bounce)
            self.r = 2.0 + 0.6 * p
            self.pinch = 0.5 * (1 - p)
            self.wob = 0.0
            if p >= 1.0:
                self.phase, self.age = 'grow', 0.0
                self.dur = self.rng.uniform(3.8, 7.0)


# -- the backdrop -------------------------------------------------------------------

class Backdrop:
    # (x, head radius, neck width, releases, how low the head may hang). The gauge
    # disks (centers (180, 196), (540, 196), radius 158) leave bare the corners,
    # the top margin and the gap at x ~338-382: drips that let go fall in the gap
    # and down the side margins; the others hang clear of the disks' tops.
    SITES = ((18, 7.0, 6.0, True, 78), (58, 10.5, 9.0, False, 84), (298, 8.0, 7.0, False, 78),
             (360, 9.5, 7.2, True, 122), (426, 6.2, 6.0, False, 56), (664, 10.5, 9.0, False, 84),
             (702, 7.0, 6.0, True, 70))

    def __init__(self):
        self.rng = random.Random(0xBEAD5)
        rng = self.rng
        self.last = None
        self.lut = [[v * q // 32 for v in range(256)] for q in range(33)]
        # color by height: the candy body, its shadow, its inner light
        self.g_body = _vgrad(lambda c: tuple(int(v) for v in c))
        self.g_dark = _vgrad(lambda c: _candy(c, 1.0, 0.27), 0.12)   # shadows run deeper in hue
        self.g_lite = _vgrad(lambda c: _candy(c, 0.68, 1.25))

        self._build_light()
        self._build_coat()
        self._build_pool()

        self.drips = []
        for x, r_max, w_neck, rel, reach in self.SITES:
            root = self.coat_edge(x) - 3
            self.drips.append(Drip(x, root, reach, r_max, w_neck, rel, random.Random(rng.random())))
        self.beads = []                  # [x, y, r, vy, land_y]
        self.drops = []                  # splash droplets [x, y, vx, vy, r, land_y]
        self.splashes = []               # [x, y, size, age, jet bead released]
        # sprites, all made now so no frame waits on one
        self.heads = {}
        for d in self.drips:
            for k in range(8, int(d.r_max * 4 * 1.1) + 3):
                self._head(k / 4)
        self.necks = {}
        for w_neck in {d.w_neck for d in self.drips}:
            for k in range(5):
                self._neck_master(w_neck, k)
        self.stretched = OrderedDict()   # ('neck', w, pinch step, rows) / ('jet', w, rows) -> (masks, cx)
        self.painted = OrderedDict()     # (id of a body mask, x, y) -> (its masks, the colored sprite)
        self.bead_sprites = {}
        for r in {d.r_max for d in self.drips if d.releases}:
            for k in range(10):
                self._bead_sprite(r, k)
        for r in (2.0, 2.5, 3.0):
            for k in range(6):
                self._bead_sprite(r, k)
        self.trails = {}
        for r in {d.r_max for d in self.drips if d.releases}:
            self._trail(int(r * 1.3) | 1, 8)
        self.fade = Image.new("L", (24, 400), 255)
        fp = self.fade.load()
        for y in range(6):
            for x in range(24):
                fp[x, y] = int(255 * _smooth((y + 0.5) / 6))

    # -- static builds --------------------------------------------------------------
    def _build_light(self):
        """The ink backdrop at 1/4 size, and the soft lights' masks."""
        base = Image.new("RGB", (LW, LH))
        px = base.load()
        cool, warm = _pal(0.08), _pal(0.97)
        for y in range(LH):
            yy = (y + 0.5) * LOW
            fy = yy / H
            for x in range(LW):
                fx = (x + 0.5) / LW
                # ink: deep navy-violet, plum toward the pool, darker corners
                r, g, b = 10 + 10 * fy, 6 + 2 * (1 - fy), 26 + 10 * fy
                v = 1 - 0.55 * ((fx - 0.5) ** 2 * 2.0 + (fy - 0.5) ** 2 * 1.4)
                # the coat's cool light falls on the top, the pool's pink glow on the bottom
                top = 0.55 * math.exp(-yy / 22.0)
                bot = 0.34 * math.exp(-max(0.0, FAR - yy) / 24.0)
                px[x, y] = tuple(int(c * v + top * a + bot * p)
                                 for c, a, p in zip((r, g, b), cool, warm))
        self.base = base
        self.glow_mask = {s: _soft(s) for s in (12, 16, 32)}
        self.glow_cache = {}
        self.levels = {}
        # slow lava light: each blob is three soft lights wandering around a center
        rng = self.rng
        self.blobs = []
        for t_col, size, cx, cy, lvl in ((0.06, 84, 0.15, 0.42, 0.40), (0.68, 96, 0.50, 0.56, 0.46),
                                         (0.16, 80, 0.86, 0.40, 0.38), (0.93, 84, 0.28, 0.86, 0.42),
                                         (0.82, 80, 0.78, 0.78, 0.42)):
            parts = []
            for _ in range(3):
                sz = int(size * rng.uniform(0.5, 0.75))
                parts.append((_soft(sz, 0.36), rng.uniform(0.09, 0.15) * LW, rng.uniform(0.08, 0.14) * LH,
                              rng.uniform(0.05, 0.11), rng.uniform(0.05, 0.10),
                              rng.uniform(0, 6.3), rng.uniform(0, 6.3)))
            self.blobs.append((_pal(t_col), cx * LW, cy * LH, rng.uniform(0.10, 0.18) * LW,
                               rng.uniform(0.08, 0.14) * LH, rng.uniform(0.020, 0.036),
                               rng.uniform(0.020, 0.036), rng.uniform(0, 6.3), rng.uniform(0, 6.3),
                               lvl, parts))

    def _build_coat(self):
        """The candy tube along the top edge, lit per pixel. It never moves;
        light glints run along it."""
        sites = [(s[0], s[2]) for s in self.SITES]

        def edge(x):
            e = (9.5 + 2.4 * math.sin(x / 61 + 0.7) + 1.4 * math.sin(x / 23 + 2.1)
                 + 0.5 * math.sin(x / 9.1 + 0.4))
            for s, w in sites:         # the coat sags where a drip leaves it
                e += 0.85 * w * math.exp(-((x - s) / (w + 7)) ** 2)
            return e
        self.coat_edge = edge
        ch = 28
        self.coat_h = ch
        body = Image.new("L", (W, ch))
        shd = Image.new("L", (W, ch))
        lit = Image.new("L", (W, ch))
        spc = Image.new("L", (W, ch))
        pb, ps, pl, pp = body.load(), shd.load(), lit.load(), spc.load()
        for x in range(W):
            e = edge(x + 0.5)
            de = edge(x + 1.0) - edge(x)
            # a tube: its center 42 % of the way down, radius reaching the lip
            c, R = e * 0.42, e * 0.58
            for y in range(ch):
                cov = _clamp(e - y)
                if cov <= 0:
                    break
                v = _clamp((y + 0.5 - c) / R, -0.97, 0.97)
                ny = v
                nz = math.sqrt(1 - v * v)
                nx = -de * max(0.0, v) * 1.6
                s = _shade(*_norm((nx, ny, nz)), 'h')
                pb[x, y] = int(255 * cov)
                ps[x, y] = int(255 * s[0])
                pl[x, y] = int(255 * s[1])
                pp[x, y] = int(255 * s[2])
        color = self.g_body.crop((0, 0, W, ch))
        color.paste(self.g_dark.crop((0, 0, W, ch)), (0, 0), shd)
        color.paste(self.g_lite.crop((0, 0, W, ch)), (0, 0), lit)
        color.paste((255, 255, 255), (0, 0), spc.point(lambda v: v * 0.7))
        self.coat_rgb, self.coat_body = color, body
        self.coat_spec = spc
        win = Image.new("L", (W * 2, 1))
        wp = win.load()
        for x in range(W * 2):
            wp[x, 0] = int(200 * math.exp(-((x - W) / 46.0) ** 2))
        self.glint_row = win

    def _build_pool(self):
        """The pool: a glossy neon-pink surface seen a little from above, its far
        edge just under the gauges. Lit once; reflections, rings, shimmer and
        splashes move over it."""
        ph = H - POOL_TOP
        self.pool_far = lambda x: FAR + 1.4 * math.sin(x / 83 + 1.0) + 0.7 * math.sin(x / 31 + 2.0)
        body = Image.new("L", (W, ph))
        rgb = Image.new("RGB", (W, ph))
        pb, pr = body.load(), rgb.load()
        hot, deep, lip, sheen_c = (255, 34, 158), (58, 0, 54), (255, 212, 240), (255, 120, 205)
        for x in range(W):
            f = self.pool_far(x + 0.5)
            for y in range(ph):
                yy = POOL_TOP + y + 0.5
                cov = _clamp(yy - f + 0.5)
                if cov <= 0:
                    continue
                d = _clamp((yy - f) / (H - f))           # 0 far edge .. 1 near
                # fresnel: the far surface mirrors the glow, the near one shows deep candy
                col = [a + (b - a) * d ** 0.65 for a, b in zip(hot, deep)]
                sheen = 0.16 * math.exp(-((d - 0.42) / 0.2) ** 2)
                col = [c + (l - c) * sheen for c, l in zip(col, sheen_c)]
                # the far edge: a bright meniscus with the surface turning dark just under it
                under = 1 - 0.32 * math.exp(-((yy - f - 2.9) / 1.0) ** 2)
                rim = 0.78 * math.exp(-((yy - f - 0.8) / 0.75) ** 2)
                col = [c * under + (l - c * under) * rim for c, l in zip(col, lip)]
                pb[x, y] = int(255 * cov)
                pr[x, y] = tuple(int(c) for c in col)
        self.pool_body, self.pool_rgb = body, rgb
        rim = Image.new("L", (W, 14))           # where a glint runs along the meniscus
        rp = rim.load()
        for x in range(W):
            f = self.pool_far(x + 0.5)
            for y in range(14):
                v = math.exp(-((POOL_TOP + y + 0.5 - f - 0.9) / 0.9) ** 2)
                rp[x, y] = int(255 * v * _clamp(POOL_TOP + y + 1 - f))
        self.pool_rim = rim
        # the light above mirrors in the pool: strongest at the far edge
        self.refl_top = int(FAR - 2.5)
        rh = H - self.refl_top
        fade = Image.new("L", (1, rh))
        for y in range(rh):
            fade.putpixel((0, y), int(255 * (0.62 - 0.5 * y / rh)))
        self.refl_fade = Image.merge("RGB", (fade.resize((W, rh)),) * 3)
        self.refl_mask = body.crop((0, self.refl_top - POOL_TOP, W, ph))
        # shimmer: soft light drifting across the surface (a texture that wraps)
        tex = Image.new("L", (W * 3, ph))
        d = ImageDraw.Draw(tex)
        rng = self.rng
        for _ in range(16):
            x = rng.uniform(0, W)
            y = FAR - POOL_TOP + rng.uniform(8, 15)
            w = rng.uniform(25, 90)
            v = int(rng.uniform(50, 120))
            for k in range(3):
                d.ellipse((x + k * W - w, y - 2.2, x + k * W + w, y + 2.2), fill=v)
        tex = tex.filter(ImageFilter.GaussianBlur(3.0)).crop((W, 0, 2 * W, ph))
        self.shimmer = Image.new("L", (W * 2, ph))
        self.shimmer.paste(tex, (0, 0))
        self.shimmer.paste(tex, (W, 0))
        self.rings = {}
        for rx in range(8, 176, 6):
            self.rings[rx] = _ring(rx, rx * 0.15, 0.15 + rx / 110)
        self.reflect = _soft(24, 0.35).resize((16, 34), Image.BILINEAR)

    # -- cached sprites -------------------------------------------------------------
    def _head(self, r):
        key = round(r * 4)
        s = self.heads.get(key)
        if s is None:
            r = key / 4
            s = self.heads[key] = _drop_sprite(r, r * 1.35, r, 0.38)
        return s

    def _neck_master(self, w_neck, k):
        key = (w_neck, k)
        s = self.necks.get(key)
        if s is None:
            s = self.necks[key] = _neck_sprite(w_neck + 12, w_neck, 72, k / 4)
        return s

    NECKS_KEPT = 256            # stretched necks and jets kept, a few KB each: 95 % of the asks find one

    def _kept(self, key):
        """A stretched neck or jet made before, or None (sizes repeat: a drip
        that creeps keeps its length for many frames)."""
        made = self.stretched.get(key)
        if made is not None:
            self.stretched.move_to_end(key)
        return made

    def _keep(self, key, made):
        self.stretched[key] = made
        if len(self.stretched) > self.NECKS_KEPT:
            self.stretched.popitem(last=False)
        return made

    def _neck(self, w_neck, length, pinch):
        k, h = round(_clamp(pinch) * 4), max(2, int(length))
        made = self._kept(('neck', w_neck, k, h))
        if made is not None:
            return made
        (body, shd, lit, spc), cx = self._neck_master(w_neck, k)
        size = (body.width, h)
        body = body.resize(size, Image.BILINEAR)
        body = ImageChops.multiply(body, self.fade.crop((0, 0) + size))
        return self._keep(('neck', w_neck, k, h),
                          ([body] + [m.resize(size, Image.BILINEAR) for m in (shd, lit, spc)], cx))

    def _jet(self, w_neck, length):
        """A neck stood upside down: the jet column, its flare in the pool."""
        h = max(2, int(length))
        made = self._kept(('jet', w_neck, h))
        if made is not None:
            return made
        (body, shd, lit, spc), cx = self._neck_master(w_neck, 0)
        size = (body.width, h)
        flip = Image.FLIP_TOP_BOTTOM
        ms = [m.resize(size, Image.BILINEAR).transpose(flip) for m in (body, shd, lit, spc)]
        ms[0] = ImageChops.multiply(ms[0], self.fade.crop((0, 0) + size).transpose(flip))
        return self._keep(('jet', w_neck, h), (ms, cx))

    def _bead_sprite(self, r, k):
        """A falling bead of radius r, stretched by speed level k (0 = round)."""
        key = (round(r * 10), k)
        s = self.bead_sprites.get(key)
        if s is None:
            r = key[0] / 10
            s = self.bead_sprites[key] = _drop_sprite(r * (1 - 0.03 * k), r * (1 + 0.18 * k),
                                                      r * (1 + 0.05 * k), 0.15)
        return s

    def _trail(self, w, n):
        """A soft streak n px long, w px wide, brightest at its foot."""
        m = self.trails.get(w)
        if m is None:
            m = self.trails[w] = Image.new("L", (w, 80))
            px = m.load()
            c = (w - 1) / 2
            for y in range(80):
                fy = ((y + 0.5) / 80) ** 1.8
                for x in range(w):
                    u = (x - c) / (w / 2)
                    px[x, y] = int(210 * fy * math.exp(-u * u * 2.5))
        return m.resize((w, n), Image.BILINEAR)

    # -- painting -------------------------------------------------------------------
    def _paint(self, img, masks, x, y):
        """Paint lit masks at (x, y) through the height-graded colors. The
        colored sprite is kept for the next frames: a drip that creeps or hangs
        is painted with the same masks in the same place over and over."""
        body, shd, lit, spc = masks
        key = (id(body), x, y)
        kept = self.painted.get(key)
        if kept is not None and kept[0] is body and kept[1] is shd and kept[2] is lit:
            self.painted.move_to_end(key)
            color = kept[3]
        else:
            box = (x, y, x + body.width, y + body.height)
            color = self.g_body.crop(box)
            color.paste(self.g_dark.crop(box), (0, 0), shd)
            color.paste(self.g_lite.crop(box), (0, 0), lit)
            self.painted[key] = (body, shd, lit, color)     # holds the masks: their ids stay theirs
            if len(self.painted) > 64:
                self.painted.popitem(last=False)
        img.paste(color, (x, y), body)
        img.paste((255, 255, 255), (x, y), spc)

    def _glow(self, small, x, y, size, color, level):
        q = round(_clamp(level) * 16)
        if q <= 0:
            return
        m = self.glow_cache.get((size, q))
        if m is None:
            m = self.glow_cache[(size, q)] = self.glow_mask[size].point(lambda v: v * q // 16)
        small.paste(color, (int(x / LOW - size / 2 + 0.5), int(y / LOW - size / 2 + 0.5)), m)

    # -- the frame ------------------------------------------------------------------
    def render(self, t):
        dt = 0.0 if self.last is None else _clamp(t - self.last, 0.0, 0.2)
        self.last = t
        self._step(t, dt)

        small = self.base.copy()
        for c, cx, cy, ax, ay, fx, fy, px_, py_, lvl, parts in self.blobs:
            bx = cx + ax * math.sin(t * fx + px_)
            by = cy + ay * math.sin(t * fy + py_)
            for m, rx, ry, f1, f2, p1, p2 in parts:
                x = bx + rx * math.sin(t * f1 + p1)
                y = by + ry * math.sin(t * f2 + p2)
                small.paste(c, (int(x - m.width / 2), int(y - m.height / 2)),
                            self._level(m, lvl))
        for d in self.drips:
            hy = d.head_y()
            self._glow(small, d.x, hy, 12, _pal(_t_of_y(hy)), 0.20 + 0.035 * d.r)
        for b in self.beads:
            self._glow(small, b[0], b[1] - 4, 16, _pal(_t_of_y(b[1])), 0.55)
        for s in self.splashes:
            if s[3] < 0.9:
                self._glow(small, s[0], s[1] - 8, 32, _pal(0.94), 0.55 * (1 - s[3] / 0.9) ** 1.5)
        img = small.resize((W, H), Image.BILINEAR)

        img.paste(self.coat_rgb, (0, 0), self.coat_body)
        for d in self.drips:
            self._paint_drip(img, d)
        gx = (t * 62) % (W + 700) - 350           # a glint running along the coat
        win = nearest(self.glint_row.crop((int(W - gx), 0, int(2 * W - gx), 1)), (W, self.coat_h))
        img.paste((255, 255, 255), (0, 0), ImageChops.multiply(self.coat_spec, win))

        self._paint_pool(img, small, t)
        for x, y, size, age, gone in self.splashes:
            h = self._jet_height(size, age)
            if h >= 2:
                w = 7.2 if size > 8 else 6.0
                masks, cx = self._jet(w, h + 6)
                self._paint(img, masks, int(x - cx + 0.5), int(y - h - 3))
                hm, (hx, hy) = self._head(w / 2 + (0.2 if gone else 1.0))
                self._paint(img, hm, int(x - hx + 0.5), int(y - h - 2 - hy + 0.5))
        for b in self.beads:
            x, y, r, vy = b[0], b[1], b[2], b[3]
            n = int(min(70, vy * 0.085))
            if n >= 4:                            # the streak it leaves at speed
                w = int(r * 1.3) | 1
                m = self._trail(w, n)
                y0 = int(y - n - r * 0.2)
                box = (int(x - w / 2), y0, int(x - w / 2) + w, y0 + n)
                img.paste(self.g_lite.crop(box), box[:2], m)
            k = min(9, int(vy / 70))
            masks, (cx, cy) = self._bead_sprite(r, k)
            self._paint(img, masks, int(x - cx + 0.5), int(y - cy + 0.5))
        for p in self.drops:
            k = min(5, int(abs(p[3]) / 70))
            masks, (cx, cy) = self._bead_sprite(p[4], k)
            self._paint(img, masks, int(p[0] - cx + 0.5), int(p[1] - cy + 0.5))
        return img

    def _level(self, m, lvl):
        """Mask m at lvl opacity, cached (only for long-lived masks)."""
        q = round(_clamp(lvl) * 32)
        key = (id(m), q)
        c = self.levels.get(key)
        if c is None:
            c = self.levels[key] = m.point(self.lut[q])
        return c

    def _paint_drip(self, img, d):
        top = int(d.root - 4)
        length = d.length + d.root - top
        masks, cx = self._neck(d.w_neck, length, d.pinch)
        self._paint(img, masks, int(d.x - cx + 0.5), top)
        r = d.r * (1 + d.wob)
        if r >= 2.0:
            hm, (hx, hy) = self._head(r)
            self._paint(img, hm, int(d.x - hx + 0.5), int(d.head_y() - hy + 0.5))

    def _paint_pool(self, img, small, t):
        top = POOL_TOP
        img.paste(self.pool_rgb, (0, top), self.pool_body)
        ph = H - top
        # what glows above the pool (lava light, splash flares) mirrors in it
        rt = self.refl_top
        src = small.crop((0, (2 * rt - H) // LOW, LW, rt // LOW + 1)).transpose(Image.FLIP_TOP_BOTTOM)
        refl = ImageChops.multiply(src.resize((W, H - rt), Image.BILINEAR), self.refl_fade)
        img.paste(ImageChops.add(img.crop((0, rt, W, H)), refl), (0, rt), self.refl_mask)
        sx = int(t * 9) % W
        sh = ImageChops.multiply(self.shimmer.crop((sx, 0, sx + W, ph)), self.pool_body)
        img.paste((255, 170, 225), (0, top), sh)
        gx = W + 350 - (t * 47) % (W + 700)       # a glint running back along the meniscus
        win = nearest(self.glint_row.crop((int(W - gx), 0, int(2 * W - gx), 1)), (W, 14))
        img.paste((255, 228, 246), (0, top), ImageChops.multiply(self.pool_rim, win))
        for b in self.beads:                       # a falling bead lights the pool below it
            near = 1 - (b[4] - b[1]) / 140
            if near > 0:
                m = self._level(self.reflect, 0.8 * near * near)
                c = _candy(_pal(_t_of_y(b[1])), 0.8, 1.2)
                img.paste(c, (int(b[0] - 8), int(b[4] - 10)), m)
        for x, y, size, age, _ in self.splashes:
            for lag, lvl in ((0.0, 1.0), (0.32, 0.6)):
                a = age - lag
                if a <= 0:
                    continue
                rx = 8 + 70 * a ** 0.85
                fade = (1 - a / 2.4) if a < 2.4 else 0.0
                if fade <= 0:
                    continue
                key = min(self.rings, key=lambda k: abs(k - rx))
                crest, trough = self.rings[key]
                level = _clamp(fade ** 1.6 * lvl * (0.55 + 0.1 * size))
                box = (int(x - crest.width / 2), int(y - crest.height / 2))
                clip = self.pool_body.crop((box[0], box[1] - top, box[0] + crest.width,
                                            box[1] - top + crest.height))
                img.paste((70, 0, 52), box, ImageChops.multiply(trough.point(self.lut[round(level * 22)]), clip))
                img.paste((255, 190, 232), box, ImageChops.multiply(crest.point(self.lut[round(level * 32)]), clip))

    # -- simulation -----------------------------------------------------------------
    def _step(self, t, dt):
        rng = self.rng

        def spawn(x, y, r):
            land = self.pool_far(x) + rng.uniform(7, 13)
            self.beads.append([x, y, r, 30.0, land])
        for d in self.drips:
            d.update(t, dt, spawn)
        keep = []
        for b in self.beads:
            b[3] += GRAVITY * dt
            b[1] += b[3] * dt
            if b[1] + b[2] * 0.5 >= b[4]:
                self._splash(b[0], b[4], b[2])
                continue
            keep.append(b)
        self.beads = keep
        keep = []
        for p in self.drops:
            p[3] += GRAVITY * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            if p[1] > p[5] and p[3] > 0:
                continue
            keep.append(p)
        self.drops = keep
        for s in self.splashes:
            s[3] += dt
            if not s[4] and s[3] >= 0.05 + JET_S / 2:   # the jet's tip lets a bead go
                s[4] = True
                h = self._jet_height(s[2], s[3])
                self.drops.append([s[0], s[1] - h - 2, rng.uniform(-5, 5), -45.0,
                                   3.0 if s[2] > 8 else 2.5, s[1]])
        self.splashes = [s for s in self.splashes if s[3] < 3.0]

    def _splash(self, x, y, r):
        rng = self.rng
        self.splashes.append([x, y, r, 0.0, False])
        for k in range(int(3 + r * 0.4)):         # the crown throws droplets out
            a = math.radians(rng.uniform(-50, 50))
            v = rng.uniform(100, 165)
            self.drops.append([x + rng.uniform(-4, 4), y - 2, v * math.sin(a) * 0.8, -v * math.cos(a),
                               rng.choice((2.0, 2.5, 3.0)), y + rng.uniform(-2, 4)])

    @staticmethod
    def _jet_height(r, age):
        """The jet that rises where a bead landed, then sinks back."""
        p = (age - 0.05) / JET_S
        return (14 + 1.6 * r) * math.sin(math.pi * p) ** 2 if 0 < p < 1 else 0.0

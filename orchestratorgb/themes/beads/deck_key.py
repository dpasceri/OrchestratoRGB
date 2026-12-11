"""The beads key: one big glossy candy drop that holds the theme's whole fade,
teal crown at its tip, then cyan, royal blue, violet, neon pink in its base.

A bead of the theme passes through it once a loop. Light gathers in the crown
and sinks through the fade as a slow swell, each colour brightening as it
passes and the drop bulging a little round it; it lands in the base, which
fills with pink light and lets a bead down on a thinning neck; the neck snaps,
the bead falls clear and fades into the night, and the drop springs back, a
glint running up its edge. The rest of the time the drop breathes, its colours
rocking like liquid and the lamp's streak drifting on its shoulder. The
sleeping key shows the drop with the bead just let go beneath it.

Drawn at 2x and scaled down. The drop, the neck and the bead are one mask,
blurred and cut again so they join and part like liquid; the gloss (the lamp's
streak, the light gathered low inside, the lit edge, the bloom) is worked out
from that mask, so it follows the drop as it moves. Every motion is a whole
number of cycles per loop, or over well before the loop ends.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from orchestratorgb.map.linkmap import palette
from orchestratorgb.engine.stretch import nearest

LOOP_S = 4.0
POSTER_S = 45 / 18                        # the bead just let go, falling clear
KEY = 160
SS = 2                                    # drawn at 2x
S = KEY * SS
TWO_PI = 2 * math.pi

# the drop at rest, key px
CX = 80.0
TOP, BOTTOM, WIDTH = 10.0, 113.5, 82.0
PLUMP = 0.92                              # 0 a ball, 1 a classic teardrop, more = pointier
N = 120                                   # outline points
BREATH = 2.4                              # the drop's slow stretch, px, two breaths a loop

# height in the drop (0 tip .. 1 base) -> place in the theme's fade: the teal
# crown and the cyan get the tip and the shoulder, the pink a generous base
STOPS = ((0.0, 0.0), (0.14, 0.05), (0.30, 0.11), (0.44, 0.22), (0.60, 0.45), (0.80, 0.75), (1.0, 1.0))
SOFTEN = 5.0                              # the fade's corners rounded over this many px
BOW = 7.0                                 # its bands sag this much in the middle (roundness)

# the bead's trip (seconds into the loop)
T_SINK0, T_SINK1 = 0.2, 1.8               # light gathers in the crown / lands in the base
T_FORM, T_GO = 1.75, 2.45                 # the bead starts under the base / its neck snaps
BEAD_R = 11.5
HANG = 5.5 + 1.45 * BEAD_R                # how far the bead sinks on its neck before the snap, px
SAG = 3.5                                 # the base sags this far under the bead's weight, px
FALL_G = 300.0                            # the free bead's fall, px/s^2
FADE_T, FADE_S = 0.05, 0.19               # it starts to fade this long after the snap, over this long
FLASH_S = 0.22                            # the lower drop brightens at the snap, dying away over this long
GLINT_S = 0.34                            # the snap sends a glint up the edge for this long
GLOW_S = 0.5                              # the base's glow dies away over this long after the snap
DRAG = 5.0                                # the sinking light drags the fade down this far, px
LOBE = 10.0                               # ... and hangs this much lower in the middle, px

HEART = (0.64, 30, 13, 0.60, 0.10)        # the lit heart, in the royal blue: height in the drop, radii,
                                          # how much more of its colour, how much white

PAD = 24 * SS                             # the fade is taller than the key, to slide in
GRID_X, GRID_Y = 20, 32                   # the mesh the fade is bent on


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def _lut(fn):
    return [max(0, min(255, int(fn(v)))) for v in range(256)]


def _rgb(mask):
    return Image.merge('RGB', (mask, mask, mask))


def _blur(img, r):
    return img.filter(ImageFilter.GaussianBlur(r * SS))


def _shift(img, dx, dy):
    """img moved by (dx, dy) key px."""
    return img.transform((S, S), Image.AFFINE, (1, 0, -dx * SS, 0, 1, -dy * SS))


def _ellipse(d, cx, cy, rx, ry, fill):
    d.ellipse(((cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS, (cy + ry) * SS), fill=fill)


def _lit(color, mask, more, white):
    """Light through mask (L): `more` of the colour that is there, a little white."""
    return ImageChops.add(ImageChops.multiply(color, _rgb(mask.point(_lut(lambda v: v * more)))),
                          _rgb(mask.point(_lut(lambda v: v * white))))


def _place(f):
    for (p0, v0), (p1, v1) in zip(STOPS, STOPS[1:]):
        if f <= p1:
            return v0 + (v1 - v0) * (f - p0) / (p1 - p0)
    return 1.0


def _make_fade():
    """The fade, top to bottom of the drop, as a tall image to bend."""
    h = S + 2 * PAD
    col = Image.new('RGB', (3, h))
    px = col.load()
    for y in range(h):
        f = ((y - PAD) / SS - TOP + 3) / (BOTTOM + 6 - TOP)
        color = palette(_place(max(0.0, min(1.0, f))))
        px[0, y] = px[1, y] = px[2, y] = tuple(int(round(c)) for c in color)
    return nearest(col.filter(ImageFilter.BoxBlur(SOFTEN * SS)).crop((1, 0, 2, h)), (S, h))


def _make_stripe():
    """A soft band across the same tall image: the sinking light, bent with the fade."""
    h = S + 2 * PAD
    col = Image.new('L', (1, h))
    col.putdata([int(255 * math.exp(-((y - h / 2) / (13.0 * SS)) ** 2)) for y in range(h)])
    return nearest(col, (S, h))


def _make_background():
    """The theme's night: deep indigo, a violet glow behind the drop."""
    col = Image.new('RGB', (1, S))
    col.putdata([(int(7 + 4 * y / S), int(5 - y / S), int(25 - 6 * y / S)) for y in range(S)])
    halo = Image.new('L', (KEY, KEY))
    ImageDraw.Draw(halo).ellipse((30, 16, 130, 128), fill=255)
    halo = halo.filter(ImageFilter.GaussianBlur(24)).resize((S, S), Image.BILINEAR)
    return ImageChops.add(nearest(col, (S, S)),
                          ImageChops.multiply(Image.new('RGB', (S, S), (24, 18, 66)), _rgb(halo)))


LUT_JOIN = _lut(lambda v: (v - 128) * 5 + 128)            # blurred shapes cut again: liquid joins
LUT_DEPTH = _lut(lambda v: (v - 128) * 2)                 # 0 at the edge .. 255 well inside
LUT_SHADE = _lut(lambda v: 255 * (0.70 + 0.30 * (v / 255) ** 0.8))
LUT_EDGE = _lut(lambda v: 0.22 * 255 * max(0.0, 1 - (v - 128) / 127) ** 1.5)
LUT_INNER = _lut(lambda v: (v - 150) * 4)
LUT_INNER2 = _lut(lambda v: (v - 142) * 6)
LUT_SPEC = _lut(lambda v: v * 1.9)
LUT_BLOOM = [_lut(lambda v, k=k: v * k) * 3 for k in (0.55, 0.38, 0.22)]
_PEAK = max(math.sin(a) * math.sin(a / 2) ** PLUMP for a in (i * math.pi / 400 for i in range(401)))
_STATIC = {}


def _static():
    """The pictures that never change, made on the first frame."""
    if not _STATIC:
        made = {}
        g = Image.linear_gradient('L').resize((S, S)).rotate(38, resample=Image.BILINEAR)
        # dark up on the left -> light low on the right: where the rim light falls
        made['rimwin'] = g.point(_lut(lambda v: 40 + 215 * (v / 255) ** 2.2))
        # the body's own shading: a little deeper up on the left
        made['diag'] = _rgb(g.point(_lut(lambda v: 255 * (0.84 + 0.16 * _smooth((v - 90) / 110)))))
        made['lift'] = Image.new('RGB', (S, S), (40, 40, 40))
        heart = Image.new('L', (S, S))                    # the lit heart, low in the drop
        _ellipse(ImageDraw.Draw(heart), CX + 2, TOP + (BOTTOM - TOP) * HEART[0], HEART[1], HEART[2], 255)
        made['heart'] = _blur(heart, 10.0)
        row = Image.new('L', (S, 1))                      # the sinking light is brightest in the middle
        row.putdata([int(255 * (0.4 + 0.6 * math.exp(-((x / SS - CX) / 26.0) ** 2))) for x in range(S)])
        made['sides'] = nearest(row, (S, S))
        col = Image.new('L', (1, S))                      # the drop's lower two thirds, for the snap's glow
        col.putdata([int(255 * (0.2 + 0.8 * _smooth((y / SS - TOP) / (BOTTOM - TOP) / 0.5 - 0.3)))
                     for y in range(S)])
        made['lower'] = nearest(col, (S, S))
        made['bg'] = _make_background()
        made['fade'] = _make_fade()
        made['stripe'] = _make_stripe()
        _STATIC.update(made)                              # all at once: another thread may be asking
    return _STATIC


def _pose(t):
    """Everything that moves, at loop time t: the drop's stretch (px), how far
    its base sags (px), the bead (y, radius, neck half-width or 0, gloss 0..1,
    how solid 0..1) or None, the light sinking inside (place 0 tip .. 1 base,
    strength) or None, the glow it leaves in the base (0..1), and as the bead
    lets go the glint running up the edge (height, strength) or None and how
    much the lower drop brightens (0..1)."""
    stretch = BREATH * math.sin(TWO_PI * 2 * t / LOOP_S)
    sag, bead = 0.0, None
    if T_FORM <= t < T_GO:                              # the bead swells under the base, sinks on its neck
        p = (t - T_FORM) / (T_GO - T_FORM)
        sag = SAG * _smooth(p)
        r = BEAD_R * (0.8 + 0.2 * _smooth(p * 2.0))     # a broad swell of the base first, then a bead
        bead = (BOTTOM + 0.75 * stretch + sag - r + (HANG + 0.45 * BEAD_R) * p ** 1.4, r,
                0.7 + 5.0 * (1 - p) ** 1.2, _smooth((p - 0.45) / 0.3), 1.0)
    elif t >= T_GO:                                     # the neck has snapped: it falls, the drop recoils
        tau = t - T_GO
        sag = SAG * math.exp(-tau / 0.13) * math.cos(TWO_PI * 1.6 * tau)
        stretch -= 3.2 * math.exp(-tau / 0.32) * math.sin(TWO_PI * 2.3 * tau)
        solid = 1 - _smooth((tau - FADE_T) / FADE_S)
        if solid > 0:
            y = (BOTTOM + 0.75 * BREATH * math.sin(TWO_PI * 2 * T_GO / LOOP_S) + SAG - 0.55 * BEAD_R + HANG
                 + 1.4 * (HANG + 0.45 * BEAD_R) / (T_GO - T_FORM) * tau + 0.5 * FALL_G * tau * tau)
            bead = (y, BEAD_R, 0.0, 1.0, solid)
    wave, pool = None, 0.0
    if T_SINK0 <= t < T_GO + GLOW_S:
        place = 0.06 + 0.84 * min(1.0, (t - T_SINK0) / (T_SINK1 - T_SINK0)) ** 1.5
        arrived = _smooth((place - 0.62) / 0.26)
        # gentler in the crown, where the fade is already bright
        strength = (_smooth((t - T_SINK0) / 0.4) * (1 - arrived)
                    * (0.5 + 0.5 * _smooth((place - 0.22) / 0.3)))
        if strength > 0.004:
            wave = (place, strength)
        pool = arrived if t < T_GO else (1 - (t - T_GO) / GLOW_S) ** 1.5
    glint = None                                        # the snap: light runs up the edge
    if T_GO <= t < T_GO + GLINT_S:
        q = (t - T_GO) / GLINT_S
        glint = (BOTTOM - 6 - 52 * q ** 0.8, _smooth(q / 0.15) * (1 - q) ** 1.3)
    # ... and the lower drop brightens as the neck thins, most just after the snap
    since = t - T_GO - 0.04
    flash = math.exp(-(since / 0.14) ** 2) if since < 0 else math.exp(-since / FLASH_S)
    return stretch, sag, bead, wave, pool, glint, flash


def _outline(stretch, sag, wave):
    """The drop's outline (key px), tip first, clockwise; its top and bottom."""
    top = TOP - 0.25 * stretch
    bottom = BOTTOM + 0.75 * stretch
    width = WIDTH * (1 - 0.45 * stretch / (BOTTOM - TOP))
    pts = []
    for i in range(N):
        a = TWO_PI * i / N
        h = (1 - math.cos(a)) / 2
        x = math.sin(a) * abs(math.sin(a / 2)) ** PLUMP / _PEAK * width / 2
        if wave:                                        # it bulges a little where the light is
            x *= 1 + 0.065 * wave[1] * math.exp(-((h - wave[0]) / 0.2) ** 2)
        y = top + (bottom - top) * h
        if sag and h > 0.5:                             # the base sagging under the bead
            y += sag * math.exp(-(x / 13.0) ** 2) * ((h - 0.5) / 0.5) ** 2
        pts.append((CX + x, y))
    return pts, top, bottom


def _bend(st, t, wave_y, drag):
    """The fade inside the drop, and the band of sinking light in it (or
    None): the fade's bands sag with the drop's roundness, rock gently, and
    are dragged down a little where the light is passing."""
    xs = [S * i // GRID_X for i in range(GRID_X + 1)]
    ys = [S * j // GRID_Y for j in range(GRID_Y + 1)]
    cols = []
    for x in xs:
        u = x / S
        kx = x / SS - CX
        cols.append((-BOW * (1 - (kx / 46.0) ** 2)
                     + 4.0 * math.sin(TWO_PI * (t / LOOP_S - 0.9 * u))
                     + 2.0 * math.sin(TWO_PI * (2 * t / LOOP_S + 1.4 * u) + 1.0),
                     drag * math.exp(-(kx / 34.0) ** 2),
                     SS * LOBE * math.exp(-(kx / 22.0) ** 2)))
    grid = []
    for y in ys:
        dy = y / SS - wave_y
        gy = math.exp(-(dy / (20.0 if dy > 0 else 28.0)) ** 2) if drag else 0.0
        grid.append([y + PAD + SS * (base - pull * gy) for base, pull, _ in cols])
    mesh, band = [], []
    shift = (S + 2 * PAD) / 2 - (wave_y * SS + PAD)     # the stripe's own row -> where the light is
    for j in range(GRID_Y):
        for i in range(GRID_X):
            box = (xs[i], ys[j], xs[i + 1], ys[j + 1])
            a, b, c, d = grid[j][i], grid[j + 1][i], grid[j + 1][i + 1], grid[j][i + 1]
            mesh.append((box, (xs[i], a, xs[i], b, xs[i + 1], c, xs[i + 1], d)))
            l0, l1 = shift - cols[i][2], shift - cols[i + 1][2]
            band.append((box, (xs[i], a + l0, xs[i], b + l0, xs[i + 1], c + l1, xs[i + 1], d + l1)))
    fade = st['fade'].transform((S, S), Image.MESH, mesh, Image.BILINEAR)
    stripe = st['stripe'].transform((S, S), Image.MESH, band, Image.BILINEAR) if drag else None
    return fade, stripe


def _draw(t, st, stretch, sag, bead, wave, pool, glint, flash):
    """One frame at 2x."""
    pts, top, bottom = _outline(stretch, sag, wave)
    spts = [(x * SS, y * SS) for x, y in pts]

    # the liquid's shape: the drop, the neck and the bead, joined where they are close
    m = Image.new('L', (S, S))
    d = ImageDraw.Draw(m)
    d.polygon(spts, fill=255)
    if bead:
        by, br, neck = bead[:3]
        if neck:
            y0, y1 = bottom + sag - 4, by - br * 0.5
            d.polygon([((CX - neck - 1.5) * SS, y0 * SS), ((CX + neck + 1.5) * SS, y0 * SS),
                       ((CX + neck) * SS, y1 * SS), ((CX - neck) * SS, y1 * SS)], fill=255)
        if br > 0.3:
            _ellipse(d, CX, by, br * 0.97, br * 1.05, 255)
    m = _blur(m, 2.0).point(LUT_JOIN)

    wave_y = top + (bottom - top) * wave[0] if wave else 0.0
    fade, stripe = _bend(st, t, wave_y, DRAG * wave[1] if wave else 0.0)
    light = ImageChops.add(fade, st['lift'])            # the fade as light: a little paler

    # light inside: the lit heart low in the drop, the swell sinking through
    # the fade (the colour it is passing, brighter), the glow it leaves in the base
    soft = _blur(m, 8.0)
    depth = ImageChops.multiply(soft.point(LUT_DEPTH), m)
    glow = _lit(fade, ImageChops.multiply(st['heart'], depth), HEART[3], HEART[4])
    if flash > 0.004:
        lower = ImageChops.multiply(st['lower'], depth)
        glow = ImageChops.add(glow, _lit(fade, lower, 0.24 * flash, 0.04 * flash))
    if stripe:
        swell = ImageChops.multiply(ImageChops.multiply(stripe, st['sides']), m)
        glow = ImageChops.add(glow, _lit(fade, swell, 0.5 * wave[1], 0.07 * wave[1]))
    if pool > 0.004:
        p = Image.new('L', (S, S))
        _ellipse(ImageDraw.Draw(p), CX, bottom - 14, 38, 19, 255)
        p = ImageChops.multiply(_blur(p, 9.0), m)
        glow = ImageChops.add(glow, _lit(fade, p, 0.55 * pool, 0.05 * pool))

    img = st['bg'].copy()

    # bloom: the drop's own colours spilling into the night around it
    src = Image.new('RGB', (S, S))
    src.paste(fade, (0, 0), m)
    small = ImageChops.add(src, glow).reduce(4)
    bloom = ImageChops.add(small.filter(ImageFilter.GaussianBlur(7)).point(LUT_BLOOM[0]),
                           small.filter(ImageFilter.GaussianBlur(2.4)).point(LUT_BLOOM[1]))
    aura = small.reduce(2).filter(ImageFilter.GaussianBlur(9)).point(LUT_BLOOM[2])
    bloom = ImageChops.add(bloom, aura.resize(small.size, Image.BILINEAR))
    img = ImageChops.add(img, bloom.resize((S, S), Image.BILINEAR))

    # the body: the fade, deeper toward the edge and up on the left
    body = ImageChops.multiply(ImageChops.multiply(fade, st['diag']), _rgb(depth.point(LUT_SHADE)))
    img.paste(ImageChops.add(body, glow), (0, 0), m)

    # the edge catches a little light all round
    edge = ImageChops.multiply(_blur(m, 2.2).point(LUT_EDGE), m)
    img = ImageChops.add(img, ImageChops.multiply(light, _rgb(edge)))

    # light gathered low on the right, inside
    inner = soft.point(LUT_INNER)
    caustic = ImageChops.subtract(inner, _shift(inner, -7, -9))
    caustic = ImageChops.multiply(_blur(caustic, 3.0), m)
    img = ImageChops.add(img, ImageChops.multiply(light, _rgb(caustic)))

    # the lamp's reflection: a streak along the upper-left shoulder, drifting a little
    inner2 = soft.point(LUT_INNER2)
    spec = ImageChops.subtract(inner2, _shift(inner2, 4, 5))
    win = Image.new('L', (S, S))
    sx, sy = pts[round(N * (0.82 + 0.012 * math.sin(TWO_PI * t / LOOP_S)))]
    _ellipse(ImageDraw.Draw(win), sx + 9, sy + 1, 9, 16, 255)
    spec = _blur(ImageChops.multiply(spec, _blur(win, 3.5)), 0.6).point(LUT_SPEC)
    img = ImageChops.add(img, _rgb(spec))

    # rim light: low on the right, and a glint running up both sides from the snap
    rim = Image.new('L', (S, S))
    ImageDraw.Draw(rim).line(spts + spts[:1], fill=255, width=round(2.0 * SS), joint='curve')
    rim = ImageChops.multiply(_blur(rim, 0.5), m)
    lit = ImageChops.multiply(rim, st['rimwin']).point(_lut(lambda v: v * 0.8))
    if glint:
        gy, gk = glint
        band = Image.new('L', (S, S))
        ImageDraw.Draw(band).rectangle((0, (gy - 8) * SS, S, (gy + 8) * SS), fill=int(255 * gk))
        arc = ImageChops.multiply(rim, _blur(band, 6.0))
        lit = ImageChops.add(lit, arc)
        img = ImageChops.add(img, _rgb(arc.point(_lut(lambda v: v * 0.3))))
    img = ImageChops.add(img, ImageChops.multiply(light, _rgb(lit)))

    # the bead's own gloss, once it hangs clear: light low inside, a glint up on the left
    if bead:
        by, br, _, k, _ = bead
        if k > 0.02:
            g = Image.new('L', (S, S))
            _ellipse(ImageDraw.Draw(g), CX + br * 0.15, by + br * 0.2, br * 0.7, br * 0.7, int(235 * k))
            g = ImageChops.multiply(_blur(g, 1.6), m)
            img = ImageChops.add(img, ImageChops.multiply(light, _rgb(g)))
            g = Image.new('L', (S, S))
            _ellipse(ImageDraw.Draw(g), CX - br * 0.36, by - br * 0.38, br * 0.25, br * 0.25, int(255 * k))
            img = ImageChops.add(img, _rgb(_blur(g, 0.4)))
    return img


def render(t):
    """The picture at loop time t (seconds): 160 x 160 RGB."""
    t %= LOOP_S
    st = _static()
    stretch, sag, bead, wave, pool, glint, flash = _pose(t)
    img = _draw(t, st, stretch, sag, bead, wave, pool, glint, flash)
    if bead and bead[4] < 1:                            # the free bead fading into the night
        img = Image.blend(_draw(t, st, stretch, sag, None, wave, pool, glint, flash), img, bead[4])
    return img.resize((KEY, KEY), Image.LANCZOS)

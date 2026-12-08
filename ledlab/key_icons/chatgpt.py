"""ChatGPT key: OpenAI's blossom, drawn as six glossy pearl ribbons.

Each ribbon runs along a side of the small central hexagon, turns 60 degrees,
sweeps round one of the six lobes and tucks under its neighbour; every ribbon
goes over one strand and under the next, so the knot is truly woven (a thin
dark gap and a soft shadow where one strand slips under another).

Motion (6 s loop):
  the knot turns 60 degrees per loop - with six-fold symmetry that is a
      seamless whole turn - under a fixed key light, so satin glints glide
      along the strands as they turn;
  "thinking": the light inside the hexagon gathers, then lets go of a soft
      mint pulse that flows out along all six ribbons into the petals;
  behind it a green (#10A37F) aurora glows, its outer fringe iridescent
      (teal, blue, a hint of violet) and slowly drifting the other way.
Drawn with PIL: the strands at 3x (as outline polygons: PIL's wide polylines
notch the inside of curves), the lighting at key size.
"""
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter

LOOP_S = 6.0
KEY = 160
SS = 3                      # strand masks and highlights are drawn at 3x
S = KEY * SS
TWO_PI = 2 * math.pi
R3 = math.sqrt(3) / 2

# -- the knot's geometry, in logo units (the blossom is ~24.3 units across) ----
A_HEX = 3.15                # strand centerline's distance from the hexagon center
S_TURN = 5.75               # how far along the hexagon side the strand turns out
L_APPROACH = 5.78           # the straight run from the turn into the lobe
R_LOBE = 5.3                # lobe arc radius (centerline)
ARC_DEG = 142.94            # arc span: ends exactly where it crosses the next strand
RHO = 1.25                  # fillet radius at the 60-degree turn (> half width + gap)
W = 1.65                    # ribbon width
GAP = 0.22                  # the dark gap around a strand passing over
HEAD = 1.9                  # the first stretch, which slips under the previous strand
TAIL = 2.4                  # the last stretch, which slips under the next one
UNDER_HEAD = 2 * A_HEX * math.tan(math.pi / 6)   # where the next strand's head passes under
TUCK_DEG = 13.2             # how far into the lobe the previous strand's tail passes under
UNIT = 5.45                 # px per logo unit at key size: ~66 px radius
C0 = KEY / 2

LIGHT = math.radians(-135)  # the key light: from the top left (y points down)
LIGHT_M = 0.6               # how far the light leans off the viewing axis
GREEN = (16, 163, 127)      # ChatGPT green
MINT = (150, 255, 215)      # the thinking pulse
CORE = (50, 230, 165)       # the light inside the hexagon
RIM = (60, 255, 180)        # ...as it catches the ribbons' inner edges


def _strand():
    """One ribbon's centerline [(x, y, tangent angle)] and cumulative lengths."""
    n, d, d2 = (-0.5, -R3), (R3, -0.5), (R3, 0.5)
    s0 = -A_HEX * math.tan(math.pi / 6)   # starts at the hexagon corner

    def side(s):
        return (A_HEX * n[0] + s * d[0], A_HEX * n[1] + s * d[1])
    tl = RHO * math.tan(math.pi / 6)
    a_in, a_out = math.atan2(d[1], d[0]), math.atan2(d2[1], d2[0])
    pts = [(*side(s0), a_in), (*side(s0 + HEAD), a_in)]
    for k in range(1, 6):                 # the hexagon side (straight)
        pts.append((*side(s0 + HEAD + (S_TURN - tl - s0 - HEAD) * k / 5), a_in))
    a = side(S_TURN - tl)
    fc = (a[0] - d[1] * RHO, a[1] + d[0] * RHO)       # fillet center, to the right
    th0 = math.atan2(a[1] - fc[1], a[0] - fc[0])
    for k in range(1, 7):                 # the rounded turn
        f = k / 6
        th = th0 + math.radians(60) * f
        pts.append((fc[0] + RHO * math.cos(th), fc[1] + RHO * math.sin(th), a_in + (a_out - a_in) * f))
    turn = side(S_TURN)
    b = (turn[0] + tl * d2[0], turn[1] + tl * d2[1])
    end = (turn[0] + L_APPROACH * d2[0], turn[1] + L_APPROACH * d2[1])
    for k in range(1, 7):                 # the approach (straight)
        f = k / 6
        pts.append((b[0] + (end[0] - b[0]) * f, b[1] + (end[1] - b[1]) * f, a_out))
    cx, cy = end[0] - 0.5 * R_LOBE, end[1] + R3 * R_LOBE
    steps = 52
    for k in range(1, steps + 1):         # round the lobe, clockwise
        th = math.radians(-60 + ARC_DEG * k / steps)
        pts.append((cx + R_LOBE * math.cos(th), cy + R_LOBE * math.sin(th), th + math.pi / 2))
    acc = [0.0]
    for i in range(1, len(pts)):
        acc.append(acc[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    return pts, acc


def _layout():
    pts, acc = _strand()
    total = acc[-1]

    def at(s):
        return min(range(len(acc)), key=lambda i: abs(acc[i] - s))
    t = at(total - TAIL)
    # the body stretches that pass over a neighbour's end cast a shadow on it:
    # the next strand's head (on the hexagon side) and the previous strand's
    # tail (just into the lobe)
    under_tail = total - math.radians(ARC_DEG - TUCK_DEG) * R_LOBE
    over = [(at(UNDER_HEAD - 1.3), at(UNDER_HEAD + 1.3)), (at(under_tail - 1.3), at(under_tail + 1.3))]
    return pts, acc, ((0, 1), (t, len(pts) - 1)), (1, t), over


PTS, ACC, ENDS, BODY, OVER = _layout()
FLOW_W = 2.2                # the thinking pulse's soft length (logo units)


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def _place(rot, k):
    """Strand k's points in key pixels (x, y, tangent), the knot turned by rot."""
    ang = rot + k * math.pi / 3
    c, s = math.cos(ang), math.sin(ang)
    return [(C0 + UNIT * (x * c - y * s), C0 + UNIT * (x * s + y * c), a + ang) for x, y, a in PTS]


def _spec(a):
    """Satin highlight for a ribbon running at angle a: brightness (strongest
    across the light), and where it sits across the ribbon (-1..1)."""
    sn, cs = math.sin(a - LIGHT), math.cos(a - LIGHT)
    peak = math.sqrt(1 - (LIGHT_M * cs) ** 2)
    phi = math.atan2(LIGHT_M * abs(sn), math.sqrt(1 - LIGHT_M ** 2))
    return peak ** 60, (1.0 if sn < 0 else -1.0) * math.sin(phi)


def _quad(p, q, hw, off_p=0.0, off_q=0.0, ext=0.0):
    """The ribbon slice between two centerline points, optionally offset across."""
    (x0, y0, a0), (x1, y1, a1) = p, q
    n0x, n0y, n1x, n1y = -math.sin(a0), math.cos(a0), -math.sin(a1), math.cos(a1)
    ex, ey = (x1 - x0) * ext, (y1 - y0) * ext
    return [(x0 - ex + n0x * (off_p + hw), y0 - ey + n0y * (off_p + hw)),
            (x1 + ex + n1x * (off_q + hw), y1 + ey + n1y * (off_q + hw)),
            (x1 + ex + n1x * (off_q - hw), y1 + ey + n1y * (off_q - hw)),
            (x0 - ex + n0x * (off_p - hw), y0 - ey + n0y * (off_p - hw))]


def _pearl(a):
    """A faint thin-film tint that shifts with the ribbon's direction."""
    h = 2 * a
    return (int(208 + 8 * math.cos(h)), int(215 + 6 * math.cos(h - 2.1)), int(219 + 10 * math.cos(h + 2.1)))


def _band(seg, hw, k=1.0, ext=0.0):
    """The ribbon outline along seg (key px), half-width hw, scaled by k, its
    ends pushed out along the strand by ext px."""
    left, right = [], []
    last = len(seg) - 1
    for i, (x, y, a) in enumerate(seg):
        if ext and i in (0, last):
            push = -ext if i == 0 else ext
            x, y = x + math.cos(a) * push, y + math.sin(a) * push
        nx, ny = -math.sin(a) * hw, math.cos(a) * hw
        left.append(((x + nx) * k, (y + ny) * k))
        right.append(((x - nx) * k, (y - ny) * k))
    return left + right[::-1]


_CACHE = {}
RING_PX = 232                # > 160 * sqrt(2): the hue ring turns without showing corners


def _static():
    """Built once: the backdrop vignette, the aurora's hue ring (three-fold, so a
    third of a turn per loop is seamless; oversized so it can turn without
    corners), where the ring shows (only the outer fringe; inside it's pure
    green) and a top-to-bottom light falloff."""
    if not _CACHE:
        bg = Image.new("RGB", (KEY, KEY))
        fringe = Image.new("L", (KEY, KEY))
        bp, fp = bg.load(), fringe.load()
        for y in range(KEY):
            for x in range(KEY):
                rr = math.hypot(x - C0, y - C0)
                v = max(0.0, 1 - rr / (KEY * 0.75)) ** 1.8
                bp[x, y] = (int(2 + 6 * v), int(3 + 11 * v), int(4 + 10 * v))
                fp[x, y] = int(255 * min(1.0, max(0.0, (rr - 50) / 22)))
        big = RING_PX // 2           # smooth: built at half size, scaled up
        ring = Image.new("RGB", (big, big))
        rp = ring.load()
        hues = [(16, 163, 127), (24, 196, 178), (70, 110, 235), (150, 90, 220), (40, 170, 200)]
        for y in range(big):
            for x in range(big):
                f = (3 * math.atan2(y - big / 2, x - big / 2) / TWO_PI) % 1.0 * len(hues)
                i, w = int(f), f - int(f)
                w = w * w * (3 - 2 * w)
                a, b = hues[i], hues[(i + 1) % len(hues)]
                rp[x, y] = tuple(int(a[c] + (b[c] - a[c]) * w) for c in range(3))
        ring = ring.resize((RING_PX, RING_PX), Image.BICUBIC)
        _CACHE.update(bg=bg, ring=ring, fringe=fringe,
                      fall=Image.linear_gradient("L").resize((KEY, KEY)).point(lambda v: 255 - v // 6),
                      **{name: Image.new("RGB", (KEY, KEY), c) for name, c in (
                          ('green', GREEN), ('mint', MINT), ('core', CORE), ('rim', RIM))})
    return _CACHE


def _rgb(l):
    return Image.merge("RGB", (l, l, l))


def _glow(img, mask, color, radius, level=1.0):
    halo = mask.filter(ImageFilter.GaussianBlur(radius))
    if level != 1.0:
        halo = halo.point(lambda v: min(255, int(v * level)))
    return ImageChops.add(img, ImageChops.multiply(color, _rgb(halo)))


def render(t):
    p = t / LOOP_S
    rot = TWO_PI / 6 * p                       # a sixth of a turn per loop
    # thinking: the core gathers light, then lets it flow out along the ribbons
    if p < 0.4:
        gather = _smooth(p / 0.4)
    else:
        gather = 1 - _smooth((p - 0.4) / 0.6)
    q = (p - 0.36) / 0.58
    if 0 < q < 1:
        q = 1 - (1 - q) ** 1.25                # leaves quickly, eases into the petals
        flow_at = -2.5 * FLOW_W + q * (ACC[-1] + 5 * FLOW_W)
        flow_amp = 1 - 0.45 * q
    else:
        flow_at, flow_amp = -1e9, 0.0
    st = _static()

    strands = [_place(rot, k) for k in range(6)]
    # paint order: the ends (that slip under) first, then the bodies over them
    order = [(k, a, b) for k in range(6) for a, b in ENDS] + [(k, *BODY) for k in range(6)]

    mask = Image.new("L", (S, S))
    spec = Image.new("L", (S, S))
    tint = Image.new("RGB", (KEY, KEY))
    shadow = Image.new("L", (KEY, KEY))
    bodies = Image.new("L", (KEY, KEY))
    flow = Image.new("L", (KEY, KEY))
    md, sd, td = ImageDraw.Draw(mask), ImageDraw.Draw(spec), ImageDraw.Draw(tint)
    fd = ImageDraw.Draw(flow)
    hw = W * UNIT / 2
    for k, a, b in order:
        seg = strands[k][a:b + 1]
        gap = _band(seg, hw + GAP * UNIT, SS)
        md.polygon(gap, fill=0)
        # the fill overlaps the strand's own next piece a little, so the
        # junction can't show a seam where the gap above was erased
        md.polygon(_band(seg, hw, SS, ext=0.6), fill=255)
        sd.polygon(gap, fill=0)
        td.polygon(_band(seg, hw * 1.5), fill=_pearl(seg[len(seg) // 2][2]))
        if flow_amp:
            fd.polygon(_band(seg, hw + GAP * UNIT), fill=0)
            for i in range(a, b):
                v = flow_amp * math.exp(-(((ACC[i] + ACC[i + 1]) / 2 - flow_at) / FLOW_W) ** 2)
                if v > 0.01:
                    fd.polygon(_quad(strands[k][i], strands[k][i + 1], hw, ext=0.3), fill=int(255 * v))
        looks = [_spec(pt[2]) for pt in seg]
        for i in range(len(seg) - 1):
            (s0, u0), (s1, u1) = looks[i], looks[i + 1]
            v = (s0 + s1) / 2
            q0 = (seg[i][0] * SS, seg[i][1] * SS, seg[i][2])
            q1 = (seg[i + 1][0] * SS, seg[i + 1][1] * SS, seg[i + 1][2])
            if v > 0.02:      # broad satin sheen, then the crisp glint inside it
                h = hw * SS
                sd.polygon(_quad(q0, q1, h * 0.8, u0 * h * 0.2, u1 * h * 0.2, 0.2), fill=int(120 * v))
                sd.polygon(_quad(q0, q1, h * 0.3, u0 * h * 0.35, u1 * h * 0.35, 0.2), fill=int(255 * v))
            td.polygon(_quad(seg[i], seg[i + 1], hw * 1.4, ext=0.3), fill=_pearl(seg[i][2]))
    bd, hd = ImageDraw.Draw(bodies), ImageDraw.Draw(shadow)
    for k in range(6):
        bd.polygon(_band(strands[k][BODY[0]:BODY[1] + 1], hw), fill=255)
        for i, j in OVER:
            hd.polygon(_band(strands[k][i:j + 1], hw), fill=255)

    m = mask.resize((KEY, KEY), Image.LANCZOS)
    sp = spec.resize((KEY, KEY), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.5))
    fl = ImageChops.multiply(flow.filter(ImageFilter.GaussianBlur(1.2)), m)

    # -- backdrop: green aurora behind the knot, iridescent at its outer fringe --
    off = (RING_PX - KEY) // 2
    tone = st['ring'].rotate(math.degrees(rot) * 2, resample=Image.BICUBIC).crop(
        (off, off, off + KEY, off + KEY))
    img = _glow(st['bg'], m, st['green'], 9, 0.9)
    img = _glow(img, m, ImageChops.multiply(tone, _rgb(st['fringe'])), 13, 1.7)
    img = _glow(img, m, st['green'], 3.5, 0.35)
    # the light inside, gathering in the hexagon and showing through the gaps
    core = Image.new("L", (KEY, KEY))
    cr = 19 + 7 * gather
    ImageDraw.Draw(core).ellipse((C0 - cr, C0 - cr, C0 + cr, C0 + cr), fill=int(105 + 150 * gather))
    core = core.filter(ImageFilter.GaussianBlur(13))
    img = ImageChops.add(img, ImageChops.multiply(st['core'], _rgb(core)))
    # the knot floats: a soft shadow on the glow beneath it
    drop = ImageChops.offset(m, 2, 3).filter(ImageFilter.GaussianBlur(3)).point(lambda v: 255 - v * 3 // 5)
    img = ImageChops.multiply(img, _rgb(drop))

    # -- the ribbons -----------------------------------------------------------
    # rounded edges, lit from the top: a bright top-left bevel, a shaded far edge
    prof = m.filter(ImageFilter.GaussianBlur(1.8)).point(lambda v: int(100 + 155 * (v / 255) ** 0.8))
    prof = ImageChops.multiply(prof, st['fall'])
    hi = ImageChops.subtract(m, ImageChops.offset(m, 1, 1)).filter(ImageFilter.GaussianBlur(0.5))
    lo = ImageChops.subtract(m, ImageChops.offset(m, -1, -1)).filter(ImageFilter.GaussianBlur(0.8))
    # where a strand slips under another it sits in that strand's shadow
    occl = ImageChops.multiply(shadow.filter(ImageFilter.GaussianBlur(1.6)), ImageChops.invert(bodies))
    shade = ImageChops.subtract(prof, lo.point(lambda v: v // 4))
    shade = ImageChops.subtract(shade, occl.point(lambda v: v * 2 // 5))
    body = ImageChops.multiply(tint, _rgb(shade))
    # the inner edges catch green from the light inside
    rim = ImageChops.multiply(ImageChops.subtract(m, m.filter(ImageFilter.MinFilter(3))), core)
    body = ImageChops.add(body, ImageChops.multiply(st['rim'], _rgb(rim)))
    # (no bevel on the cut where a strand slips under: it carries on beneath)
    hi = ImageChops.multiply(hi, ImageChops.invert(occl.point(lambda v: min(255, v * 3))))
    body = ImageChops.add(body, _rgb(hi.point(lambda v: v // 2)))
    body = ImageChops.add(body, _rgb(sp))
    body = ImageChops.add(body, ImageChops.multiply(st['mint'], _rgb(fl)))
    img.paste(body, (0, 0), m)
    # a little bloom off the brightest highlights and the passing pulse
    img = ImageChops.add(img, _rgb(sp.filter(ImageFilter.GaussianBlur(3)).point(lambda v: v // 3)))
    if flow_amp:
        img = _glow(img, fl, st['mint'], 4, 0.7)
    return img

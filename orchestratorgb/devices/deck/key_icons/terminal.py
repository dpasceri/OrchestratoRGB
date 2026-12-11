"""Terminal key: a tiny green-screen CRT where a hacker session plays itself.

The key is the glass of a little phosphor monitor: the picture is barrel-warped
like a tube, scanlined, vignetted, blooming, with a refresh band rolling down
and a glare on the glass. Dim code rain falls behind a session typed big on the
prompt line at the bottom; each command shrinks up into the scrollback when it
runs, and older lines fade into the rain:
  whoami   -> neo
  ./hack   -> a progress bar fills, the rain pours, hacker spam scrolls, and
              ACCESS GRANTED pops up with a quick RGB-split glitch
  exit     -> nice try, neo.
then the prompt idles with its block cursor blinking.
Drawn at 2x on a flat page, warped onto the tube, scaled down. Every motion
repeats whole within LOOP_S: the session is cyclic, so the scrollback at the
start is the end of the previous loop.
"""
import math
import random
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from ....engine.stretch import nearest

LOOP_S = 12.0
HZ = 18
KEY = 160
SS = 2                          # the page is drawn at 2x, warped, scaled down
S = KEY * SS

MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'
HERO_PX = 28                    # the prompt line
LOG_PX = 13                     # the scrollback
RAIN_PX = 10

HERO_X = 12                     # left edge of the prompt chevron (1x)
HERO_BASE = 140                 # prompt line baseline (1x)
LOG_X = 12
LOG_BASE = 101                  # newest scrollback line baseline (1x)
LOG_TOP = 30                    # scrollback has faded out by this baseline
PITCH = 17                      # scrollback line spacing (1x)
CHEV_W, CHEV_GAP = 14, 7        # chevron width and the gap after it (1x)

SCROLL_S = 0.28                 # scrollback moves up one line over this long
FLY_S = 0.50                    # a run command shrinks up into the scrollback
PRINT_CPS = 90                  # output prints this fast
BLINK_S = 1.0                   # cursor blink period
TEXT_LEVEL = 226                # phosphor drive (255 = white hot)
LOG_LEVEL = 178
CHEV_LEVEL = 244                # the prompt chevron burns a little hotter
RAIN_CALM, RAIN_POUR = 0.22, 0.75


def _smooth(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


# -- the session -----------------------------------------------------------------

def _keystrokes(text, start, seed):
    """Times each character lands: a quick, slightly uneven typist."""
    rng = random.Random(seed)
    out, t = [], start
    for _ in text:
        out.append(t)
        t += rng.uniform(0.075, 0.15)
    return tuple(out)


SPAM = ['bypass firewall', 'spoof mac addr', 'download more RAM', 'reroute mainframe',
        'there is no spoon', 'hack the planet!']
COMMANDS = [('whoami', 0.50, 1.40), ('./hack', 2.95, 3.95), ('exit', 8.35, 9.05)]
EVENTS = []                     # (time, kind, payload)
for _i, (_cmd, _typed, _run) in enumerate(COMMANDS):
    EVENTS += [(_typed, 'type', (_cmd, _keystrokes(_cmd, _typed, 11 + _i))), (_run, 'run', _cmd)]
EVENTS += [(1.95, 'print', 'neo'), (2.45, 'prompt', None), (4.50, 'bar', None)]
EVENTS += [(4.55 + 0.30 * _k, 'print', _line) for _k, _line in enumerate(SPAM)]
EVENTS += [(6.45, 'print', 'ACCESS GRANTED'), (7.75, 'prompt', None),
           (9.58, 'print', 'nice try, neo.'), (10.0, 'prompt', None)]
EVENTS.sort(key=lambda e: e[0])
# the loop before this one too, so the scrollback and the idle prompt carry over
TIMELINE = [(t - LOOP_S, k, p) for t, k, p in EVENTS] + EVENTS

BAR_KEYS = [(4.50, 0.0), (4.85, 0.22), (5.10, 0.31), (5.30, 0.56), (5.75, 0.63),
            (5.95, 0.90), (6.28, 1.0)]
BAR_END = 7.60
POPUP = (6.45, 7.62)            # ACCESS GRANTED box: open, close
POPUP_BLINK = (6.97, 7.10)      # its text blinks off once
SURGE = (4.30, 6.40, 7.90)      # rain pours: rising, peak, calm again
GLITCHES = [(6.45, 3, 1.0), (11.05, 2, 0.5)]    # (start, frames, strength)


def _bar_progress(t):
    for (t0, p0), (t1, p1) in zip(BAR_KEYS, BAR_KEYS[1:]):
        if t < t1:
            return p0 + (p1 - p0) * _smooth((t - t0) / (t1 - t0))
    return 1.0


def _surge(t):
    up, peak, calm = SURGE
    if up <= t < peak:
        return _smooth((t - up) / (peak - up))
    if peak <= t < calm:
        return 1 - _smooth((t - peak) / (calm - peak))
    return 0.0


def _state(t):
    """Scrollback [(appended at, kind, text)] and the prompt line's latest event."""
    log, line = [], None
    for at, kind, payload in TIMELINE:
        if at > t:
            break
        if kind == 'run':
            log.append((at, 'cmd', payload))
        elif kind == 'print':
            log.append((at, 'out', payload))
        if kind != 'print':
            line = (at, kind, payload)
    return log[-7:], line


# -- glyphs ----------------------------------------------------------------------

@lru_cache(maxsize=None)
def _font(px):
    return ImageFont.truetype(MONO, px * SS)


def _adv(px):
    return _font(px).getlength('M') / SS            # 1x advance


@lru_cache(maxsize=None)
def _text(text, px):
    """(mask, dx, dy): the text at 2x; paste at (x + dx, baseline + dy) in 2x pixels."""
    f = _font(px)
    asc, desc = f.getmetrics()
    pad = 4
    m = Image.new('L', (math.ceil(f.getlength(text)) + 2 * pad, asc + desc + 2 * pad))
    ImageDraw.Draw(m).text((pad, pad + asc), text, font=f, fill=255, anchor='ls')
    return m, -pad, -(pad + asc)


@lru_cache(maxsize=None)
def _chevron():
    """The prompt chevron, drawn at 8x and scaled to the 2x page."""
    k, w, h = 8, CHEV_W, 20
    m = Image.new('L', ((w + 4) * k, (h + 4) * k))
    pts = [(0, 0), (5.4, 0), (w, h / 2), (5.4, h), (0, h), (w - 5.4, h / 2)]
    ImageDraw.Draw(m).polygon([((x + 2) * k, (y + 2) * k) for x, y in pts], fill=255)
    return m.resize(((w + 4) * SS, (h + 4) * SS), Image.LANCZOS), -2 * SS, -(h + 3) * SS


@lru_cache(maxsize=None)
def _command_line(cmd):
    """The whole prompt line '> cmd' as one 2x mask, for flying into the scrollback."""
    adv = _adv(HERO_PX)
    asc, desc = _font(HERO_PX).getmetrics()
    pad = 4 * SS
    width = int((CHEV_W + CHEV_GAP + adv * len(cmd)) * SS) + 2 * pad
    m = Image.new('L', (width, asc + desc + 2 * pad))
    c, dx, dy = _chevron()
    m.paste(255, (pad + dx, pad + asc + dy), c)
    for i, ch in enumerate(cmd):
        g, gx, gy = _text(ch, HERO_PX)
        m.paste(255, (pad + round((CHEV_W + CHEV_GAP + i * adv) * SS) + gx, pad + asc + gy), g)
    return m, -pad, -(pad + asc)


@lru_cache(maxsize=64)
def _shrunk(cmd, scale_q):
    """The command line scaled by scale_q / 1000 (smoothly, LANCZOS)."""
    m, dx, dy = _command_line(cmd)
    s = scale_q / 1000
    return (m.resize((max(1, round(m.width * s)), max(1, round(m.height * s))), Image.LANCZOS),
            round(dx * s), round(dy * s))


def _paste(page, mask, x, y, level):
    m, dx, dy = mask
    page.paste(max(0, min(255, int(level))), (round(x * SS) + dx, round(y * SS) + dy), m)


# -- code rain -------------------------------------------------------------------

RAIN_GLYPHS = '0123456789ABCDEFλΣΞΔΩ$#*+=<>'
CELL_W, CELL_H = 10, 12
COLS, ROWS = 15, 13
_rng = random.Random(7)
# per column: drops of (passes per loop, phase, trail length, calm), where calm
# drops always fall and the others only while the rain pours
DROPS = [[(_rng.choice((2, 3, 4)), _rng.random(), _rng.randint(6, 10), 1.0)]
         if _rng.random() < 0.6 else [] for _ in range(COLS)]
for _drops in DROPS:
    _drops.append((_rng.choice((4, 5, 6)), _rng.random(), _rng.randint(6, 10), 0.0))
PICK = [_rng.randrange(len(RAIN_GLYPHS) * 2) for _ in range(997)]


@lru_cache(maxsize=None)
def _rain_glyph(i):
    m, dx, dy = _text(RAIN_GLYPHS[i // 2], RAIN_PX)
    return (m.transpose(Image.FLIP_LEFT_RIGHT) if i % 2 else m), dx, dy


def _rain(page, t, pour, keep_out):
    """Falling glyph columns; cells under text are left dark, like a real screen."""
    frame = round(t * HZ)
    for c, drops in enumerate(DROPS):
        x = 5 + c * CELL_W
        for d, (passes, phase, trail, calm) in enumerate(drops):
            level = (RAIN_CALM + (RAIN_POUR - RAIN_CALM) * pour) * max(calm, pour)
            if level < 0.02:
                continue
            head = int(((t / LOOP_S) * passes + phase) % 1.0 * (ROWS + trail))
            for r in range(max(0, head - trail + 1), min(ROWS, head + 1)):
                y = 12 + r * CELL_H
                if any(x + 8 > a and x - 1 < b and y + 3 > top and y - 10 < bot
                       for a, top, b, bot in keep_out):
                    continue
                age = head - r
                v = 1.5 if age == 0 else 0.75 * (1 - age / trail) ** 1.2
                epoch = (frame // 9 + c * 3 + r * 5) % 24
                glyph = _rain_glyph(PICK[(c * 131 + r * 31 + epoch * 17 + d * 7) % 997])
                _paste(page, glyph, x, y, 255 * level * v)


# -- the session at time t ---------------------------------------------------------

def _log_y(log, t):
    """Baselines (1x) of the scrollback items: each append scrolls the rest up."""
    ys = []
    for j in range(len(log)):
        ys.append(LOG_BASE - PITCH * sum(_smooth((t - log[k][0]) / SCROLL_S)
                                         for k in range(j + 1, len(log))))
    return ys


def _draw_log(page, t, log, rects):
    for (at, kind, text), y in zip(log, _log_y(log, t)):
        fade = max(0.0, min(1.0, (y - LOG_TOP) / (LOG_BASE - LOG_TOP))) ** 1.25
        if fade <= 0.02:
            continue
        if kind == 'cmd':
            if t - at < FLY_S:
                continue                    # still flying up
            mask = _shrunk(text, round(LOG_PX / HERO_PX * 1000))
            width = mask[0].width / SS - 8
        else:
            shown = int((t - at - 0.75 * SCROLL_S) * PRINT_CPS)
            if shown <= 0:
                continue
            mask = _text(text, LOG_PX)
            if shown < len(text):           # still printing: the first characters only
                m, dx, dy = mask
                mask = m.crop((0, 0, -dx + round(shown * _adv(LOG_PX) * SS), m.height)), dx, dy
            width = _font(LOG_PX).getlength(text) / SS
        _paste(page, mask, LOG_X, y, LOG_LEVEL * fade)
        if fade > 0.2:
            rects.append((LOG_X - 2, y - 12, LOG_X + width + 2, y + 4))


def _cursor(since):
    """Block cursor: on, then off with the phosphor fading; restarted by typing."""
    p = since % BLINK_S
    return 1.0 if p < 0.55 * BLINK_S else max(0.0, 1 - (p - 0.55 * BLINK_S) / 0.12)


def _draw_line(page, t, line, rects):
    at, kind, payload = line
    adv = _adv(HERO_PX)
    if kind == 'run':                       # the line shrinks up into the scrollback
        if t - at < FLY_S:
            e = _smooth((t - at) / FLY_S)
            k = 1 + (LOG_PX / HERO_PX - 1) * e
            y = HERO_BASE + (LOG_BASE - HERO_BASE) * e
            mask = _shrunk(payload, round(k * 1000))
            _paste(page, mask, HERO_X, y, TEXT_LEVEL + (LOG_LEVEL - TEXT_LEVEL) * e)
            rects.append((HERO_X - 2, y - 24 * k, HERO_X + mask[0].width / SS, y + 6 * k))
        return
    if kind == 'bar':
        _draw_bar(page, t, rects)
        return
    cmd, keys = payload if kind == 'type' else ('', ())
    _paste(page, _chevron(), HERO_X, HERO_BASE, CHEV_LEVEL)
    tx = HERO_X + CHEV_W + CHEV_GAP
    n = sum(1 for k in keys if k <= t)
    for i in range(n):
        hot = max(0.0, 1 - (t - keys[i]) / 0.17)          # a fresh key flares
        _paste(page, _text(cmd[i], HERO_PX), tx + i * adv, HERO_BASE, TEXT_LEVEL + 43 * hot)
    last = keys[n - 1] if n else at
    on = 1.0 if n and t - last < 0.45 else _cursor(t - last)
    cx = tx + n * adv
    if on > 0:
        page.paste(int(TEXT_LEVEL * on), (round(cx * SS), (HERO_BASE - 21) * SS,
                                          round((cx + adv - 1.5) * SS), (HERO_BASE + 3) * SS))
    rects.append((HERO_X - 2, HERO_BASE - 24, cx + adv + 2, HERO_BASE + 6))


def _draw_bar(page, t, rects):
    fade = 1 - _smooth((t - BAR_END) / 0.12)
    if fade <= 0:
        return
    p = _bar_progress(t)
    flash = 1 - _smooth((t - BAR_KEYS[-1][0]) / 0.3) if t > BAR_KEYS[-1][0] else 0.0
    d = ImageDraw.Draw(page)
    x0, x1, y0, y1 = 12 * SS, 148 * SS, 121 * SS, 141 * SS
    lv = TEXT_LEVEL * fade
    d.rectangle((x0, y0, x1, y1), outline=int(lv), width=2 * SS)
    segs = 10
    w = (x1 - x0 - 6 * SS) / segs
    for s in range(segs):
        f = max(0.0, min(1.0, p * segs - s))
        if f > 0:
            sx = x0 + 4 * SS + s * w
            v = lv * (0.35 + 0.65 * f) + 43 * fade * flash
            d.rectangle((round(sx), y0 + 4 * SS, round(sx + w - 2 * SS), y1 - 4 * SS),
                        fill=min(255, int(v)))
    rects.append((10, 119, 150, 143))


def _draw_popup(page, t, rects):
    t0, t1 = POPUP
    if not t0 <= t < t1:
        return
    opened = min(_smooth((t - t0) / 0.17), _smooth((t1 - t) / 0.17))
    cx, cy, hw, hh = 80, 66, 66, 33
    h = max(1.0, hh * opened)
    w = hw if opened > 0.15 else hw * opened / 0.15
    box = tuple(round(v * SS) for v in (cx - w, cy - h, cx + w, cy + h))
    d = ImageDraw.Draw(page)
    d.rectangle(box, fill=0, outline=TEXT_LEVEL, width=2 * SS)
    if opened > 0.6:
        d.rectangle((box[0] + 4 * SS, box[1] + 4 * SS, box[2] - 4 * SS, box[3] - 4 * SS),
                    outline=int(TEXT_LEVEL * 0.6), width=SS)
    if opened > 0.85 and not POPUP_BLINK[0] <= t < POPUP_BLINK[1]:
        for word, y in (('ACCESS', cy - 5), ('GRANTED', cy + 20)):
            m = _text(word, 22)
            _paste(page, m, cx - m[0].width / SS / 2 - m[1] / SS, y, 255)
    rects.append((cx - w - 3, cy - h - 3, cx + w + 3, cy + h + 3))


# -- the tube ----------------------------------------------------------------------

def _lut(fn):
    return [max(0, min(255, int(fn(v / 255)))) for v in range(256)]


def _tint(gray, luts):
    return Image.merge('RGB', [gray.point(lut) for lut in luts])


# phosphor: deep green when faint, minty green when lit, white-hot when driven hard
PHOS = (_lut(lambda x: 255 * (0.2 * x ** 1.5 + 0.55 * max(0.0, (x - 0.8) / 0.2) ** 1.5)),
        _lut(lambda x: 255 * min(1.0, x * 1.18)),
        _lut(lambda x: 255 * (0.5 * x ** 1.2 + 0.25 * max(0.0, (x - 0.8) / 0.2))))
GLOW = (_lut(lambda x: 40 * x), _lut(lambda x: 240 * x), _lut(lambda x: 110 * x))
HALO = (_lut(lambda x: 12 * x), _lut(lambda x: 170 * x), _lut(lambda x: 70 * x))
BAND = (_lut(lambda x: 5 * x), _lut(lambda x: 20 * x), _lut(lambda x: 11 * x))
BAND_BOOST = [v // 6 for v in range(256)]        # the band lifts what it passes by 1/6

CURVE = 0.085


@lru_cache(maxsize=None)
def _mesh():
    """Barrel warp of the 2x page: the picture bulges like tube glass."""
    g, c = 10, S / 2
    step = S / g

    def src(x, y):
        u, v = (x - c) / c, (y - c) / c
        return (c + u * (1 + CURVE * v * v) * c, c + v * (1 + CURVE * u * u) * c)

    out = []
    for j in range(g):
        for i in range(g):
            x0, y0, x1, y1 = i * step, j * step, (i + 1) * step, (j + 1) * step
            out.append(((round(x0), round(y0), round(x1), round(y1)),
                        src(x0, y0) + src(x0, y1) + src(x1, y1) + src(x1, y0)))
    return out


def _warp(img):
    return img.transform((S, S), Image.MESH, _mesh(), Image.BILINEAR)


@lru_cache(maxsize=None)
def _tube():
    """(glass, shade, glare, bezel, bezel mask) at 1x, made once."""
    k = 4
    big = Image.new('L', (KEY * k, KEY * k))
    ImageDraw.Draw(big).rounded_rectangle((6 * k, 6 * k, (KEY - 6) * k, (KEY - 6) * k), 14 * k,
                                          fill=255)
    screen = _warp(big.resize((S, S), Image.LANCZOS)).resize((KEY, KEY), Image.LANCZOS)

    glass = Image.new('RGB', (KEY, KEY))            # faintly lit from the middle
    shade = Image.new('L', (KEY, KEY))              # vignette, scanlines, the tube's soft rim
    rim = screen.filter(ImageFilter.GaussianBlur(5)).load()
    gp, sp = glass.load(), shade.load()
    for y in range(KEY):
        scan = 0.74 if y % 3 == 2 else 1.0
        for x in range(KEY):
            r = math.hypot((x - 80) / 80, (y - 82) / 80)
            f = max(0.0, 1 - r) ** 1.6
            gp[x, y] = (int(3 + 7 * f), int(9 + 26 * f), int(6 + 14 * f))
            vig = 1 - 0.38 * min(1.0, r / 1.35) ** 2.2
            sp[x, y] = int(255 * scan * vig * (rim[x, y] / 255) ** 0.8)
    shade = Image.merge('RGB', (shade,) * 3)

    # glare: a broad sheen and a bright curved streak on the upper left of the glass
    g = Image.new('L', (KEY * k, KEY * k))
    gd = ImageDraw.Draw(g)
    gd.ellipse((-40 * k, -120 * k, 170 * k, 64 * k), fill=60)
    gd.arc((14 * k, 13 * k, 150 * k, 150 * k), 192, 252, fill=255, width=3 * k)
    g = g.resize((KEY, KEY), Image.LANCZOS).filter(ImageFilter.GaussianBlur(2.5))
    g = ImageChops.multiply(g, screen).point(lambda v: v * 40 // 255)
    glare = Image.merge('RGB', (g, g, g))

    bezel = Image.new('RGB', (KEY, KEY))            # dark plastic, lit a little from above
    bp = bezel.load()
    for y in range(KEY):
        f = 1 - y / KEY
        for x in range(KEY):
            bp[x, y] = (int(8 + 14 * f), int(9 + 15 * f), int(9 + 14 * f))
    return glass, shade, glare, bezel, ImageChops.invert(screen)


def _band(t):
    """The refresh band rolling down the glass, twice a loop."""
    yc = -40 + (KEY + 80) * ((t / LOOP_S * 2) % 1.0)
    col = Image.new('L', (1, KEY))
    col.putdata([int(255 * math.exp(-((y - yc) / 16) ** 2)) for y in range(KEY)])
    return nearest(col, (KEY, KEY))


def _glitch(img, strength, seed):
    """An RGB split and a couple of torn scanline strips."""
    rng = random.Random(seed)
    a = max(1, round(3 * strength))
    r, g, b = img.split()
    img = Image.merge('RGB', (ImageChops.offset(r, a, 0), g, ImageChops.offset(b, -a, 0)))
    for _ in range(2):
        y, h = rng.randrange(20, 130), rng.randrange(4, 10)
        dx = rng.choice((-1, 1)) * max(1, round(rng.uniform(3, 6) * strength))
        img.paste(img.crop((0, y, KEY, y + h)), (dx, y))
    return img


def render(t):
    t = t % LOOP_S
    log, line = _state(t)
    page = Image.new('L', (S, S))
    rects = []
    _draw_log(page, t, log, rects)
    if line is not None:
        _draw_line(page, t, line, rects)
    _draw_popup(page, t, rects)
    _rain(page, t, _surge(t), rects)

    lit = _warp(page).resize((KEY, KEY), Image.LANCZOS)
    band = _band(t)
    lit = ImageChops.add(lit, ImageChops.multiply(lit, band).point(BAND_BOOST))
    img = _tint(lit, PHOS)
    small = lit.resize((40, 40), Image.BOX)             # phosphor bloom: tight glow, wide halo
    for radius, luts in ((1.6, GLOW), (5, HALO)):
        blur = small.filter(ImageFilter.GaussianBlur(radius)).resize((KEY, KEY), Image.BILINEAR)
        img = ImageChops.add(img, _tint(blur, luts))

    glass, shade, glare, bezel, bezel_mask = _tube()
    img = ImageChops.add(img, glass)
    img = ImageChops.add(img, _tint(band, BAND))
    img = ImageChops.multiply(img, shade)
    img = ImageChops.add(img, glare)
    img.paste(bezel, (0, 0), bezel_mask)

    frame = round(t * HZ)
    for start, frames, strength in GLITCHES:
        k = frame - round(start * HZ)
        if 0 <= k < frames:
            img = _glitch(img, strength * (1 - k / frames), round(start * 100) + k)
    return img

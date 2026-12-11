#!/usr/bin/env python3
"""kbview - pictures and numbers of what the GALLEON 100 SD keyboard's lights
do in a theme, drawn from the scene code with no hardware: the way to judge a
keyboard look (orchestratorgb/themes/kb_looks.py) off the keyboard.

  python3 tools/kbview.py sheet ember [--start S] [--seconds 12] [--count 24] [--cols 4] --out ember-sheet.png
  python3 tools/kbview.py strip ember [--start S] [--seconds 30] --out ember-strip.png
  python3 tools/kbview.py stats ember [--seconds 60]

sheet: a contact sheet of keyboard pictures; strip: the lights over time, one
row each, with the largest one-frame jump under it; stats: numbers on every
frame (the largest jump, brightness, dark keys, the look's call time).

Any name in anims.SCENES works (ember, beads, firefly, ...). Every command
also takes --wash (draw the keyboard with engine.default_kb, the old wash,
even when the scene has its own render_kb: the baseline to compare with) and
--repo PATH (another checkout, the folder that holds its orchestratorgb/, to compare
with; by default the checkout this file is in).

Nothing here opens a device or talks to the running app. Each command imports
the scene and engine code, steps the scene from t = 0 at the engine's paced
frame step (1/95 s, every step, none skipped), lets the scene's render_kb
paint frame.kb (engine.default_kb in the scene's palette when it has none),
and judges the bytes engine.pack_colors(frame.kb, 1.0) would hand the
keyboard: R, G, B for each of the 146 slots, after the engine's hue-keeping
limit. Random streams are seeded the way tools/regress.py seeds them, so runs
repeat.

A picture is a model, not a photograph. The keys sit where galleon.KEY_POS
puts them (standard ANSI geometry, not measured); the bar's place, print and
blending are measured off photos of test frames on a real keyboard;
each key's glow in its cap and the bloom round it are a plain model, not
measured. An LED byte v is treated as linear light and shown as
255 * (v / 255) ** (1 / 2.2), so dim LEDs do not vanish on a monitor; a monitor
still cannot show how a lit key looks in a dark room. Only the keyboard itself
says how a look really looks.
"""
import argparse
import importlib
import math
import operator
import random
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageMath

REPO = str(Path(__file__).resolve().parents[1])     # the checkout this file is in
FPS = 95                    # the engine's paced frame rate (engine.PACED_FPS)
DT = 1 / FPS
GAMMA = 1 / 2.2
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
ROW_NAMES = ("Esc / F row", "number row", "Tab row", "Caps row", "Shift row", "Ctrl row")


def font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default(size)


def smoothstep(x):
    x = 0.0 if x < 0.0 else 1.0 if x > 1.0 else x
    return x * x * (3 - 2 * x)


def screen(v):
    """An LED byte (0-255, may be a mean) as a screen value: linear light to sRGB."""
    return round(255 * (v / 255) ** GAMMA)


def wrap(draw, text, fnt, width):
    """text broken into lines no wider than width pixels."""
    lines, line = [], ""
    for word in text.split(" "):
        test = f"{line} {word}" if line else word
        if line and draw.textlength(test, font=fnt) > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


# -- the scene, stepped the way the engine steps it ---------------------------------------

class Seeded(random.Random):
    """As in tools/regress.py: a random.Random() made without a seed is seeded
    by the order it was made in, so a scene's own streams repeat from run to run."""
    n = 0

    def __init__(self, x=None):
        if x is None:
            Seeded.n += 1
            x = 7919 * Seeded.n
        super().__init__(x)


def nearest(img, size):
    """img.resize(size, Image.NEAREST) as it was before an Ubuntu Pillow update
    broke it; the same as orchestratorgb/engine/stretch.py, kept here because `load`
    may be handed a tree from before that file."""
    w, h = size
    if (w, h) == img.size:
        return img.copy()
    return img.transform((w, h), Image.AFFINE, (img.width / w, 0, 0, 0, img.height / h, 0), Image.NEAREST)


def load(repo):
    """The scenes, the engine and the keyboard's file of the checkout `repo`, whichever names
    it has them by: the app's folder now, ledlab/ before 2026-12-11, and flat before the
    folders."""
    sys.path.insert(0, repo)

    def first(*names):
        for name in names:
            try:
                return importlib.import_module(name)
            except ModuleNotFoundError as error:
                if not name.startswith(error.name or name):
                    raise
        raise ModuleNotFoundError(f'{repo} has none of {", ".join(names)}')
    package = 'orchestratorgb' if (Path(repo) / 'orchestratorgb' / '__init__.py').is_file() else 'ledlab'
    anims = first(f'{package}.themes.anims', f'{package}.anims')
    engine = first(f'{package}.engine.engine', f'{package}.engine')
    galleon = first(f'{package}.devices.galleon', f'{package}.galleon')
    random.Random = Seeded
    return anims, engine, galleon


def look_name(mods, name, wash):
    anims = mods[0]
    cls = anims.SCENES[name]
    pal = "the scene's palette" if hasattr(cls, "palette") else "the standing palette"
    if getattr(cls, "render_kb", None) is None:
        return f"no render_kb: engine.default_kb in {pal}"
    if wash:
        return f"--wash: engine.default_kb in {pal}, not {cls.__name__}.render_kb"
    return f"{cls.__name__}.render_kb"


def run(mods, name, last, wash=False):
    """Step scene `name` from t = 0 and yield (k, t, sent, look_ns) for frames
    0 .. last: sent is what pack_colors would hand the keyboard, look_ns how
    long the keyboard look call alone took. wash: draw the keyboard with
    engine.default_kb even when the scene has its own render_kb."""
    anims, engine, _ = mods
    random.seed(12345)
    Seeded.n = 0
    scene = anims.SCENES[name]()
    frame = engine.Frame()
    look = None if wash else getattr(scene, "render_kb", None)
    pal = getattr(scene, "palette", engine.palette)
    clock = time.perf_counter_ns
    began = shown = time.monotonic()
    for k in range(last + 1):
        t = k * DT
        frame.clear()
        scene.render(frame, t, DT)
        a = clock()
        if look is not None:
            look(frame, t, DT)
        else:
            engine.default_kb(frame, t, DT, pal)
        b = clock()
        yield k, t, engine.pack_colors(frame.kb, 1.0), b - a
        now = time.monotonic()
        if now - shown >= 10:           # only a slow run says how far it is
            shown = now
            print(f"  {name}: {t:.0f} of {last * DT:.0f} s stepped, {now - began:.0f} s so far",
                  file=sys.stderr, flush=True)


def key_rows(galleon):
    """The keys row by row, top row first, left to right, as
    (name, slot, x, y, width) in key units (x from the Esc edge, y down from the F row)."""
    rows = []
    for y, row in galleon._ROWS:
        x, keys = 0.0, []
        for name, w in row:
            if name is not None:
                assert galleon.KEY_POS[name] == (x + w / 2, y + 0.5), name
                keys.append((name, galleon.KEY_INDEX[name], x, y, w))
            x += w
        rows.append(keys)
    return rows


# -- the keyboard as a picture ------------------------------------------------------------

TILE_U = 19.6                     # a picture's width in key units
LABEL_PX = 15                     # the time line above each picture
BODY = (-0.35, -1.25, 18.6, 6.85)  # the keyboard's case (x0, y0, x1, y1), key units
BAR_Y = (-0.83, -0.50)            # the bar's top and bottom edge (from a photo of a real one)
INSET, RADIUS = 0.07, 0.12        # a cap's edge inside its key cell; its corner radius
GLOW_S = 0.27                     # how far a key's glow spreads in its cap (key units)
GLOW_WIDE = 0.15                  # ... and how much further along a wider key, per extra unit
BLOOM_S = 0.22                    # the bloom's spread past the cap (key units)
BLOOM = 0.55                      # its strength
BLOOM_ON_CAPS = 0.25              # how much of the bloom shows on top of a cap
BAR_BLOOM = 0.4                   # the bar spills less light than a key (from a photo)
BLEND = 0.2                       # bar: each block blends into the next this far (in blocks)
                                  # either side of their boundary (from a photo: ~1/4 block)
DENSE = 1.5                       # bar: its print is full from this far (in blocks) from the middle
LOGO_U = 1.8                      # bar: the CORSAIR logo's length (from a photo)
MARK_U = 0.42                     # bar: the pitch of its printed marks (from a photo)
SS = 4                            # supersampling for the fixed shapes' edges
BG, CASE, CAP, RIM = (16, 16, 18), (24, 24, 27), (32, 32, 36), (50, 50, 56)
LUT = [screen(i * 255 / 65535) for i in range(65536)]   # linear 0..65535 -> screen 0..255


def lin(c):
    return (c / 255) ** 2.2


def pixels(im):
    get = getattr(im, "get_flattened_data", None)
    return list(get() if get else im.getdata())


def fimage(size, values):
    im = Image.new("F", size)
    im.putdata(values)
    return im


def blur(im, sigma):
    """Gaussian blur of a float image (Pillow blurs 8-bit images only, which
    would band the dim tails of the bloom)."""
    r = max(1, int(3 * sigma))
    ws = [math.exp(-0.5 * (i / sigma) ** 2) for i in range(-r, r + 1)]
    total = sum(ws)
    w, h = im.size
    for along_x in (True, False):
        out = None
        for i, wt in zip(range(-r, r + 1), ws):
            part = im.crop((i, 0, w + i, h) if along_x else (0, i, w, h + i))  # zeros past the edge
            k = wt / total
            if out is None:
                out = ImageMath.lambda_eval(lambda a: a["p"] * k, p=part)
            else:
                out = ImageMath.lambda_eval(lambda a: a["o"] + a["p"] * k, o=out, p=part)
        im = out
    return im


def bar_weights(u, kw, n):
    """How much of each bar block's colour shows at u (key units from the Esc
    end): a block's own colour across its middle, blended into the next one
    over BLEND of a block either side of their boundary."""
    s = u / (kw / n)
    w = []
    for j in range(n):
        left = 1.0 if j == 0 else smoothstep((s - j + BLEND) / (2 * BLEND))
        right = 1.0 if j == n - 1 else 1.0 - smoothstep((s - j - 1 + BLEND) / (2 * BLEND))
        w.append(left * right)
    return w


class Board:
    """One keyboard picture at px pixels per key unit. Everything that does not
    change (case, caps, where each light shows and how strongly) is built
    once; a frame is then a handful of whole-picture sums in linear light."""

    def __init__(self, galleon, px):
        self.px = px
        self.kw = galleon.KB_WIDTH
        self.w = round(TILE_U * px)
        self.x0 = round((TILE_U - self.kw) / 2 * px)
        self.y0 = LABEL_PX + round((0.15 - BODY[1]) * px)
        self.h = self.y0 + round((BODY[3] + 0.2) * px)
        self.keys = [key for row in key_rows(galleon) for key in row]
        self.bar = galleon.BAR_SLOTS
        size = (self.w, self.h)

        caps = pixels(self.mask(self.draw_caps))
        inner = pixels(self.mask(lambda d, X, Y: self.draw_caps(d, X, Y, shrink=1.0 / px)))
        body = pixels(self.mask(self.draw_body))
        bar = pixels(self.mask(self.draw_bar))

        # the dark parts, in linear light
        self.base = []
        for c in range(3):
            bg, case, cap, rim = lin(BG[c]), lin(CASE[c]), lin(CAP[c]), lin(RIM[c])
            self.base.append(fimage(size, [
                bg + (case - bg) * b / 255 + (cap - case) * i / 255 + (rim - cap) * (a - i) / 255
                for b, a, i in zip(body, caps, inner)]))
        # where each light shows, 0..1 of its value: a key glows in its cap,
        # brightest in the middle; the bar shows through its print and logo
        light = [v / 255 for v in bar]
        for name, slot, x, y, kw in self.keys:
            sx, sy = GLOW_S + GLOW_WIDE * (kw - 1), GLOW_S
            cx, cy = x + kw / 2, y + 0.5
            x1, y1, x2, y2 = self.cell(x, y, kw)
            for py in range(y1, y2 + 1):
                ey = ((py + 0.5 - self.y0) / px - cy) / sy
                for qx in range(x1, x2 + 1):
                    ex = ((qx + 0.5 - self.x0) / px - cx) / sx
                    i = py * self.w + qx
                    light[i] = math.exp(-0.5 * (ex * ex + ey * ey)) * caps[i] / 255
        self.light = fimage(size, light)
        self.leak = fimage(size, [BAR_BLOOM if b else 1.0 for b in bar])   # how much of it blooms
        self.gap = fimage(size, [1.0 - (1.0 - BLOOM_ON_CAPS) * a / 255 for a in caps])

        # the bar's colour along its length, per pixel column
        self.bar_x = (math.floor(self.X(0)), math.ceil(self.X(self.kw)))
        self.bar_y = (math.floor(self.Y(BAR_Y[0])), math.ceil(self.Y(BAR_Y[1])))
        self.bar_mix = [bar_weights((qx + 0.5 - self.x0) / px, self.kw, len(self.bar))
                        for qx in range(*self.bar_x)]
        self.small, self.tiny = font(11), font(10)

    def X(self, u):
        return self.x0 + u * self.px

    def Y(self, v):
        return self.y0 + v * self.px

    def cell(self, x, y, w):
        """A key's cell in whole pixels (inclusive), which covers its cap."""
        return (round(self.X(x)), round(self.Y(y)), round(self.X(x + w)) - 1, round(self.Y(y + 1)) - 1)

    def mask(self, draw):
        """Coverage (0-255) of a shape drawn at SS times the size, for soft edges."""
        big = Image.new("L", (self.w * SS, self.h * SS), 0)
        draw(ImageDraw.Draw(big), lambda u: self.X(u) * SS, lambda v: self.Y(v) * SS)
        return big.resize((self.w, self.h), Image.BOX)

    def draw_caps(self, d, X, Y, shrink=0.0):
        e = INSET + shrink
        for name, slot, x, y, w in self.keys:
            d.rounded_rectangle((X(x + e), Y(y + e), X(x + w - e), Y(y + 1 - e)),
                                radius=(RADIUS - shrink) * self.px * SS, fill=255)

    def draw_body(self, d, X, Y):
        x0, y0, x1, y1 = BODY
        d.rounded_rectangle((X(x0), Y(y0), X(x1), Y(y1)), radius=0.3 * self.px * SS, fill=255)

    def draw_bar(self, d, X, Y):
        """The bar's print: full at both ends, thinning out toward the middle,
        where the CORSAIR logo is (measured off photos of a real one)."""
        mid, block = self.kw / 2, self.kw / len(self.bar)
        top, bottom = BAR_Y
        tall = bottom - top
        dense = DENSE * block
        r = 0.3 * tall * self.px * SS
        d.rounded_rectangle((X(0), Y(top), X(mid - dense), Y(bottom)), radius=r, fill=255)
        d.rounded_rectangle((X(mid + dense), Y(top), X(self.kw), Y(bottom)), radius=r, fill=255)
        inner = LOGO_U / 2 + 0.1
        j = 0
        while dense - (j + 0.5) * MARK_U > inner:      # marks shrink toward the logo
            far = dense - (j + 0.5) * MARK_U
            q = 0.12 + 0.88 * smoothstep((far - inner) / (dense - inner))   # 1 = touching marks
            mw, mh = MARK_U * q, tall * (0.35 + 0.65 * q)
            for side in (-1, 1):
                u = mid + side * far
                d.rounded_rectangle((X(u - mw / 2), Y(top + (tall - mh) / 2),
                                     X(u + mw / 2), Y(top + (tall + mh) / 2)),
                                    radius=0.3 * min(mw, mh) * self.px * SS, fill=255)
            j += 1
        letters = font(max(4, round(0.75 * tall * self.px * SS / 0.73)))
        for i, ch in enumerate("CORSAIR"):
            u = mid - LOGO_U / 2 + (i + 0.5) * LOGO_U / 7
            d.text((X(u), Y(top + tall / 2)), ch, fill=255, font=letters, anchor="mm")

    def draw(self, sent, label, note=""):
        """The keyboard as it shows `sent`, the bytes the keyboard is handed."""
        size = (self.w, self.h)
        bars = [sent[3 * slot:3 * slot + 3] for slot in self.bar]
        bw, bh = self.bar_x[1] - self.bar_x[0], self.bar_y[1] - self.bar_y[0]
        chans = []
        for c in range(3):
            field = Image.new("F", size, 0.0)          # each light's value over its area
            d = ImageDraw.Draw(field)
            for name, slot, x, y, w in self.keys:
                v = sent[3 * slot + c]
                if v:
                    d.rectangle(self.cell(x, y, w), fill=v / 255)
            vals = [sum(m * b[c] for m, b in zip(mix, bars)) / 255 for mix in self.bar_mix]
            field.paste(nearest(fimage((bw, 1), vals), (bw, bh)), (self.bar_x[0], self.bar_y[0]))
            shown = ImageMath.lambda_eval(lambda a: a["f"] * a["m"], f=field, m=self.light)
            bloom = blur(ImageMath.lambda_eval(lambda a: a["s"] * a["k"], s=shown, k=self.leak),
                         BLOOM_S * self.px)
            total = ImageMath.lambda_eval(
                lambda a: (a["base"] + a["shown"] + a["bloom"] * BLOOM * a["gap"]) * 65535.0,
                base=self.base[c], shown=shown, bloom=bloom, gap=self.gap)
            chans.append(total.convert("I").point(LUT, "L"))
        tile = Image.merge("RGB", chans)
        d = ImageDraw.Draw(tile)
        d.text((6, 1), label, fill=(190, 190, 190), font=self.small)
        if note:
            d.text((self.w - 6, 2), note, fill=(110, 110, 110), font=self.tiny, anchor="ra")
        return tile


def sheet(mods, name, start, seconds, count, cols, out, wash=False):
    galleon = mods[2]
    cols = max(1, min(cols, count))
    ks = [int((start + i * seconds / count) * FPS + 0.5) for i in range(count)]
    gap, edge = 4, 6
    px = min(20, int((1600 - 2 * edge - gap * (cols - 1)) / (TILE_U * cols)))   # sheet <= ~1600 px
    board = Board(galleon, px)
    tiles = {}
    wanted = set(ks)
    for k, t, sent, _ in run(mods, name, max(ks), wash):
        if k in wanted:
            tiles[k] = board.draw(sent, f"{t:.2f} s", f"frame {k}")
    rows = math.ceil(count / cols)
    W = 2 * edge + cols * board.w + (cols - 1) * gap
    title = (f"{name}: keyboard every {seconds / count:.2f} s from {start:.2f} s ({look_name(mods, name, wash)}). "
             f"Colours are the bytes sent; an LED byte v is shown as 255*(v/255)^(1/2.2).")
    fnt = font(12)
    lines = wrap(ImageDraw.Draw(Image.new("RGB", (1, 1))), title, fnt, W - 2 * edge)
    head = 8 + 15 * len(lines)
    H = head + edge + rows * board.h + (rows - 1) * gap
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(lines):
        d.text((edge, 4 + 15 * i), line, fill=(200, 200, 200), font=fnt)
    for i, k in enumerate(ks):
        r, c = divmod(i, cols)
        img.paste(tiles[k], (edge + c * (board.w + gap), head + r * (board.h + gap)))
    img.save(out)
    return img.size


# -- the keyboard over time ---------------------------------------------------------------

FPC = 5            # frames a column: 19 columns a second, each the mean of 5 whole frames
COL_W, ROW_H = 2, 4
ROW_GAP, BAR_GAP = 3, 7
LEFT = 92          # room for the row names
LANE_H = 30


def strip(mods, name, start, seconds, out, wash=False):
    galleon = mods[2]
    groups = [("bar blocks", [(f"bar {i + 1}", s) for i, s in enumerate(galleon.BAR_SLOTS)])]
    groups += [(ROW_NAMES[i], [(n, s) for n, s, *_ in row]) for i, row in enumerate(key_rows(galleon))]
    slots = [s for _, members in groups for _, s in members]
    offsets = [3 * s + c for s in slots for c in range(3)]
    pick = operator.itemgetter(*offsets)
    first = int(start * FPS + 0.5)
    ncol = max(1, int(seconds * FPS) // FPC)
    last = first + ncol * FPC - 1
    sums = [[0] * len(offsets) for _ in range(ncol)]
    jumps = [0] * ncol          # largest one-frame change of any light channel, per column
    prev = None
    for k, t, sent, _ in run(mods, name, last, wash):
        cur = pick(sent)
        if k >= first:
            col = (k - first) // FPC
            sums[col] = list(map(operator.add, sums[col], cur))
            if prev is not None:
                jumps[col] = max(jumps[col], max(map(abs, map(operator.sub, cur, prev))))
        prev = cur
    shade = [screen(v / FPC) for v in range(255 * FPC + 1)]   # mean of FPC bytes -> screen

    width = LEFT + ncol * COL_W + 14
    big, small, tiny = font(12), font(11), font(10)
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    title = wrap(probe, f"{name}: keyboard over time, {first / FPS:.2f} to {(last + 1) / FPS:.2f} s "
                        f"({look_name(mods, name, wash)})", big, width - 12)
    notes = wrap(probe, f"Each column is the mean of {FPC} frames ({FPC / FPS * 1000:.0f} ms) in linear light, "
                        f"shown as 255*(v/255)^(1/2.2). Rows: the bar's 7 blocks left to right, then the keys "
                        f"row by row, left to right. Ticks: seconds. Bottom lane: the largest change of any "
                        f"light channel from one frame to the next within each column (height 0-255, orange "
                        f"from 32); the largest here is {max(jumps)}.", tiny, width - 12)
    top = 8 + 15 * len(title) + 18
    rows_h = sum(len(m) * ROW_H for _, m in groups) + BAR_GAP + ROW_GAP * (len(groups) - 2)
    lane_top = top + rows_h + 12
    height = lane_top + LANE_H + 14 + 13 * len(notes)
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)
    for i, line in enumerate(title):
        d.text((6, 4 + 15 * i), line, fill=(200, 200, 200), font=big)
    for i, line in enumerate(notes):
        d.text((6, lane_top + LANE_H + 10 + 13 * i), line, fill=(140, 140, 140), font=tiny)
    y, at = top, 0
    for gi, (label, members) in enumerate(groups):
        n = len(members)
        block = Image.new("RGB", (ncol, n))
        block.putdata([tuple(shade[sums[col][3 * (at + li) + c]] for c in range(3))
                       for li in range(n) for col in range(ncol)])
        img.paste(nearest(block, (ncol * COL_W, n * ROW_H)), (LEFT, y))
        d.text((LEFT - 8, y + n * ROW_H / 2), label, fill=(170, 170, 170), font=small, anchor="rm")
        y += n * ROW_H + (BAR_GAP if gi == 0 else ROW_GAP)
        at += n
    bottom = y - ROW_GAP
    every = 1 if FPS / FPC * COL_W >= 24 else 5      # a number every second when there is room
    s = math.ceil(first / FPS)
    while s * FPS <= last + 1:
        x = LEFT + (s * FPS - first) / FPC * COL_W
        tall = 5 if s % 5 == 0 else 3
        d.line((x, top - 2 - tall, x, top - 2), fill=(150, 150, 150))
        d.line((x, bottom + 2, x, bottom + 2 + tall), fill=(150, 150, 150))
        d.line((x, lane_top - 1 - tall, x, lane_top - 1), fill=(110, 110, 110))
        if s % every == 0:
            d.text((x, top - 9), f"{s}", fill=(170, 170, 170), font=tiny, anchor="ms")
        s += 1
    # the lane: how far any light jumped in one frame, inside each column
    d.rectangle((LEFT, lane_top, LEFT + ncol * COL_W - 1, lane_top + LANE_H), fill=(22, 22, 25))
    for col, j in enumerate(jumps):
        if j:
            hgt = max(1, round(j / 255 * LANE_H))
            x = LEFT + col * COL_W
            d.rectangle((x, lane_top + LANE_H - hgt, x + COL_W - 1, lane_top + LANE_H),
                        fill=(225, 120, 60) if j >= 32 else (170, 170, 170))
    d.text((LEFT - 8, lane_top + LANE_H / 2), "1-frame jump", fill=(170, 170, 170), font=small, anchor="rm")
    img.save(out)
    return img.size


# -- numbers ------------------------------------------------------------------------------

def stats(mods, name, seconds, wash=False):
    galleon = mods[2]
    keys = [slot for row in key_rows(galleon) for _, slot, *_ in row]
    bar = list(galleon.BAR_SLOTS)
    used = sorted(keys + bar)
    offsets = [3 * s + c for s in used for c in range(3)]
    pick = operator.itemgetter(*offsets)
    taken = set(used)
    spare = [3 * s + c for s in range(galleon.LED_COUNT) if s not in taken for c in range(3)]
    kr, kg, kb = (operator.itemgetter(*[3 * s + c for s in keys]) for c in range(3))
    br, bg, bb = (operator.itemgetter(*[3 * s + c for s in bar]) for c in range(3))
    names = {slot: key for key, slot in galleon.KEY_INDEX.items()}
    names.update({s: f"bar block {i + 1} of 7" for i, s in enumerate(bar)})

    n = max(2, int(round(seconds * FPS)))
    jumps, looks = [], []
    worst = (0, None, None)          # (size, offset into sent, frame)
    key_sum = bar_sum = dark = bright = 0
    stray = None
    prev = None
    for k, t, sent, ns in run(mods, name, n - 1, wash):
        looks.append(ns)
        cur = pick(sent)
        if prev is not None:
            big = max(map(abs, map(operator.sub, cur, prev)))
            jumps.append(big)
            if big > worst[0]:
                i = next(i for i, (a, b) in enumerate(zip(cur, prev)) if abs(a - b) == big)
                worst = (big, offsets[i], k)
        prev = cur
        tops = list(map(max, kr(sent), kg(sent), kb(sent)))
        key_sum += sum(tops)
        dark += sum(1 for m in tops if m < 8)
        bright += sum(1 for m in tops if m > 200)
        bar_sum += sum(map(max, br(sent), bg(sent), bb(sent)))
        if stray is None and any(sent[j] for j in spare):
            stray = (k, next(j // 3 for j in spare if sent[j]))

    def rank(values, p):             # nearest-rank percentile
        s = sorted(values)
        return s[max(0, math.ceil(p * len(s)) - 1)]

    big, at, k = worst
    print(f"{name}: {n} frames = {n / FPS:.1f} s at 1/{FPS} s, from t = 0 ({look_name(mods, name, wash)})")
    if big:
        slot, ch = divmod(at, 3)
        print(f"  largest one-frame change : {big} (slot {slot} {names[slot]}, {'RGB'[ch]}) "
              f"from frame {k - 1} to {k}, t = {k / FPS:.3f} s")
    else:
        print("  largest one-frame change : 0 (nothing moved)")
    print(f"  99.9th percentile of it  : {rank(jumps, 0.999)}   "
          f"(99th: {rank(jumps, 0.99)}, median: {rank(jumps, 0.5)}; per frame, nearest rank)")
    print(f"  mean brightness          : keys {key_sum / (n * len(keys)):.1f}, "
          f"bar {bar_sum / (n * len(bar)):.1f}   (0-255, mean of the brightest channel)")
    print(f"  key-frames under 8       : {100 * dark / (n * len(keys)):.2f} %")
    print(f"  key-frames over 200      : {100 * bright / (n * len(keys)):.2f} %")
    slowest = max(range(len(looks)), key=looks.__getitem__)
    print(f"  keyboard look call       : median {rank(looks, 0.5) / 1000:.0f} us, "
          f"worst {looks[slowest] / 1000:.0f} us (frame {slowest}, t = {slowest / FPS:.2f} s)")
    if stray is None:
        print(f"  unused slots             : all {len(spare) // 3} stayed 0")
    else:
        print(f"  unused slots             : slot {stray[1]} lit at frame {stray[0]} (no light there)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("scene")
    common.add_argument("--repo", default=REPO,
                        help="the checkout (the folder holding orchestratorgb/) to read; default: this file's")
    common.add_argument("--wash", action="store_true",
                        help="draw the keyboard with engine.default_kb even when the scene has render_kb")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("sheet", parents=[common], help="contact sheet of keyboard pictures")
    a.add_argument("--start", type=float, default=0.0)
    a.add_argument("--seconds", type=float, default=12.0)
    a.add_argument("--count", type=int, default=24)
    a.add_argument("--cols", type=int, default=4,
                   help="pictures a row; past 4 the pictures shrink to keep the sheet ~1600 px wide")
    a.add_argument("--out", required=True)
    a = sub.add_parser("strip", parents=[common], help="time picture: x is time, y the lights")
    a.add_argument("--start", type=float, default=0.0)
    a.add_argument("--seconds", type=float, default=30.0)
    a.add_argument("--out", required=True)
    a = sub.add_parser("stats", parents=[common], help="numbers measured on the sent bytes, every frame")
    a.add_argument("--seconds", type=float, default=60.0)
    args = p.parse_args()
    if not args.seconds > 0 or getattr(args, "start", 0) < 0 or getattr(args, "count", 1) < 1:
        p.error("--seconds and --count must be positive and --start not negative")

    mods = load(args.repo)
    if args.scene not in mods[0].SCENES:
        p.error(f"no scene {args.scene!r}; known: {', '.join(sorted(mods[0].SCENES))}")
    began = time.monotonic()
    if args.cmd == "sheet":
        size = sheet(mods, args.scene, args.start, args.seconds, args.count, args.cols, args.out, args.wash)
    elif args.cmd == "strip":
        size = strip(mods, args.scene, args.start, args.seconds, args.out, args.wash)
    else:
        stats(mods, args.scene, args.seconds, args.wash)
    took = time.monotonic() - began
    if args.cmd == "stats":
        print(f"  took {took:.1f} s")
    else:
        print(f"wrote {args.out} ({size[0]} x {size[1]} px) in {took:.1f} s", file=sys.stderr)


if __name__ == "__main__":
    main()

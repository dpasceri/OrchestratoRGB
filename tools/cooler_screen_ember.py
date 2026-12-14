#!/usr/bin/env python3
"""Draws ember's pictures for the cooler's round screen: a murmuration of embers.

    python3 tools/cooler_screen_ember.py                    # into orchestratorgb/themes/ember/
    python3 tools/cooler_screen_ember.py --out DIR          # into DIR (DIR/ember/cooler_pictures/NNN.jpg ...)
    python3 tools/cooler_screen_ember.py --look 0,140,347 --out DIR   # only those frames, as PNG

What the pictures are, and when the screen shows which, is orchestratorgb/themes/ember/cooler_screen.py: this
draws the frames its table names (LOOP frames of the flock, then CLIP frames of the roar)
and writes DIR/ember/cooler_pictures/000.jpg ..., its loop.json and the still DIR/ember/cooler_still.jpg.

The flock is a thin sheet of embers folding and tumbling in three dimensions, with waves of
agitation running through it (embers.vert); behind it the chamber's smoke, lit from below
by the coals and from within by the embers (chamber.frag). In the roar's clip the flock is
drawn into the knot, the knot bursts, flames leap up from the bed with the roar's own shape
while the embers hang above them, and the embers gather back into the flock.

The same command draws the same pictures again, dot for dot, on this PC: nothing in it is
left to chance (every ember's place, its flicker, the smoke are hashes of fixed numbers),
and every frame is a function of its number alone.

It draws with OpenGL on the monitor's own card (orchestratorgb/screensaver/gl.py), as the screen
saver's tools do, and keeps their rules (docs/SCREENSAVER.md): it takes the card
that tools.take_card('auto', wait=True) gives in its turn (while the screen saver shows, it
waits), looks again about once a second while it draws and waits whenever the screen saver
shows (tools.Lookout), and hands the card one small frame at a time with a pause between.
Each frame is drawn at 960 by 960 and taken down to the screen's 480 by 480.
"""
import argparse
import io
import json
import math
import os
from pathlib import Path
import re
import sys
import time

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from PIL import Image  # noqa: E402

from orchestratorgb.themes.ember import cooler_screen as table  # noqa: E402
from orchestratorgb.themes.ember.field import roar_shape  # noqa: E402

SHADERS = Path(__file__).with_name('cooler_screen_ember')
SIZE = 480                      # the screen's dots across
DRAW = 960                      # dots across each frame is drawn at
# JPEG quality: each picture is written at QUALITY, or, when that takes more than MOST bytes,
# at the highest quality below it that fits (never below LEAST): busy frames (the burst, the
# flames, the widest sheet of the flock) give up detail nobody sees in motion, and neighbouring
# frames of the loop end up at most a step or two apart, so nothing pumps. MOST is 18 of the
# screen's reports (coolerscreen.packets: 1,016 bytes of picture each), so that even a second
# of nothing but such pictures, 20 of them, is 368,640 bytes on the wire: under the 380,000 a
# second seen to leave the fans' frame rate alone on a USB hub the screen shares with them.
QUALITY = 82
LEAST = 50
MOST = 18 * 1016
STILL = 0                       # the loop frame that is the still (ember.jpg): the flock as one long ribbon, curled across the round

# the flock
EMBERS = 2800                   # embers in the flock
GAIN = 1.2                      # how bright one ember is (the flock's bands are bright where many crowd)
WIDTH = 0.0036                  # an ember's half width in focus (the picture is 2 across)
DOF = 0.014                     # how much wider an ember grows for each unit of depth out of focus
FOCUS = (0.0, 0.15)             # the depth in focus: its middle, and how far it drifts over the loop
KNOT = 0.15                     # the knot's radius
BLUR = 1.3 / table.RATE         # s of motion a streak shows in the loop: a frame and a third, so a breath's speed-up still runs smooth
BLUR_CLIP = 1.0 / table.RATE    # ... and in the roar's clip, which always runs a frame a frame
BLOOM = 0.55                    # how much of the embers' light spreads round them
LIT = 2.0                       # how much the embers' light, spread wide, lights the smoke round them
HANG_LIT = 0.6                  # ... and how much of that is cut while they hang flung apart after the burst
# the roar's clip: the flock's own time runs this much further during it, so that its last
# frame is the frame before HUB; it is spent while the flock is a knot or flung apart
EXTRA = table.LOOP_S - table.CLIP_S - 1.0 / table.RATE
RACE = (table.WIND - 0.5, table.WIND + 2.0)
DIM = 0.55                      # the coals sink to this much less as the knot draws in
FLARE = 0.7                     # ... and flare this much more at the height of the roar


def smoother(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def clip_time(j):
    """s into the roar's clip that clip frame j shows (frame RELEASE: the burst's instant)."""
    return (j + 1) / table.RATE


def flock_time(u):
    """The flock's own time (s into the loop) u s into the roar's clip."""
    a, b = RACE
    return table.HUB / table.RATE + u + EXTRA * smoother((u - a) / (b - a))


def coals(u):
    """The coals' glow u s into the clip: they sink as the knot draws in and flare with the
    roar (ember.look.roar_shape, as the cooler's lights flare), back to 1 by the clip's end."""
    if u < table.WIND:
        dim = DIM * smoother(u / table.WIND)
    else:
        dim = DIM * (1.0 - smoother((u - table.WIND) / 0.35))
    return (1.0 - dim) * (1.0 + FLARE * roar_shape(u - table.WIND))


def lit(u):
    """How much the embers' own light, spread wide, lights the smoke u s into the clip: as in
    the loop until the burst; while they hang flung all over the round it would be a flat
    glow, so it is cut until they gather again."""
    w = table.WIND
    hang = smoother((u - w) / 0.3) * (1.0 - smoother((u - (w + 3.0)) / 1.8))
    return LIT * (1.0 - HANG_LIT * hang)


def blur(u):
    """s of motion a streak shows u s into the clip: the loop's at both its ends, so that its
    first and last frames are the loop's own, and a frame's worth round the burst."""
    w = table.WIND
    k = smoother((u - (w - 0.8)) / 0.4) * (1.0 - smoother((u - (w + 2.6)) / 0.8))
    return BLUR + (BLUR_CLIP - BLUR) * k


def moment(frame):
    """Everything frame number `frame` is drawn from: a pure function of the number."""
    if frame < table.LOOP:
        s = frame / table.RATE
        return {'uS': s, 'uS0': s - BLUR, 'uU': -1.0, 'uU0': -1.0, 'uCoals': 1.0, 'uFlare': 0.0, 'uLit': LIT}
    u = clip_time(frame - table.LOOP)
    u0 = u - blur(u)
    return {'uS': flock_time(u) % table.LOOP_S, 'uS0': flock_time(u0) % table.LOOP_S, 'uU': u, 'uU0': u0,
            'uCoals': coals(u), 'uFlare': roar_shape(u - table.WIND), 'uLit': lit(u)}


class Painter:
    """The card, the shaders and the targets; frame(n) gives frame n as a 480-dot picture. Before
    each frame it looks, about once a second, whether the screen saver has started (tools.Lookout):
    with `wait` it waits for it to end (the pictures come out the same), without it raises
    tools.Showing."""

    def __init__(self, wait=True):
        from orchestratorgb.screensaver import gl as G
        from orchestratorgb.screensaver import tools as T
        self.T = T
        self.node = T.take_card('auto', wait)
        try:
            self.ctx = ctx = G.Context(self.node, include_dirs=[str(SHADERS)])
        except Exception:
            T.card_done(self.node)
            raise
        self.lookout = T.Lookout('auto', wait, ctx.finish)
        dirs = [str(SHADERS)]
        self.embers_p = ctx.program(fs='embers.frag', vs='embers.vert', dirs=dirs)
        self.down_p = ctx.program(fs='down.frag', dirs=dirs)
        self.blur_p = ctx.program(fs='blur.frag', dirs=dirs)
        self.chamber_p = ctx.program(fs='chamber.frag', dirs=dirs)
        self.final_p = ctx.program(fs='final.frag', dirs=dirs)
        self.embers = ctx.target(DRAW, DRAW, 'rgba16f')
        self.chamber = ctx.target(DRAW, DRAW, 'rgba16f')
        self.half = [ctx.target(DRAW // 4, DRAW // 4, 'rgba16f') for _ in range(2)]
        self.small = [ctx.target(DRAW // 8, DRAW // 8, 'rgba16f') for _ in range(2)]
        self.out = ctx.target(DRAW, DRAW, 'rgba8')

    def _blur(self, pair, sigma):
        a, b = pair
        ctx = self.ctx
        ctx.draw(self.blur_p, b, {'uFrom': a, 'uStep': (1.0 / a.w, 0.0), 'uSigma': sigma})
        ctx.draw(self.blur_p, a, {'uFrom': b, 'uStep': (0.0, 1.0 / a.h), 'uSigma': sigma})

    def frame(self, n):
        self.lookout.clear()
        ctx = self.ctx
        m = moment(n)
        s = m['uS']
        focus = FOCUS[0] + FOCUS[1] * math.sin(2.0 * math.pi * s / table.LOOP_S)
        ctx.clear(self.embers)
        ctx.draw_instances(self.embers_p, self.embers, EMBERS, vertices=4, shape='strip', blend='add', uniforms={
            'uS': s, 'uS0': m['uS0'], 'uU': m['uU'], 'uU0': m['uU0'], 'uP': table.LOOP_S, 'uWind': table.WIND,
            'uEnd': table.CLIP_S, 'uWidth': WIDTH, 'uFocus': focus, 'uDof': DOF, 'uKnot': KNOT, 'uGain': GAIN})
        # the embers' light, spread: a little for their glow (a quarter size), wide for the
        # smoke they light (an eighth)
        ctx.draw(self.down_p, self.half[0], {'uFrom': self.embers})
        self._blur(self.half, 3.0)
        ctx.draw(self.down_p, self.small[0], {'uFrom': self.half[0]})
        self._blur(self.small, 6.0)
        ctx.draw(self.chamber_p, self.chamber, {'uS': s, 'uP': table.LOOP_S, 'uCoals': m['uCoals'], 'uFlare': m['uFlare'],
                                                'uU': m['uU'], 'uLit': m['uLit'], 'uLight': self.small[0]})
        ctx.draw(self.final_p, self.out, {'uChamber': self.chamber, 'uEmbers': self.embers, 'uBloom': self.half[0],
                                          'uBloomGain': BLOOM})
        ctx.finish()
        data, size = ctx.pixels(self.out)
        picture = Image.frombytes('RGBA', size, data).convert('RGB')
        return picture.resize((SIZE, SIZE), Image.BOX)

    def close(self):
        if self.ctx is not None:
            self.ctx.close()
            self.ctx = None
            self.T.card_done(self.node)


def _encode(picture, quality):
    out = io.BytesIO()
    picture.save(out, 'JPEG', quality=quality)
    return out.getvalue()


def jpeg(picture):
    """A JPEG as the screen takes it: baseline, RGB, 4:2:0, by Pillow, at QUALITY, or at the
    highest quality below it that fits in MOST bytes (never below LEAST). The same picture
    always gives the same bytes."""
    data = _encode(picture, QUALITY)
    if len(data) <= MOST:
        return data
    lo, hi, best = LEAST, QUALITY - 1, None          # the highest that fits: a search, each step one encoding
    while lo <= hi:
        mid = (lo + hi) // 2
        got = _encode(picture, mid)
        if len(got) <= MOST:
            best, lo = got, mid + 1
        else:
            hi = mid - 1
    return best if best is not None else _encode(picture, LEAST)


def save(picture, path):
    """Write the picture as jpeg() makes it, to a path or an open file."""
    data = jpeg(picture)
    if hasattr(path, 'write'):
        path.write(data)
    else:
        Path(path).write_bytes(data)


def write_all(out):
    where = Path(out) / 'ember' / 'cooler_pictures'
    where.mkdir(parents=True, exist_ok=True)
    painter = Painter()
    pictures = []
    try:
        for n in range(table.COUNT):
            pictures.append(painter.frame(n))
            time.sleep(0.01)                    # the desktop draws on this card too
    finally:
        painter.close()                         # the card is let go before the pictures are written
    for n, picture in enumerate(pictures):
        save(picture, where / f'{n:03d}.jpg')
        if n == STILL:
            save(picture, Path(out) / 'ember' / 'cooler_still.jpg')
    for path in where.iterdir():                # a row left from a longer one would not be whole
        if re.fullmatch(r'[0-9]{3}\.jpg', path.name) and int(path.name[:3]) >= table.COUNT:
            path.unlink()
    (where / 'loop.json').write_text(json.dumps({'frames_a_second': table.RATE}) + '\n', encoding='utf-8')
    sizes = [(where / f'{n:03d}.jpg').stat().st_size for n in range(table.COUNT)]
    print(f'{table.COUNT} frames in {where}: {sum(sizes)} bytes, mean {sum(sizes) / len(sizes):.0f}, largest {max(sizes)}, '
          f'{table.RATE} a second: {table.RATE * sum(sizes) / len(sizes):.0f} bytes a second')


def look(frames, out):
    os.makedirs(out, exist_ok=True)
    painter = Painter()
    try:
        for n in frames:
            painter.frame(n).save(os.path.join(out, f'f{n:03d}.png'))
            time.sleep(0.01)
    finally:
        painter.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--out', default=str(REPO / 'orchestratorgb' / 'themes'),
                    help='the folder that holds ember/cooler_pictures/ and ember/cooler_still.jpg (default: the project\'s own)')
    ap.add_argument('--look', default='', help='only these frame numbers, drawn as PNG into --out')
    args = ap.parse_args()
    if args.look:
        look([int(v) for v in args.look.split(',')], args.out)
    else:
        write_all(args.out)


if __name__ == '__main__':
    main()

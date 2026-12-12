#!/usr/bin/env python3
"""Draw the cooler's screen for beads: every picture in orchestratorgb/themes/beads/cooler_pictures/.

    python3 tools/cooler_screen_beads.py                      # into orchestratorgb/themes/beads/
    python3 tools/cooler_screen_beads.py --out DIR            # into DIR/beads/cooler_pictures/ and DIR/beads/cooler_still.jpg
    python3 tools/cooler_screen_beads.py --out DIR --only 0-53,96-120    # some pictures only (to look at)

What the pictures are and when each shows is orchestratorgb/themes/beads/cooler_screen.py (its top comment is
the idea; its CLIPS the table this draws from). This turns each picture's moment into the
settings of one shader, cooler_screen_beads/film.frag, and draws it off-screen on the monitor's
own card with the screen saver's GL code (orchestratorgb/screensaver/gl.py): a soap film in the
cooler's ring, its bands and swirls, a drop's colour coming in, the bead, the heavy drop's
dimming and the shock. Each picture is drawn with 9 samples a dot and kept as a JPEG the
screen takes (baseline, 4:2:0, quality QUALITY), with loop.json and a still (cooler_still.jpg).

The card: the one orchestratorgb.screensaver.tools.take_card('auto', wait=True) gives (the monitor's
card; while the screen saver shows, this waits), its turn held only while a picture is
drawn, the screen saver looked at again before every picture once the turn is ours, a short
rest between pictures, each picture far under a second. Drawn again on this PC the pictures
come out the same, dot for dot.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from orchestratorgb.themes.beads import look as rb, cooler_screen as rs  # noqa: E402

SIZE = 480
QUALITY = 80                            # the bands are detail; 80 keeps a second of the busiest drop under 380 kB (85 did not)
SHADERS = Path(__file__).with_name('cooler_screen_beads')
STILL = ('base', 76.5)                  # the still: the film alone, at this tick of its loop
TEAL, PINK = 0.06, 1.0                  # the two beads' places in the fade (beads.look.TEAL, beads.look.PINK)
SWEEP = 0.9                             # s the shock's front takes across the screen (film.frag's SWEEP)
CREEP = 0.42                            # how far the heavy drop's film dims from the top before its last rush into the bead
DIM_FROM = 54                           # the heavy drop's film begins to dim as the lights begin to hush (6.2 s before it lands)
HOLD_FROM = 54                          # ... and the film holds its breath from then: its swirls slow almost to a stop,
HOLD_T = 0.8                            # within about this many seconds,
CRAWL = 0.12                            # keeping this share of their pace, until the shock draws a fresh film
DIM = 0.42                              # how bright the dimmed film stays: never black (a look dims, it never blacks out)
HEAVY_BIG = 1.3                         # how much bigger the heavy drop's colour comes in than a drop's

# The film's look: its bands (how many from top to bottom, how far each swings along the fade,
# how much brighter and darker its fringes are), how much thicker a drop's liquid lies in it
# (the bands ring round it), the soft box it mirrors, how strongly its swirls wind up (each of
# its three sets of vortices, big to small: the small ones draw thin threads, which cost bytes
# and read as hairlines), and how far each dot's samples spread.
LOOK = dict(uBandN=3.0, uBandA=0.26, uBandB=0.12, uThick=0.35, uGloss=0.04, uSwirl=0.8, uSets=(1.0, 0.5, 0.3), uFoot=2.6)
DEFAULTS = dict(uTau=0.0, uTauFresh=0.0, uAge=-1.0, uDropC=TEAL, uBig=1.0, uSide=1.0, uKeep=0.0, uBeadGrow=0.0, uBeadSlide=0.0,
                uBeadR=0.19, uBeadC=TEAL, uBeadGlow=0.0, uQuiver=0.0, uQuivT=0.0, uDrain=0.0, uDim=DIM, uFade=0.0,
                uHush=1.0, uShockY=-2.0, uShockT=0.0, uShockC=TEAL, **LOOK)

# the heavy drop, in ticks of its block (beads.cooler_screen): when it strikes, hangs, lets go
HEAVY_SPLASH = rs.LAND - rs.HEAVY_STRIKE * rs.RATE              # 44.85
HANG_FROM, HANG_TO = (rs.LAND - s * rs.RATE for s in rs.HEAVY_HANG)     # 58.8, 142.8
_REF = rb.heavy_slot(1000) * rb.SLOT + rb.LAND_MAIN             # a heavy drop's landing, to read the lights' hush from


def smooth(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def hush(b):
    """How bright the lights stand at tick b of a heavy drop's block (beads.look.hush)."""
    return rb.hush(_REF + (b - rs.LAND) / rs.RATE)


def drop(a, place, big=1.0):
    """A drop's settings `a` s after it struck the top of the cooler (negative: still falling)."""
    u = dict(uAge=a if a >= -0.30 else -1.0, uDropC=place, uBig=big, uBeadC=place,
             uSide=-1.0 if place == TEAL else 1.0, uKeep=1.0 - smooth(1.5, 3.05, a))
    grown = rs.STRIKE - rb.FALL_T - rb.FORM_T       # 0.93: the rivulets have reached the bottom, the bead begins
    letgo = rs.STRIKE - rb.FALL_T                   # 2.03: it lets go
    if grown <= a < rs.STRIKE + 0.05:
        g = min(1.0, (a - grown) / rb.FORM_T)
        u.update(uBeadGrow=g, uBeadR=0.19, uBeadGlow=0.35 * g, uBeadSlide=10.0 * max(0.0, a - letgo) ** 2)
    return u


def held(b):
    """The film's own clock (in ticks of its loop, from the block's start) at tick b of a heavy
    drop's block, or of a `hush` clip's (drawn for a heavy slot the main path would rest on,
    which it does not, so nothing plays them: themes/beads/cooler_screen.py): the loop's until HOLD_FROM,
    then slowing almost to a stop (the machine holding its breath). Both hold it alike, so the
    film the shock finds is the same for both (the tails are shared)."""
    if b <= HOLD_FROM:
        return b
    x = (b - HOLD_FROM) / rs.RATE
    return HOLD_FROM + rs.RATE * ((1.0 - CRAWL) * HOLD_T * (1.0 - math.exp(-x / HOLD_T)) + CRAWL * x)


def drained(b):
    """How far a heavy drop's film has dimmed from the top at tick b of its block: from DIM_FROM,
    as the lights begin to hush, the dimming creeps in from the top (to CREEP by RUSH), then the
    rest rushes down into the bead, all of it dimmed as the bead lets go."""
    if b <= DIM_FROM:
        return 0.0
    if b < rs.RUSH:
        return CREEP * ((b - DIM_FROM) / (rs.RUSH - DIM_FROM)) ** 1.2
    x = min(1.0, (b - rs.RUSH) / (HANG_TO - rs.RUSH))
    return CREEP + (1.0 - CREEP) * x ** 1.3


def settings(frame):
    """The shader's settings for one picture."""
    name, tick, film_tick = rs.moment(frame)
    u = dict(DEFAULTS, uTau=film_tick / rs.RATE, uTauFresh=film_tick / rs.RATE)
    if name.startswith(('heavy', 'hush', 'tail')):
        u['uTau'] = ((rs.PHASE[name] + held(tick)) % rs.BASE_TICKS) / rs.RATE
    colour = TEAL if name.endswith('teal') else PINK
    if name in ('teal', 'pink'):
        u.update(drop((tick - rs.SPLASH) / rs.RATE, colour))
    elif name.startswith('heavy'):
        a = (tick - HEAVY_SPLASH) / rs.RATE
        u.update(drop(a, colour, HEAVY_BIG))
        # its colour soaks away sooner than a drop's, while the pictures still come 15 a second
        u.update(uBeadGrow=0.0, uBeadSlide=0.0, uKeep=1.0 - smooth(1.4, 2.4, a))
        # the film dims and holds still; its own colours stay its own (the bead's light is the bead's), so
        # the dimmed film at the landing is the one a `hush` clip leaves (the tails are shared)
        u.update(uDrain=drained(tick), uHush=hush(tick))
        if tick >= HANG_FROM:
            g = min(1.0, (tick - HANG_FROM) / (HANG_TO - HANG_FROM))
            falling = min(1.0, max(0.0, tick - HANG_TO) / (rs.LAND - HANG_TO))     # its light goes with it as it falls
            u.update(uBeadGrow=g, uBeadR=0.30, uBeadC=colour, uBeadGlow=(0.3 + 0.7 * u['uDrain']) * (1.0 - falling),
                     uQuiver=0.033 * smooth(HANG_TO - 21.0, HANG_TO - 3.0, tick) * (1.0 - smooth(HANG_TO - 1.5, HANG_TO, tick)),
                     uQuivT=rb.HEAVY_HZ * (tick - HANG_TO) / rs.RATE,
                     uBeadSlide=10.0 * (max(0.0, tick - HANG_TO) / rs.RATE) ** 2)
    elif name.startswith('hush'):
        # nothing gathers: the whole film dims at once, as the lights hush, to the dimmed film the shock finds
        u.update(uFade=(1.0 - hush(tick)) / rb.HEAVY_HUSH, uHush=hush(tick))
    elif name.startswith('tail'):
        s = (tick - rs.LAND) / rs.RATE
        u.update(uDrain=1.0, uHush=hush(tick), uShockY=-1.25 + 2.55 / SWEEP * s, uShockT=s, uShockC=colour)
    return u


class Painter:
    """The shader on the monitor's card: one picture at a time."""

    def __init__(self):
        from orchestratorgb.screensaver import gl as G
        from orchestratorgb.screensaver import tools as T
        self.T = T
        self.node = T.take_card('auto', wait=True)
        try:
            self.ctx = G.Context(self.node, include_dirs=[str(SHADERS)])
            self.program = self.ctx.program(fs='film.frag', dirs=[str(SHADERS)])
            self.target = self.ctx.target(SIZE, SIZE, 'rgba32f')
        finally:
            self.T.card_done(self.node)

    def paint(self, u):
        from PIL import Image
        self.T.card_turn(self.node)
        try:
            self.T.card_for('auto', wait=True)          # looked at once the turn is ours: it can be a long wait
            self.ctx.draw(self.program, self.target, dict(u, uRes=(float(SIZE), float(SIZE))))
            self.ctx.finish()
            data, size = self.ctx.pixels(self.target)
        finally:
            self.T.card_done(self.node)
        return Image.frombytes('RGBA', size, data).convert('RGB')

    def close(self):
        self.ctx.close()


def chosen(text):
    """'0-53,96-120' -> the picture numbers named."""
    out = set()
    for part in filter(None, text.split(',')):
        a, _, b = part.partition('-')
        out.update(range(int(a), int(b or a) + 1))
    return sorted(n for n in out if 0 <= n < rs.COUNT)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--out', default=str(ROOT / 'orchestratorgb' / 'themes'),
                    help='the folder that gets beads/cooler_pictures/ and beads/cooler_still.jpg (default: orchestratorgb/themes)')
    ap.add_argument('--only', default='', help='draw only these pictures, e.g. 0-53,96-120 (no loop.json, no still)')
    ap.add_argument('--rest', type=float, default=0.02, help='seconds between two pictures, for the desktop on the same card')
    args = ap.parse_args(argv)
    out = Path(args.out)
    folder = out / 'beads' / 'cooler_pictures'
    folder.mkdir(parents=True, exist_ok=True)
    frames = chosen(args.only) if args.only else list(range(rs.COUNT))
    painter = Painter()
    started = time.perf_counter()
    try:
        if not args.only:
            for old in folder.glob('[0-9][0-9][0-9].jpg'):
                if int(old.stem) >= rs.COUNT:
                    old.unlink()
        for n in frames:
            painter.paint(settings(n)).save(folder / f'{n:03d}.jpg', 'JPEG', quality=QUALITY)
            if args.rest:
                time.sleep(args.rest)
        if not args.only:
            (folder / 'loop.json').write_text(json.dumps({'frames_a_second': rs.RATE}) + '\n', encoding='utf-8')
            painter.paint(dict(DEFAULTS, uTau=STILL[1] / rs.RATE)).save(out / 'beads' / 'cooler_still.jpg', 'JPEG', quality=QUALITY)
    finally:
        painter.close()
    total = sum((folder / f'{n:03d}.jpg').stat().st_size for n in frames)
    print(f'{len(frames)} pictures in {folder} ({total / max(1, len(frames)) / 1000:.1f} kB each on average) '
          f'in {time.perf_counter() - started:.1f} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())

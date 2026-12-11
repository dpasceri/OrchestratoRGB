"""The keyboard's own picture in each theme (orchestratorgb/themes/kb_looks.py, through each theme's
render_kb), judged on what the keyboard is sent (engine.pack_colors(frame.kb, 1.0)): every light
lit every frame, none ever dark, and no other slot.

A scene is seeded as tools/regress.py seeds one (random.seed(12345), its own streams by the
order they are made in) and stepped as engine.run steps it: frame.clear(), render, then
render_kb. The first minute of each theme, at the paced rate and at the unpaced one, is drawn
once. The other names here are helpers a PC's own tests import."""
import math
import random
import sys
import threading
import unittest
from itertools import chain
from operator import itemgetter, sub
from unittest.mock import patch

from orchestratorgb.themes import anims, kb_looks
from orchestratorgb.devices import galleon
from orchestratorgb.engine.engine import FPS as UNPACED, PACED_FPS as FPS, Frame, pack_colors

DT = 1 / FPS
SEED = 12345                        # tools/regress.py's
THEMES = ('ember', 'beads', 'firefly')
KEYS = tuple(slot for slot, _, _ in kb_looks.KEYS)          # the 87 keys
BAR = galleon.BAR_SLOTS                                     # the bar's 7 blocks, left to right
LIGHTS = KEYS + BAR
EMPTY = tuple(slot for slot in range(galleon.LED_COUNT) if slot not in LIGHTS)
WHERE = {slot: (x, y) for slot, x, y in kb_looks.KEYS}      # key widths, as kb_looks has them
NAME = {slot: name for name, slot in galleon.KEY_INDEX.items()}
NAME.update({slot: f'bar block {i + 1} of 7' for i, slot in enumerate(BAR)})
ZERO_KB = [(0.0, 0.0, 0.0)] * galleon.LED_COUNT
RANDOM_INIT = random.Random.__init__

# The largest change of one light's channel from one frame to the next over
# the first minute, as measured, with a little headroom. Paced, 95 fps: ember
# 28 (a spark coming up), beads 68 (a teal bead reaching the pink front row),
# firefly 53 (a flash rising). At the unpaced 36 fps the same moves take fewer
# frames: 71, 171 and 121. Firefly's and beads' are a little higher than that,
# as a firefly sits on a key instead of anywhere in its patch, the gaps
# between the blocks of keys included, so its key takes the whole flash; a
# drop anywhere over the space bar lights the space bar.
JUMP = {'ember': 32, 'beads': 76, 'firefly': 60}
JUMP_UNPACED = {'ember': 80, 'beads': 190, 'firefly': 136}
# The dimmest any light gets (its brightest channel), so a legend can be read.
# ember 50: the ember palette's darkest, (50, 0, 0), where the banked back row
# sits when the glow and its lump are low (it is never darker by its make).
# beads 98 measured: the fade at its breath's lowest. firefly 16 measured in
# the first minute; 12 at the two ends of the tree line (Esc, Pause) in the
# shadow of the densest cloud the scene makes.
FLOOR = {'ember': 50, 'beads': 90, 'firefly': 10}
# A look's work in a frame, counted, not timed (work()), the median of every
# thirtieth frame of the first minute: about twice what was counted (ember
# 14,039, beads 10,607, firefly 22,173 steps; Python 3.12 counts within 3 % of
# that), so a look that comes to do twice its work fails.
# A count is the same on every run, however busy the cores and under a tracer
# such as coverage, so it needs no room for noise. A time does not hold: the
# median call (ember 102-110 us, beads 62-72 us, firefly 125-134 us beside the
# live app) took some 60 % longer on a shared core and four to five times as
# long under a line tracer, past a bound of three times.
WORK = {'ember': 28_000, 'beads': 21_000, 'firefly': 44_000}


class Seeded(random.Random):
    """tools/regress.py's: a random.Random() made without a seed is seeded by
    the order it was made in, so a scene's own streams repeat from run to run."""
    n = 0

    def __init__(self, x=None):
        if x is None:
            Seeded.n += 1
            x = 7919 * Seeded.n
        super().__init__(x)


class Stepper:
    """A theme seeded as tools/regress.py seeds one, stepped as engine.run
    steps it. While it draws, the module's random stream is the scene's own,
    so two can step side by side and the test's stream is left alone."""

    def __init__(self, name, fps=FPS):
        saved = random.getstate()
        random.seed(SEED)
        Seeded.n = 0
        with patch.object(random, 'Random', Seeded):
            self.scene = anims.SCENES[name]()
        self.random = random.getstate()
        random.setstate(saved)
        self.frame, self.dt, self.k = Frame(), 1 / fps, 0

    def step(self, kb=True):
        """Draws the next frame (render_kb too unless kb is False) and returns
        its t."""
        t, frame = self.k * self.dt, self.frame
        saved = random.getstate()
        random.setstate(self.random)
        try:
            frame.clear()
            self.scene.render(frame, t, self.dt)
            if kb:
                self.scene.render_kb(frame, t, self.dt)
        finally:
            self.random = random.getstate()
            random.setstate(saved)
        self.k += 1
        return t


def work(call, *args):
    """The work call(*args) does, counted: the steps of Python it runs on this
    thread, in itself and in everything it calls (the instructions
    sys.monitoring reports). What a function written in C does inside, math.exp
    say, is not counted, only the steps that call it. A count, not a time: no
    load on the cores moves it, and nothing a tracer such as coverage runs as
    it watches is counted (the same count, frame for frame, under a line
    tracer). None on a Python before 3.12, which has no
    sys.monitoring: the call is made, uncounted."""
    mon = getattr(sys, 'monitoring', None)
    if mon is None:
        call(*args)
        return None
    me, get_ident, count = threading.get_ident(), threading.get_ident, 0

    def tick(code, offset):
        nonlocal count
        if get_ident() == me:           # it sees every thread: another's steps are not this call's
            count += 1
    tool = 3 if mon.get_tool(3) is None else 4      # 3 and 4 belong to no kind of tool (1 is coverage's)
    mon.use_tool_id(tool, 'test_kb_looks')
    try:
        mon.register_callback(tool, mon.events.INSTRUCTION, tick)
        mon.set_events(tool, mon.events.INSTRUCTION)
        call(*args)
    finally:
        mon.set_events(tool, mon.events.NO_EVENTS)
        mon.register_callback(tool, mon.events.INSTRUCTION, None)
        mon.free_tool_id(tool)
    return count


def picture(scene, t, dt=DT):
    """What the keyboard is sent for the look alone at t."""
    frame = Frame()
    scene.render_kb(frame, t, dt)
    return pack_colors(frame.kb, 1.0)


def rgb(sent, slot):
    return tuple(sent[3 * slot:3 * slot + 3])


def at(t):
    return f't = {t:.3f} s'


class Run:
    """A theme's first `seconds` at `fps`, as the keyboard is sent it, drawn
    once for every test that reads it (measured()). check: every tenth frame,
    draw the look twice more, into a cleared keyboard and over its own
    picture, watching the module's random stream and every random.Random
    made; and every thirtieth, once more into a cleared keyboard, its work
    counted (work). keep: hold every frame's bytes (sent)."""

    def __init__(self, name, fps, seconds=60.0, check=False, keep=False):
        stepper = Stepper(name, fps)
        scene, frame, dt = stepper.scene, stepper.frame, stepper.dt
        offsets = [3 * slot + c for slot in LIGHTS for c in range(3)]
        pick = itemgetter(*offsets)
        reds, greens, blues = (itemgetter(*[3 * slot + c for slot in LIGHTS]) for c in range(3))
        empty = itemgetter(*[3 * slot + c for slot in EMPTY for c in range(3)])
        lights = itemgetter(*LIGHTS)
        self.fps, self.sent, self.work = fps, [], []
        self.jump = (0, None, None)         # (how much, t, slot)
        self.floor = (256, None, None)      # (the dimmest light's brightest channel, t, slot)
        self.low, self.high = math.inf, -math.inf
        self.nan = self.stray = self.repaint = self.touched = None   # t first seen
        self.made = []                      # random.Random streams a look made
        spare = Frame()

        def counting(rng, *args, **kw):
            self.made.append(type(rng).__name__)
            RANDOM_INIT(rng, *args, **kw)
        prev = None
        for k in range(round(seconds * fps)):
            t = stepper.step()
            floats = list(chain.from_iterable(lights(frame.kb)))
            if self.nan is None and not math.isfinite(sum(floats)):
                self.nan = t
            self.low, self.high = min(self.low, *floats), max(self.high, *floats)
            sent = pack_colors(frame.kb, 1.0)
            if keep:
                self.sent.append(sent)
            cur = pick(sent)
            if prev is not None:
                big = max(map(abs, map(sub, cur, prev)))
                if big > self.jump[0]:
                    i = next(i for i, (a, b) in enumerate(zip(cur, prev)) if abs(a - b) == big)
                    self.jump = (big, t, LIGHTS[i // 3])
            dim = min(map(max, reds(sent), greens(sent), blues(sent)))
            if dim < self.floor[0]:
                self.floor = (dim, t, min(LIGHTS, key=lambda s: max(rgb(sent, s))))
            if self.stray is None and any(empty(sent)):
                self.stray = t
            prev = cur
            if check and k % 10 == 0:
                first = frame.kb[:]
                spare.kb[:] = ZERO_KB
                before = random.getstate()
                with patch.object(random.Random, '__init__', counting):
                    scene.render_kb(spare, t, dt)       # again, into a cleared keyboard
                    scene.render_kb(frame, t, dt)       # and again over its own picture
                if self.touched is None and random.getstate() != before:
                    self.touched = t
                if self.repaint is None and not spare.kb == frame.kb == first:
                    self.repaint = t
            if check and k % 30 == 0:
                spare.kb[:] = ZERO_KB
                self.work.append(work(scene.render_kb, spare, t, dt))


_RUNS = {}


def measured(name, fps=FPS):
    """The first minute of a theme at fps (95: with the extra checks, the
    look's work counted and every frame's bytes kept), drawn once."""
    if (name, fps) not in _RUNS:
        _RUNS[name, fps] = Run(name, fps, check=fps == FPS, keep=fps == FPS)
    return _RUNS[name, fps]


class LookTests(unittest.TestCase):
    """What every look keeps, on its theme's first minute."""

    def test_every_light_is_lit_every_frame_and_no_other_slot(self):
        """All 94 lights (87 keys and the bar's 7 blocks) are painted every
        frame and none is ever dark: its brightest channel stays at FLOOR or
        above. The 52 slots with no light behind them stay 0."""
        self.assertEqual((len(KEYS), len(BAR), len(EMPTY)), (87, 7, 52))
        for name in THEMES:
            for fps in (FPS, UNPACED):
                with self.subTest(name, fps=fps):
                    run = measured(name, fps)
                    dim, t, slot = run.floor
                    self.assertGreaterEqual(dim, FLOOR[name], f'{NAME[slot]} at {at(t)}')
                    self.assertIsNone(run.stray, 'a slot with no light was sent light')


if __name__ == '__main__':
    unittest.main()

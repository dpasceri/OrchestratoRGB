"""The keyboard's own picture in each theme (ledlab/kb_looks.py, through each
theme's render_kb). What the looks promise, judged on what the keyboard is
sent (engine.pack_colors(frame.kb, 1.0)): every light lit every frame and no
other slot, nothing out of range, nothing that pops, a picture that is the
time and the scene alone, and each theme's own moments: ember's sparks and
coals, beads' drops on the desk's drip clock, firefly's flashes, cloud and
shooting star.

A scene is seeded as tools/regress.py seeds one (random.seed(12345), its own
streams by the order they are made in) and stepped as engine.run steps it:
frame.clear(), render, then render_kb. The first minute of each theme, at the
paced rate and at the unpaced one, is drawn once and read by every test that
needs it. Tests of one moment plant it in a scene set up by its first frame
and draw the look alone, which reads nothing else the scene's render moves."""
import colorsys
import math
import random
import statistics
import sys
import threading
import unittest
from itertools import chain
from operator import itemgetter, sub
from unittest.mock import patch

from ledlab import anims, galleon, kb_looks
from ledlab.anims import EMBER_PALETTE
from ledlab.beads2 import Beads2
from ledlab.ember2 import Ember2
from ledlab.engine import FPS as UNPACED, PACED_FPS as FPS, Frame, desk_hooks, pack_colors
from ledlab.firefly2 import Firefly2
from ledlab.linkmap import palette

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
# shadow of the densest cloud the scene makes, which FireflyTests puts over it.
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

    def test_each_theme_paints_the_keyboard_with_its_own_look(self):
        for name, cls, look in (('ember', Ember2, kb_looks.ember), ('beads', Beads2, kb_looks.beads),
                                ('firefly', Firefly2, kb_looks.firefly)):
            with self.subTest(name):
                self.assertIs(anims.SCENES[name], cls)
                self.assertIn('render_kb', vars(cls))
                stepper = Stepper(name)
                stepper.step()
                scene = stepper.scene
                self.assertEqual(desk_hooks(scene)['kb'], scene.render_kb)
                for t in (0.0, 1.3, 7.7):       # render_kb is the look in kb_looks, nothing else
                    mine, its = Frame(), Frame()
                    scene.render_kb(mine, t, DT)
                    look(scene, its, t, DT)
                    self.assertEqual(mine.kb, its.kb, t)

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

    def test_what_is_sent_is_in_range_and_never_nan(self):
        """The bytes cannot leave 0..255, so this is on what is handed to
        pack_colors: a NaN there would be sent as a dark 0 without a word, and
        a channel past 255 would make the engine's limit dim the other two.
        Laying 255 over 255 can come out a few 1e-14 over, which is allowed."""
        for name in THEMES:
            for fps in (FPS, UNPACED):
                with self.subTest(name, fps=fps):
                    run = measured(name, fps)
                    self.assertIsNone(run.nan, 'a NaN or an infinity')
                    self.assertGreaterEqual(run.low, 0.0)
                    self.assertLessEqual(run.high, 255.0 + 1e-9)

    def test_nothing_pops(self):
        """The largest one-frame change of any light's channel at the paced
        95 fps over the first minute stays within JUMP."""
        for name in THEMES:
            with self.subTest(name):
                big, t, slot = measured(name).jump
                self.assertLessEqual(big, JUMP[name], f'{NAME[slot]} at {at(t)}')

    def test_nothing_pops_at_the_unpaced_rate(self):
        """The same at 36 fps (an unpaced hub service): the same moves in
        fewer frames, so the bound is wider."""
        for name in THEMES:
            with self.subTest(name):
                big, t, slot = measured(name, UNPACED).jump
                self.assertLessEqual(big, JUMP_UNPACED[name], f'{NAME[slot]} at {at(t)}')

    def test_a_look_is_the_same_picture_however_often_it_is_drawn(self):
        """A look is the time handed in and the scene's own state: drawn again
        in the same frame, into a cleared keyboard or over its own picture,
        it is the same picture (the engine draws it only when something reads
        the keyboard, and again for the scene a switch leaves)."""
        for name in THEMES:
            with self.subTest(name):
                self.assertIsNone(measured(name).repaint)

    def test_a_look_draws_on_no_random_stream(self):
        """Drawing a look leaves the module's random stream as it was and
        makes no random.Random of its own."""
        for name in THEMES:
            with self.subTest(name):
                run = measured(name)
                self.assertIsNone(run.touched)
                self.assertEqual(run.made, [])

    def test_drawing_the_keyboard_never_changes_the_fans(self):
        """Two scenes seeded alike, side by side: one draws its keyboard every
        frame, the other never does. Their fans are the same, float for float."""
        for name in THEMES:
            with self.subTest(name):
                drawn, not_drawn = Stepper(name), Stepper(name)
                for _ in range(400):
                    t = drawn.step()
                    not_drawn.step(kb=False)
                    self.assertEqual(drawn.frame.buf, not_drawn.frame.buf, at(t))

    def test_each_look_stays_cheap(self):
        """The keyboard is drawn in the engine's frame, beside the fans: a
        look's work in a frame, counted (work), stays within WORK at the
        median of every thirtieth frame of the first minute. A frame paints
        94 lights, so a count that is not past that saw nothing."""
        for name in THEMES:
            with self.subTest(name):
                counts = measured(name).work
                self.assertFalse(None in counts, 'counting needs sys.monitoring, Python 3.12 or later')
                self.assertGreater(min(counts), len(LIGHTS), 'the count does not see the look')
                median = statistics.median(counts)
                self.assertLessEqual(median, WORK[name], f'{median:,.0f} steps')


class EmberTests(unittest.TestCase):
    """The coals raked out across the desk."""
    # kb_looks.ember: pop lane L's turn n starts at t = (n - 0.37 L) * EMBER_POPS[L]
    LANE_PHASE = 0.37
    GOLD = rgb(pack_colors([EMBER_PALETTE(1.0)], 1.0), 0)       # (255, 180, 36)

    def test_a_spark_is_not_cut_short_when_its_lane_turns(self):
        """A pop's spark, and above all its catch on the log where it lands,
        last longer than the pop's turn on its lane, so the look draws the
        turn before as well (EMBER_SPAN). At every turn of the three spark
        lanes over ten minutes (625 of them), nothing steps as the turn
        changes: the largest one-frame change of any light there is at most 8
        over the largest in the four frames either side (it is 4 at most), and
        none passes JUMP. With the turn before left out, 57 of these turns
        step, by up to 65 (tried on a copy)."""
        stepper = Stepper('ember')
        stepper.step()                      # the scene as its first frame sets it up
        turns = 0
        for lane in range(kb_looks.EMBER_SPARK_FROM):
            period = kb_looks.EMBER_POPS[lane]
            for n in range(1, int(600.0 / period)):
                k = math.ceil((n - self.LANE_PHASE * lane) * period * FPS)     # the turn's first frame, or the next
                sent = [picture(stepper.scene, j * DT) for j in range(k - 5, k + 6)]
                steps = [max(map(abs, map(sub, b, a))) for a, b in zip(sent, sent[1:])]
                where = f'lane {lane} turn {n}, {at(k * DT)}: {steps}'
                self.assertLessEqual(max(steps[4:6]), max(steps[:4] + steps[6:]) + 8, where)
                self.assertLessEqual(max(steps), JUMP['ember'], where)
                turns += 1
        self.assertGreater(turns, 500)

    def test_no_coal_shows_hotter_than_gold_but_under_a_spark(self):
        """Gold is the top of the ember palette, EMBER_PALETTE(1.0), sent as
        (255, 180, 36); past it spark_color runs on toward WHITE_HOT, greener
        and bluer. A coal and the log are held to gold (a roar lifts a coal
        only to ROAR_CAP), so only a spark may show past it. Over the first
        20 s, through the roar the fire catches with: every key greener or
        bluer than gold lies where a spark drawn that frame reaches
        (kb_looks.spot recorded as the look calls it: (dx / wide)^2 +
        (dy / tall)^2 < 9.2, where its light is over 1 %), and no block of the
        bar ever is (sparks do not paint it). Keys do go past gold under the
        sparks (about a thousand key-frames), so the check has something to
        find."""
        _, green, blue = self.GOLD
        spot, drawn = kb_looks.spot, []

        def recording(kb, x0, y0, colour, gain=1.0, wide=0.75, tall=0.75, blend=kb_looks.lay):
            drawn.append((x0, y0, wide, tall))
            spot(kb, x0, y0, colour, gain, wide, tall, blend)
        stepper, past = Stepper('ember'), 0
        with patch.object(kb_looks, 'spot', recording):
            for _ in range(20 * FPS):
                drawn.clear()
                t = stepper.step()
                sent = pack_colors(stepper.frame.kb, 1.0)
                for slot in BAR:
                    _, g, b = rgb(sent, slot)
                    self.assertFalse(g > green or b > blue, f'{NAME[slot]} {rgb(sent, slot)} at {at(t)}')
                for slot in KEYS:
                    _, g, b = rgb(sent, slot)
                    if g > green or b > blue:
                        past += 1
                        x, y = WHERE[slot]
                        self.assertTrue(any(((x - sx) / w) ** 2 + ((y - sy) / h) ** 2 < 9.2
                                            for sx, sy, w, h in drawn),
                                        f'{NAME[slot]} {rgb(sent, slot)} at {at(t)}, no spark near')
        self.assertGreater(past, 200)


class BeadsTests(unittest.TestCase):
    """Drops gather on the bar and fall."""

    @staticmethod
    def moved(before, after, bead, places):
        """[(how much nearer to bead each place came, its x, its slot)]: RGB
        distance on what is sent, for (slot, x) places."""
        return [(math.dist(rgb(before, s), bead) - math.dist(rgb(after, s), bead), x, s) for s, x in places]

    def test_the_drops_keep_the_desks_drip_clock(self):
        """On the desk's drip clock (scene.MOUSE_DRIP, BEADS_LAGS behind the
        mouse's bead) each slot's bead, in that slot's colour
        (scene.MOUSE_BEADS[n % 2]), gathers on the bar, runs down the keys and
        lands on the front row below where it gathered, each drop somewhere
        new. Over the first minute (32 drops), on what is sent:
        - by nine tenths of its swell the bar block that came nearest its
          colour came at least 50 nearer and is nearer it than the other bead;
        - as it passes the Tab row (BEADS_GRAVITY's curve) the Tab key that
          came nearest it since it let go came over 100 nearer, within a bar
          block's width (the most the bar can tell) of where it gathered, the
          bar's lights weighted by how far each came;
        - by the end of its splash the front row's light that came nearest it
          came at least 50 nearer, its cap within a block's width too (a long
          key is one light for all of its cap: the space bar's is in its
          middle, and a drop anywhere over the space bar lights it);
        - and the next drop passes the Tab row on another key."""
        run, beads = measured('beads'), Beads2
        sent = lambda t: run.sent[round(t * FPS)]
        (_, tab_x, tab_slots), = [row for row in kb_looks.ROWS if row[0] == galleon.KEY_POS['Tab'][1]]
        front_y, front_x, front_slots = kb_looks.ROWS[-1]
        p_tab = ((galleon.KEY_POS['Tab'][1] - kb_looks.BAR_Y) / (front_y - kb_looks.BAR_Y)) ** (
            1.0 / kb_looks.BEADS_GRAVITY)
        drops = sorted((lag + n * beads.MOUSE_DRIP, n) for lag in kb_looks.BEADS_LAGS for n in range(16))
        self.assertEqual(len(drops), 32)
        passed = []
        for start, n in drops:
            bead, other = beads.MOUSE_BEADS[n % 2], beads.MOUSE_BEADS[(n + 1) % 2]
            where = f'the drop at {start:.1f} s'
            swollen = sent(start + 0.9 * beads.FORM_T)
            bar = self.moved(sent(start + 0.02), swollen, bead, kb_looks.BAR)
            most, _, slot = max(bar)
            self.assertGreaterEqual(most, 50, where)
            self.assertLess(math.dist(rgb(swollen, slot), bead), math.dist(rgb(swollen, slot), other), where)
            gathered = sum(m * x for m, x, _ in bar if m > 0) / sum(m for m, _, _ in bar if m > 0)
            let_go = sent(start + beads.FORM_T)
            passing = sent(start + beads.FORM_T + p_tab * kb_looks.BEADS_FALL)
            most, x, key = max(self.moved(let_go, passing, bead, zip(tab_slots, tab_x)))
            self.assertGreater(most, 100, where)
            self.assertLess(abs(x - gathered), kb_looks.BAR_PITCH, where)
            passed.append(key)
            landed = sent(start + beads.FORM_T + kb_looks.BEADS_FALL + beads.SPLASH_T)
            most, x, light = max(self.moved(let_go, landed, bead, zip(front_slots, front_x)))
            self.assertGreaterEqual(most, 50, where)
            # to the key's cap, not its one light: a drop anywhere over the space bar lights the space bar
            self.assertLess(max(0.0, abs(x - gathered) - kb_looks._WIDE[light]), kb_looks.BAR_PITCH, where)
        for (start, _), a, b in zip(drops[1:], passed, passed[1:]):
            self.assertNotEqual(a, b, f'the drop at {start:.1f} s ran down {NAME[b]} as the one before did')

    def test_a_drop_goes_from_one_moment_to_the_next_without_a_step(self):
        """A drop's moments hand on to each other: its swell on the bar to its
        fall as it lets go, its splash to the soak and the rivulets. Nothing
        switches on or off there, as the theme's own mouse and stand keep it
        (anims.Beads, POLISH): over the first minute, the largest one-frame
        change of any light where a drop lets go, and where its splash turns
        into its run, is at most 8 over the largest in the four frames either
        side of it."""
        run, beads = measured('beads'), Beads2
        moments = (('lets go', beads.FORM_T), ('runs off', beads.FORM_T + kb_looks.BEADS_FALL + beads.SPLASH_T))
        for start in sorted(lag + n * beads.MOUSE_DRIP for lag in kb_looks.BEADS_LAGS for n in range(16)):
            for what, moment in moments:
                k = math.ceil((start + moment) * FPS)      # the moment's first frame, or the one after it
                steps = [max(map(abs, map(sub, run.sent[j], run.sent[j - 1]))) for j in range(k - 4, k + 6)]
                self.assertLessEqual(max(steps[4:6]), max(steps[:4] + steps[6:]) + 8,
                                     f'the drop at {start:.1f} s {what}, {at(k / FPS)}: {steps}')

    def test_a_bead_comes_in_round_the_fades_side_of_the_wheel(self):
        """A bead's colour comes over a key round the colour wheel (tint), so a
        teal bead on the pink front row passes through blue, not grey. Every
        colour of the fade lies on one side of the wheel, from palette(0.0)
        (hue 146.7 degrees) up through blue and violet to palette(1.0) (327.6),
        and a bead must come in on that side: the other way round runs through
        green, yellow and red, which the theme never shows. tint goes the
        shorter way, so a key whose own colour sits opposite the bead's would
        also flip from one side to the other between two frames. The pink bead
        is nearly opposite the top of the fade (180.9 degrees), where the pour
        now and then takes the F row. Over the first five minutes, every ninth
        frame (the look reads nothing but t and the theme's drip clock): no
        light shows a hue off the fade's side, by more than 3 degrees."""
        stepper = Stepper('beads')
        stepper.step()
        lo, hi = (colorsys.rgb_to_hsv(*(c / 255.0 for c in palette(p)))[0] * 360.0 for p in (0.0, 1.0))
        for k in range(0, 300 * FPS, FPS // 10):
            t = k * DT
            sent = picture(stepper.scene, t)
            for slot in LIGHTS:
                r, g, b = rgb(sent, slot)
                h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                if s > 0.25 and v > 0.1:
                    self.assertTrue(lo - 3.0 <= h * 360.0 <= hi + 3.0,
                                    f'{NAME[slot]} {(r, g, b)}, hue {h * 360.0:.0f}, at {at(t)}')


class FireflyTests(unittest.TestCase):
    """The meadow, from where you sit. Each moment is planted in a scene set
    up by its first frame, its own flashes, clouds and stars taken away, and
    the look is drawn with and without it at the same t."""

    def setUp(self):
        stepper = Stepper('firefly')
        stepper.step()
        self.scene = stepper.scene
        self.scene.flashes, self.scene.cloud_ev, self.scene.last_meteor = [], None, None

    def with_and_without(self, name, value, t):
        """The pictures at t with the scene's `name` set to value, and without."""
        setattr(self.scene, name, value)
        mine = picture(self.scene, t)
        setattr(self.scene, name, {'flashes': [], 'cloud_ev': None, 'last_meteor': None}[name])
        return mine, picture(self.scene, t)

    def test_a_flash_lights_its_patch_a_moment_after_its_fan(self):
        """A flash of the swarm (start, fan, pulses) shows in the grass near
        that fan's patch (kb_looks._PATCH) FIREFLY_REACH after it starts, and
        up to W x FIREFLY_RIPPLE later still away from the case's side; it
        lights a key up well; it never shows on the bar, the sky; and once its
        light has ebbed (FIREFLY_AFTER: three of its fade times after the
        flash) the keys are the night they were, with nothing left to step."""
        reach, (stray_x, stray_y) = kb_looks.FIREFLY_REACH, kb_looks.FIREFLY_PATCH
        for fan, n in ((4, 1), (16, 3), (13, 2), (5, 1)):
            with self.subTest(fan=fan, pulses=n):
                start = 10.0 + fan / 7.0
                length = self.scene.train_len(n)
                px, py = kb_looks._PATCH[fan]
                late = (kb_looks.W - px + stray_x / 2) * kb_looks.FIREFLY_RIPPLE    # from the case's side
                over = start + reach + late + length + 3.0 * kb_looks.FIREFLY_AFTER[1]
                first = peak = None
                for k in range(math.floor(start * FPS), math.ceil((over + 0.5) * FPS)):
                    t = k * DT
                    lit, night = self.with_and_without('flashes', [(start, fan, n)], t)
                    change = {s: max(abs(a - b) for a, b in zip(rgb(lit, s), rgb(night, s))) for s in LIGHTS}
                    shown = {s: d for s, d in change.items() if d}
                    if t < start + reach or t > over + DT:
                        self.assertEqual(shown, {}, at(t))
                        continue
                    self.assertFalse(set(shown) & set(BAR), at(t))
                    if shown and first is None:
                        first = t
                    for s in shown:
                        x, y = WHERE[s]
                        self.assertLess(abs(x - px), stray_x / 2 + kb_looks.FIREFLY_GLIDE * length + 2.1,
                                        f'{NAME[s]} at {at(t)}')
                        self.assertLess(abs(y - py), stray_y / 2 + 2.1, f'{NAME[s]} at {at(t)}')
                    big = max(change.values())
                    if peak is None or big > peak[0]:
                        peak = (big, max(change, key=change.get))
                    if t > over - 0.1:              # its last light, as it goes
                        self.assertLessEqual(big, 6, at(t))
                self.assertIsNotNone(first)
                self.assertLessEqual(first, start + reach + late + DT)
                big, slot = peak
                self.assertGreater(big, 80)
                x, y = WHERE[slot]
                self.assertLess(abs(x - px), stray_x / 2 + kb_looks.FIREFLY_GLIDE * length + 1.0, NAME[slot])
                self.assertLess(abs(y - py), stray_y / 2 + 1.0, NAME[slot])

    def test_a_cloud_dims_the_moon_and_drags_its_shadow_across(self):
        """The densest cloud the scene makes (CLOUD_DENSE's deepest), drifting
        either way: half way across, the moon (the logo, kb_looks.LOGO) has
        what the cloud leaves of it, 1 - depth; before and after it is the
        moon again. Its shadow crosses the keys from the side it comes from:
        a quarter of the way, that half of the board is the darker one, three
        quarters, the other. And no key falls below FLOOR under it."""
        depth = self.scene.CLOUD_DENSE[1][1]
        start, length = 20.0, 7.0
        for way in (1, -1):
            with self.subTest(way=way):
                cloud = (start, length, depth, 0.04, way)
                for c in (-0.05, 1.02):         # before it comes and once it has gone
                    t = start + c * length
                    self.assertEqual(*self.with_and_without('cloud_ev', cloud, t), t)
                dark, moon = self.with_and_without('cloud_ev', cloud, start + 0.5 * length)
                for a, b in zip(rgb(dark, kb_looks.LOGO), rgb(moon, kb_looks.LOGO)):
                    self.assertAlmostEqual(a, b * (1.0 - depth), delta=1.5)
                for c, darker in ((0.25, 'left' if way > 0 else 'right'), (0.75, 'right' if way > 0 else 'left')):
                    dark, clear = self.with_and_without('cloud_ev', cloud, start + c * length)
                    left, right = ([sum(rgb(dark, s)) / max(1, sum(rgb(clear, s))) for s in KEYS
                                    if (WHERE[s][0] < kb_looks.W / 2) == half] for half in (True, False))
                    shade = {'left': sum(left) / len(left), 'right': sum(right) / len(right)}
                    light = 'right' if darker == 'left' else 'left'
                    self.assertLess(shade[darker], shade[light] - 0.1, f'{c} of the way: {shade}')
                self.scene.cloud_ev = cloud
                for k in range(math.floor(start * FPS), math.ceil((start + length) * FPS)):
                    dark = picture(self.scene, k * DT)
                    dim = min(max(rgb(dark, s)) for s in LIGHTS)
                    self.assertGreaterEqual(dim, FLOOR['firefly'], at(k * DT))
                self.scene.cloud_ev = None

    def test_a_shooting_star_crosses_the_bar(self):
        """When a shooting star has crossed the case, its echo reaches the
        keyboard (scene._meteor_echo('keys')) and a light crosses the bar,
        the sky: it lights every block, and where it is (the blocks' places
        weighted by how much each changed) runs steadily from one end to the
        other, the other way for a star that crossed the case the other way.
        Nothing on the keys, nothing before it comes or once it has gone. (The
        moon's block changes least: the star is barely brighter than the
        moon.)"""
        fans = self.scene.METEOR_FANS
        _, cross, _ = kb_looks.FIREFLY_STAR
        pitch, ways = kb_looks.BAR_PITCH, []
        for star in ((30.0, fans), (30.0, fans[::-1])):
            with self.subTest(fans=star[1]):
                self.scene.last_meteor = star
                due = self.scene._meteor_echo('keys')
                self.scene.last_meteor = None
                path, most = [], [0] * len(BAR)
                for k in range(math.floor((due - 0.1) * FPS), math.ceil((due + cross + 0.5) * FPS)):
                    t = k * DT
                    lit, sky = self.with_and_without('last_meteor', star, t)
                    change = [max(abs(a - b) for a, b in zip(rgb(lit, s), rgb(sky, s))) for s in LIGHTS]
                    self.assertFalse(any(change[:len(KEYS)]), at(t))
                    bar = change[len(KEYS):]
                    if not due < t < due + cross + 0.3:
                        self.assertFalse(any(bar), at(t))
                    most = list(map(max, most, bar))
                    if max(bar) > 4:
                        path.append(sum(d * x for d, (_, x) in zip(bar, kb_looks.BAR)) / sum(bar))
                self.assertGreater(min(most), 4, most)
                ahead = path[-1] > path[0]
                self.assertLess(min(path), pitch, path)                 # from the first block's
                self.assertGreater(max(path), kb_looks.W - pitch, path)     # to the last block's
                for x, x2 in zip(path, path[1:]):
                    self.assertGreater(x2 - x if ahead else x - x2, -0.05, path)
                ways.append(ahead)
        self.assertEqual(sorted(ways), [False, True])


if __name__ == '__main__':
    unittest.main()

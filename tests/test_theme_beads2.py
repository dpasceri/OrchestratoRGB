"""The beads theme (ledlab/beads2.py, anims.Beads reworked): the poured fade and its glints,
the exhaust's vortex, the aurora drawn along the fade, the rivulets' wet trail,
the drop's stain in the disc, the glossy bead and the desk's candy guard. Each
is let in round Beads's own overlay and switched by one class attribute, so
each test also checks that a part stays where it belongs, and that with all of
them off the scene is Beads, light for light."""
import colorsys
import math
import random
import types
import unittest
from unittest.mock import patch

from ledlab import anims
from ledlab.anims import CYCLONE_RPS, DECK_KEYS, THEME_STATIC, TWO_PI, Theme, toward
from ledlab.beads2 import FADE, FADE_LO, FADE_N, Beads2, Pour, candy_guard
from ledlab.controls import Dials
from ledlab.engine import Frame, pack_colors
from ledlab.linkmap import FAN_INNER, FAN_LEDS, FAN_OUTER, FANS, LEDS, R_OUTER, STRAND_LEN
from ledlab.nightsword import REAR

RANDOM = random.Random
WHITE = (255.0, 255.0, 255.0)
SWITCHES = ('POUR', 'VORTEX', 'SILK', 'WAKE', 'STAIN', 'BEAD_GLOSS', 'DESK_CANDY')
OFF = dict.fromkeys(SWITCHES, False)
LED_CH = {led.i: led.ch for led in LEDS}
FRONT, SIDE, COLD, FLOOR = (14, 16, 17), (15, 18, 13), (2, 4, 6), (5, 3)
_RUNS = {}


def scene(cls=Beads2, **switches):
    """A scene with every private stream seeded the same each time (as
    test_theme_beads does) and the given switches set."""
    random.seed(1)
    seeds, made = iter(range(100)), []

    def stream():
        made.append(RANDOM(next(seeds)))
        return made[-1]
    with patch.object(anims.random, 'Random', stream):
        s = cls()
    s.streams = len(made)
    for name, on in switches.items():
        setattr(s, name, on)
    return s


def run(seconds, fps, cls=Beads2, **switches):
    """The fans of a run, kept for the tests that share it: frames [(t, the
    fans as the hub gets them at full level)], impacts [(t, fan)] for each
    splash of the side column's drop, soaks [t] for each drop soaking into the
    bottom fan (Beads._surge), wakes [(t, fan)] and stains [(t, fan)] as each
    starts, gusts [t]."""
    key = (seconds, fps, cls, tuple(sorted(switches.items())))
    if key not in _RUNS:
        s, clock = scene(cls, **switches), [0.0]
        impacts, soaks, wakes, stains, gusts = [], [], [], [], []
        for name, log in (('_spray', impacts), ('_surge', soaks)):
            real = getattr(s, name)

            def note(*args, real=real, log=log):
                log.append((clock[0],) + args[:1])
                return real(*args)
            setattr(s, name, note)
        frame, dt, frames = Frame(), 1 / fps, []
        seen = {'wakes': 0, 'stains': 0}
        for k in range(int(seconds * fps)):
            t = clock[0] = k * dt
            frame.clear()
            was = s.gust
            had = {n: [id(x) for x in getattr(s, n, ())] for n in seen}
            s.render(frame, t, dt)
            if s.gust is not None and s.gust != was:
                gusts.append(s.gust)
            for n, log in (('wakes', wakes), ('stains', stains)):
                log.extend((t, x[0]) for x in getattr(s, n, ()) if id(x) not in had[n])
            frames.append((t, pack_colors(frame.buf, 1.0)))
        _RUNS[key] = types.SimpleNamespace(
            frames=frames, impacts=[(t, ch) for t, ch in impacts], soaks=[t for t, _ in soaks],
            wakes=wakes, stains=stains, gusts=gusts)
    return _RUNS[key]


def moved(a, b):
    """The LEDs that differ between two packed frames."""
    return {i // 3 for i in range(len(a)) if a[i] != b[i]}


def fans(leds):
    return {LED_CH[i] for i in leds}


def step(a, b, leds=None):
    """The largest one-frame change of any channel (of 255)."""
    idx = range(len(a) // 3) if leds is None else leds
    return max((abs(a[3 * i + j] - b[3 * i + j]) for i in idx for j in range(3)), default=0)


def rgb(packed, i):
    return tuple(packed[3 * i:3 * i + 3])


def hue(c):
    return colorsys.rgb_to_hsv(*(x / 255.0 for x in c))[0]


def sat(c):
    return (max(c) - min(c)) / max(c) if max(c) else 1.0


def place(led):
    """(least, rest, most) palette position a Pour LED record reaches."""
    _, at, amp, _, amp2, _, _, _ = led
    at = at / FADE_N + FADE_LO
    reach = (amp + amp2) / FADE_N
    return at - reach, at, at + reach


class SwitchTests(unittest.TestCase):
    def test_every_part_has_its_switch_and_is_on(self):
        for name in SWITCHES:
            self.assertIs(getattr(Beads2, name), True, name)

    def test_all_off_it_is_beads_light_for_light(self):
        """Every light, at either rate, knobs turned and pressed."""
        slots = ('buf', 'mouse', 'stand', 'pad', 'rings', 'deck_keys')

        def lights(s, fps):
            frame, dials, dt = Frame(), Dials(), 1 / fps
            for k in range(int(22 * fps)):
                t = k * dt
                if k % 300 == 40:
                    dials.press(k // 300 % 2)
                if 200 < k % 500 < 230:
                    dials.turn(0, 1)
                knobs = frame.dials = dials.step(dt, (1.0, 0.5))
                frame.clear()
                s.render(frame, t, dt)
                s.render_mouse(frame, t, dt)
                s.render_stand(frame, t, dt)
                s.render_pad(frame, t, dt)
                s.render_rings(frame, t, dt, knobs)
                s.render_deck(frame, t, dt)
                yield [getattr(frame, slot)[:] for slot in slots]
        for fps in (95, 36):
            old = list(lights(scene(anims.Beads), fps))     # one after the other: they share the fans' stream
            for k, (a, b) in enumerate(zip(old, lights(scene(**OFF), fps))):
                for slot, x, y in zip(slots, a, b):
                    self.assertEqual(x, y, (fps, k / fps, slot))

    def test_it_draws_from_no_stream_of_its_own(self):
        """As many private streams as Beads, and the fans' shared one is left
        where Beads leaves it, with everything on."""
        states = []
        for cls in (anims.Beads, Beads2):
            s, frame = scene(cls), Frame()
            for k in range(36 * 12):
                frame.clear()
                s.render(frame, k / 36, 1 / 36)
                s.render_mouse(frame, k / 36, 1 / 36)
                s.render_stand(frame, k / 36, 1 / 36)
                s.render_pad(frame, k / 36, 1 / 36)
            states.append((s.streams, random.getstate()))
        self.assertEqual(states[0], states[1])

    def test_the_drips_land_when_beadss_do(self):
        """The drip machine is Beads's own: the same splashes on the same
        frames, so the desk's clock still meets the case's."""
        self.assertEqual(run(40, 95).impacts, run(40, 95, anims.Beads).impacts)
        self.assertEqual(run(40, 95).gusts, run(40, 95, anims.Beads).gusts)

    def test_the_rings_and_the_deck_keys_are_beadss(self):
        self.assertIs(Beads2.render_rings, anims.Beads.render_rings)
        self.assertIs(Beads2.render_deck, anims.Beads.render_deck)
        for attr in ('palette', 'RAM'):                     # the strip, the RAM and the gauges
            self.assertFalse(hasattr(Beads2, attr), attr)   # wear the standing palette


class PourTests(unittest.TestCase):
    @staticmethod
    def pour(t, pour=None, cold=True):
        frame = Frame()
        (pour or Pour()).render(frame, t, cold=cold)
        return pack_colors(frame.buf, 1.0)

    def test_it_is_a_pure_function_of_t(self):
        pour, frame = Pour(), Frame()
        for t in (0.0, 3.3, 9.71, 3.3):                     # any order, any gap
            pour.render(frame, t)
        again = pack_colors(frame.buf, 1.0)
        self.assertEqual(again, self.pour(3.3))
        self.assertNotEqual(again, self.pour(3.4))

    def test_every_led_stays_by_its_own_fans_stretch_of_the_fade(self):
        """The front and floor fans swing as far as their old breath did (half
        their stretch) about a fade of their own, so an LED goes at most half
        that fade's spread past the stretch; the side column and the cold row
        move 0.09 at most. Nothing leaves the table."""
        for name, leds, ranges, over in (('front', Pour.FRONT, Theme.LX_SHIFT, 0.08 + 0.025),
                                         ('floor', Pour.FLOOR, Theme.LX_SHIFT, 0.04 + 0.025),
                                         ('side', Pour.SIDE, Theme.QX_RANGE, 0.09),
                                         ('cold', Pour.COLD, Theme.QX_RANGE, 0.07)):
            for led in leds:
                t0, t1 = ranges[LED_CH[led[0]]]
                lo, at, hi = place(led)
                self.assertGreaterEqual(lo, t0 - over - 1e-9, (name, led[0]))
                self.assertLessEqual(hi, t1 + over + 1e-9, (name, led[0]))
                self.assertTrue(t0 - 1e-9 <= at <= t1 + 1e-9, (name, led[0]))
                self.assertTrue(0 <= (lo - FADE_LO) * FADE_N and (hi - FADE_LO) * FADE_N < len(FADE) - 1)

    def test_the_crown_is_never_greener_than_it_was(self):
        """Beads's top front fan goes no further up the fade than its aqua
        (0.05); the teal above it is the side column's crown only. Its swell
        would carry its top LEDs past it, so they ease onto it and hold: the
        fan reads a table of its own, the others the fade as it is."""
        crown = Theme.LX_SHIFT[14][0]
        held = {id(led[7]) for led in Pour.FRONT if LED_CH[led[0]] == 14}
        self.assertEqual(len(held), 1)
        for led in Pour.FRONT + Pour.SIDE + Pour.COLD + Pour.FLOOR:
            self.assertEqual(led[7] is FADE, LED_CH[led[0]] != 14)
        table = next(led[7] for led in Pour.FRONT if LED_CH[led[0]] == 14)
        self.assertEqual(len(table), len(FADE))
        aqua = anims.palette(crown)
        for k, c in enumerate(table):
            pos = k / FADE_N + FADE_LO
            if pos < crown - 0.08:                                          # past the crown: held on it
                self.assertLess(math.dist(c, aqua), 1.0, pos)
            if pos < 0.1:                                                   # never toward the teal
                self.assertGreaterEqual(c[2], aqua[2] - 1e-9, pos)
            if pos > crown + 0.1:                                           # clear of it: the fade itself
                self.assertLess(math.dist(c, FADE[k]), 1.0, pos)
            if k:
                self.assertLess(math.dist(c, table[k - 1]), 2.0, pos)       # and no step at the knee
        self.assertLess(min(place(led)[0] for led in Pour.FRONT if LED_CH[led[0]] == 14), crown)
        top = [led.i for led in FAN_LEDS[14]]
        for k in range(0, 95 * 13, 3):
            f = self.pour(k / 95)
            for i in top:
                self.assertGreaterEqual(rgb(f, i)[2], int(aqua[2]) - 1, (k / 95, i))

    def test_the_side_column_and_cold_row_keep_themes_fade_on_their_rims(self):
        """At rest each rim LED is Theme's colour; the blade discs, one flat
        colour in Theme, now fade a little from top to bottom inside it."""
        for leds in (Pour.SIDE, Pour.COLD):
            for led in leds:
                i, at, outer = led[0], led[1], led[6]
                if outer:
                    for a, b in zip(FADE[int(at)], THEME_STATIC[i]):
                        self.assertAlmostEqual(a, b, delta=1.5)

    def test_the_teal_crown_and_the_pink_foot_stay_put(self):
        """The side column's swell leaves the two ends of the fade alone: the
        top of the crown fan's rim stays the palette's teal and the bottom of
        the bottom fan's stays its pink (the glint aside), while the middle of
        the column moves."""
        ends = [led.i for led in sorted(FAN_OUTER[15], key=lambda led: led.y)[:4]]
        ends += [led.i for led in sorted(FAN_OUTER[13], key=lambda led: led.y)[-4:]]
        middle = [led.i for led in FAN_OUTER[18]]
        rest = pack_colors(THEME_STATIC, 1.0)
        far = 0
        for k in range(0, 95 * 30, 4):
            f = self.pour(k / 95, GlintOff())
            self.assertLessEqual(step(f, rest, ends), 16, k / 95)
            far = max(far, step(f, rest, middle))
        self.assertGreater(far, 30)
        for led in Pour.SIDE + Pour.COLD:                    # the swell and the ripple: each 0.7 of the
            lo, at, hi = place(led)                          # way to the nearer end at most
            self.assertLessEqual(hi - at, 2 * 0.7 * min(at, 1.0 - at) + 1e-9, led[0])

    def test_the_front_column_breathes_as_far_as_before_and_down_the_column(self):
        """Each front fan's colour, averaged over the fan, travels as far as
        its old flat breath did (all but the crown, held to its aqua), and the
        swell reaches fan 14, then 16, then 17, 1.75 s apart."""
        period = Pour.PERIODS['front'][0]
        self.assertEqual(period, Theme.BREATHE_PERIOD)
        n = 240
        frames = [self.pour(period * k / n) for k in range(n)]
        crest = {}
        for ch in FRONT:
            leds = [led.i for led in FAN_LEDS[ch]]
            t0, t1 = Theme.LX_SHIFT[ch]
            up, down = anims.palette(t0), anims.palette(t1)
            mean = [[sum(rgb(f, i)[j] for i in leds) / len(leds) for j in range(3)] for f in frames]
            near = [math.dist(m, up) for m in mean]
            crest[ch] = near.index(min(near)) * period / n
            swing = max(math.dist(a, b) for a in mean[::8] for b in mean[::8])
            self.assertGreater(swing, (0.75 if ch == 14 else 0.85) * math.dist(up, down), ch)
        lag = 0.32 / 1.10 * period                          # a fan pitch of the swell's length
        for a, b in ((14, 16), (16, 17)):
            self.assertAlmostEqual((crest[b] - crest[a]) % period, lag, delta=0.45, msg=(a, b))

    def test_a_front_fan_is_a_fade_of_its_own_not_one_flat_colour(self):
        """It was one colour. Now the top and the bottom of its rim are well
        apart in the fade nearly all the time, most as the swell's front comes
        through and least as its slow back leaves, when the fan settles almost
        flat for a moment; and the top is never further down the fade than the
        bottom."""
        for ch in FRONT:
            leds = sorted(FAN_OUTER[ch], key=lambda led: led.y)
            top, bottom = leds[0].i, leds[-1].i
            apart = []
            for k in range(0, 95 * 12, 5):
                f = self.pour(k / 95, GlintOff())
                apart.append(max(abs(x - y) for x, y in zip(rgb(f, top), rgb(f, bottom))))
            self.assertGreater(sum(x > 20 for x in apart) / len(apart), 0.7, ch)
            self.assertGreater(sum(apart) / len(apart), 45, ch)
            self.assertGreater(max(apart), 100, ch)
        for ch in FRONT:                                    # by the numbers: no LED overtakes one below it
            recs = sorted((led for led in Pour.FRONT if LED_CH[led[0]] == ch and led[6]), key=lambda r: r[1])
            for t in (x * 0.37 for x in range(40)):
                a, a2 = TWO_PI * t / 6.0, TWO_PI * t / 10.3
                pos = [at - amp * math.sin(a - ph + Pour.SKEW * math.sin(a - ph)) - amp2 * math.sin(a2 - ph2)
                       for _, at, amp, ph, amp2, ph2, _, _ in recs]
                for x, y in zip(pos, pos[1:]):
                    self.assertLessEqual(x, y + 0.03 * FADE_N, (ch, t))

    def test_it_never_stands_still_and_never_steps(self):
        poured = [led.i for ch in FRONT + SIDE + COLD + FLOOR for led in FAN_LEDS[ch]]
        for fps, most in ((95, 6), (36, 14)):
            frames = [self.pour(k / fps) for k in range(int(13 * fps))]
            for a, b in zip(frames, frames[1:]):
                self.assertLessEqual(step(a, b), most, fps)
            still = set(poured) - set().union(*(moved(a, b) for a, b in zip(frames[::fps], frames[fps::fps])))
            self.assertEqual(still, set(), fps)

    def test_the_floor_carries_the_front_columns_swell_on(self):
        """Same 6 s; it reaches the front floor fan after it leaves the bottom
        front one, and the rear floor fan after that."""
        self.assertEqual(Pour.PERIODS['floor'][0], Pour.PERIODS['front'][0])

        def phase(leds, ch):
            return sum(led[3] for led in leds if LED_CH[led[0]] == ch and led[6]) / 12
        marks = [phase(Pour.FRONT, 17), phase(Pour.FLOOR, 5), phase(Pour.FLOOR, 3)]
        self.assertEqual(marks, sorted(marks))
        self.assertLess(marks[2] - marks[0], TWO_PI)


class GlintOff(Pour):
    GLINT = 0.0


class GlintTests(unittest.TestCase):
    GLINTED = FRONT + (15,)                 # the front column and the side column's crown

    def test_it_is_a_small_gloss_timed_at_the_top_of_each_fan(self):
        self.assertLessEqual(Pour.GLINT, 0.3)
        self.assertEqual(len(Pour.GLINTS), len(self.GLINTED))
        for (period, phase, _), ch in zip(Pour.GLINTS, self.GLINTED):   # the swell's phase where the fan begins
            name, turn = ('side', 0.37) if ch == 15 else ('front', 0.0)
            self.assertEqual(period, Pour.PERIODS[name][0])
            self.assertAlmostEqual(phase, TWO_PI * ((FANS[ch][3] - R_OUTER) / 1.10 + turn) + Pour.GLINT_AT)
        top = min(Pour.SIDE, key=lambda led: (LED_CH[led[0]] != 15, abs(led[3] - min(x[3] for x in Pour.SIDE))))
        self.assertAlmostEqual(top[3], Pour.GLINTS[3][1] - Pour.GLINT_AT, delta=0.08)   # that swell's own phase

    def test_only_the_top_of_a_rim_and_down_the_front_column_one_fan_after_the_other(self):
        """The top LEDs of each front fan and of the side column's crown, a
        fifth of each swell at most, the top front fan first; with the glint
        at its fullest the LED is still candy."""
        fps, period, seconds = 95, Pour.PERIODS['front'][0], 44
        tops = {led.i for ch in self.GLINTED for led in FAN_OUTER[ch]      # within 1.05 rad of the top
                if abs((led.angle + math.pi) % TWO_PI - math.pi) < 2.5 * Pour.GLINT_WIDTH}
        self.assertEqual(len(tops), 4 * len(FRONT) + 8)                    # a QX has two rims
        self.assertEqual({i for _, _, leds in Pour.GLINTS for i, _ in leds}, tops)
        lit = {ch: [] for ch in self.GLINTED}
        on, off, frame = Pour(), GlintOff(), Frame()
        for k in range(seconds * fps):
            t = k / fps
            on.render(frame, t)
            a = pack_colors(frame.buf, 1.0)
            off.render(frame, t)
            hit = moved(a, pack_colors(frame.buf, 1.0))
            self.assertLessEqual(hit, tops, t)
            for ch in fans(hit):
                lit[ch].append(t)
            for i in hit:
                self.assertGreater(sat(rgb(a, i)), 0.6, (t, i))
        starts = {}
        for ch, ts in lit.items():
            self.assertTrue(0.1 < len(ts) / fps / seconds < 0.25, ch)      # of the time (a fifth of a swell)
            starts[ch] = [t for t, before in zip(ts, [-1.0] + ts) if t - before > 0.5][1] % period
        self.assertAlmostEqual((starts[16] - starts[14]) % period, 0.32 / 1.10 * period, delta=0.1)
        self.assertAlmostEqual((starts[17] - starts[16]) % period, 0.32 / 1.10 * period, delta=0.1)

    def test_it_comes_and_goes_from_nothing(self):
        on, off, frame, prev = Pour(), GlintOff(), Frame(), 0
        for k in range(95 * 16):
            on.render(frame, k / 95)
            a = pack_colors(frame.buf, 1.0)
            off.render(frame, k / 95)
            now = step(a, pack_colors(frame.buf, 1.0))
            self.assertLessEqual(abs(now - prev), 4, k / 95)
            prev = now


class VortexTests(unittest.TestCase):
    REAR = [led.i for led in FAN_LEDS[1]]

    @staticmethod
    def wheel(t):
        s, frame = scene(), Frame()
        frame.buf[:] = THEME_STATIC
        s._vortex(frame, t)
        return frame.buf

    def test_it_changes_the_exhaust_only_and_leaves_the_front_ring_to_the_cyclone(self):
        front = {led.i for led in FAN_OUTER[1] if led.idx < 12}
        seen = set()
        for (t, a), (_, b) in zip(run(40, 95).frames, run(40, 95, VORTEX=False).frames):
            hit = moved(a, b)
            self.assertLessEqual(fans(hit), {1}, t)
            self.assertFalse(hit & front, t)                # gusts and all
            seen |= hit
        self.assertEqual(seen, set(self.REAR) - front)      # the back ring and the whole disc

    def test_the_back_ring_is_the_front_one_a_moment_later(self):
        late = Beads2.VORTEX_BACK / (TWO_PI * CYCLONE_RPS)
        self.assertTrue(0.05 < late < 0.25)
        front = {round(led.angle, 6): led.i for led in FAN_OUTER[1] if led.idx < 12}
        for t in (0.0, 0.41, 7.3):
            now, then = self.wheel(t + late), self.wheel(t)
            for led in FAN_OUTER[1]:
                if led.idx >= 12:
                    for a, b in zip(now[led.i], then[front[round(led.angle, 6)]]):
                        self.assertAlmostEqual(a, b, places=6)

    def test_the_disc_turns_with_the_wheel_in_the_middle_of_the_fade(self):
        """It was one still royal blue. Each of its LEDs now goes round the
        disc's stretch of the fade once a turn of the cyclone, bright and
        saturated all the way, never the crest's teal and never dark."""
        lo, hi = Beads2.VORTEX_FADE
        self.assertTrue(0.15 <= lo < hi <= 0.85)
        turn = 1.0 / CYCLONE_RPS
        frames = [pack_colors(self.wheel(turn * k / 60), 1.0) for k in range(60)]
        for led in FAN_INNER[1]:
            seen = [rgb(f, led.i) for f in frames]
            self.assertGreater(max(c[1] for c in seen) - min(c[1] for c in seen), 60, led.idx)
            for c in seen:
                self.assertGreater(sat(c), 0.75, led.idx)
                self.assertGreater(max(c), 170, led.idx)                 # it was 229 all round
                self.assertTrue(0.5 <= hue(c) <= 0.93, (led.idx, c))
        self.assertEqual(pack_colors(self.wheel(3.0), 1.0), pack_colors(self.wheel(3.0 + turn), 1.0))
        for a, b in zip(frames, frames[1:]):                 # 1/33 s apart, as at 36 fps
            self.assertLessEqual(step(a, b, [led.i for led in FAN_INNER[1]]), 24)

    def test_the_gust_still_leaves_and_melts_back_without_a_pop_or_white(self):
        """test_theme_beads's check of the gust, on the wound wheel: with the
        bead a ring at a time it steps no harder than it did."""
        on, off = run(40, 95).frames, run(40, 95, GUST=False).frames
        showing = [bool(moved(a, b)) for (_, a), (_, b) in zip(on, off)]
        self.assertTrue(any(showing))
        for k in range(1, len(on) - 1):
            (t, a), (_, b) = on[k], off[k]
            if showing[k]:
                self.assertLessEqual(fans(moved(a, b)), {1}, t)
                self.assertLessEqual(step(on[k - 1][1], a, self.REAR) - step(off[k - 1][1], b, self.REAR), 64, t)
                if not (showing[k - 1] and showing[k + 1]):
                    self.assertLessEqual(step(a, b, self.REAR), 12, t)
            for i in self.REAR:
                c = rgb(a, i)
                self.assertFalse(max(c) >= 160 and min(c) >= 0.6 * max(c), (t, c))
        worst = {}
        for name, frames in (('beads2', on), ('beads', run(40, 95, anims.Beads).frames)):
            worst[name] = max(step(a, b, self.REAR) for (_, a), (_, b) in zip(frames, frames[1:]))
        self.assertLessEqual(worst['beads2'], worst['beads'] + 2)


class SilkTests(unittest.TestCase):
    ROW = [led for ch in COLD for led in FAN_LEDS[ch]]

    @staticmethod
    def line(x, t):
        """The aurora's centreline (Beads._aurora)."""
        return Beads2.AUR_Y + 0.045 * math.sin(9.0 * x - 0.9 * t) + 0.025 * math.sin(15.0 * x + 0.6 * t)

    def test_it_changes_the_cold_row_only(self):
        seen = set()
        for (t, a), (_, b) in zip(run(40, 95).frames, run(40, 95, SILK=False).frames):
            seen |= fans(moved(a, b))
        self.assertEqual(seen, set(COLD))

    def test_it_is_a_pure_function_of_place_and_t(self):
        """The same row at the same t whatever the rate and whatever came
        before (the pink drop aside)."""
        row = [led.i for led in self.ROW]
        a, b = run(30, 95, SURGE=False).frames, run(30, 36, SURGE=False).frames
        for sec in (5, 12, 27):
            (ta, fa), (tb, fb) = a[sec * 95], b[sec * 36]
            self.assertAlmostEqual(ta, tb)
            self.assertEqual(step(fa, fb, row), 0, sec)

    def test_the_ribbon_runs_on_the_auroras_line_through_the_whole_fade(self):
        """On the line it is the fade's cold end (azure to cyan, a little
        glossy); well clear of it the row is its own violet and pink; in
        between it passes through the fade's blues, never through a pale mix."""
        on_line = clear = between = 0
        for t, f in run(40, 95, SURGE=False).frames[::7]:
            for led in self.ROW:
                d = led.y - self.line(led.x, t)
                c = rgb(f, led.i)
                self.assertGreater(sat(c), 0.6, (t, led.i, c))
                if abs(d) < 0.006:
                    on_line += 1
                    self.assertTrue(0.44 <= hue(c) <= 0.56, (t, led.i, c))
                    self.assertGreater(c[1], 150, (t, c))
                elif d > 0.085 or d < -0.11:                # past the ribbon; past the under-fold above it
                    clear += 1
                    self.assertTrue(0.66 <= hue(c) <= 0.93, (t, led.i, c))
                elif 0.035 < d < 0.06:
                    between += 1
                    self.assertTrue(0.5 <= hue(c) <= 0.93, (t, led.i, c))
        self.assertGreater(on_line, 300)
        self.assertGreater(clear, 300)
        self.assertGreater(between, 300)

    def test_it_is_richer_than_the_added_ribbon_and_never_pale(self):
        """Beads's row falls under half saturation where azure is added to
        pink; this one never goes under 0.6, at either rate, drops and all,
        and its mean is well up."""
        row = [led.i for led in self.ROW]

        def colour(frames):
            s = [sat(rgb(f, i)) for _, f in frames[::5] for i in row]
            return min(s), sum(s) / len(s)
        old = colour(run(40, 95, anims.Beads).frames)
        self.assertLess(old[0], 0.5)
        for fps in (95, 36):
            low, mean = colour(run(40, fps).frames)
            self.assertGreater(low, 0.6, fps)
            self.assertGreater(mean, old[1] + 0.07, fps)

    def test_its_gloss_is_a_spine_and_its_shimmer_stops_at_electric_cyan(self):
        always, cyan = Beads2.SILK_SPINE
        self.assertLessEqual(always + cyan, 0.25)
        self.assertEqual(Beads2.SILK_MAIN, 0.16)              # Beads's aur_main
        self.assertAlmostEqual(Beads2.SILK_MAIN - Beads2.SILK_CYAN, 0.10)   # the palette's cyan stop
        s, frame = scene(), Frame()
        s._silk(frame, 4.0)
        for led in self.ROW:                                  # so nothing on the row is the crown's teal
            r, g, b = frame.buf[led.i]
            self.assertGreater(b, g - 1.0, led.i)

    def test_it_glides(self):
        row = [led.i for led in self.ROW]
        for fps, most in ((95, 16), (36, 36)):
            frames = run(30, fps, SURGE=False).frames
            self.assertLessEqual(max(step(a, b, row) for (_, a), (_, b) in zip(frames, frames[1:])), most, fps)

    def test_only_a_pink_slots_drop_runs_out_along_it_and_stays_candy(self):
        period, life = Beads2.MOUSE_DRIP, Beads2.SURGE_LIFE
        on = run(40, 95)
        pink = [t for t in on.soaks if int(t // period) % 2 == 1]
        self.assertTrue(pink)
        self.assertLess(len(pink), len(on.soaks))
        seen = set()
        for (t, a), (_, b) in zip(on.frames, run(40, 95, SURGE=False).frames):
            hit = moved(a, b)
            if hit:
                self.assertLessEqual(fans(hit), set(COLD), t)
                runs = [s for s in pink if 0.0 <= t - s <= life + 1e-9]
                self.assertTrue(runs, t)
                seen.add(runs[0])
                for i in hit:
                    self.assertGreater(sat(rgb(a, i)), 0.6, (t, i))
        self.assertEqual(seen, set(pink))
        self.assertLessEqual(Beads2.SURGE_CANDY, 0.3)


class WakeTests(unittest.TestCase):
    def test_it_follows_each_run_on_its_own_fan_and_is_gone_in_its_time(self):
        """A wake starts as each splash ends, on the two fans a drop lands on;
        it changes that fan's rim only, from nothing, until the last of it has
        soaked in."""
        b = Beads2
        on = run(40, 95)
        self.assertGreaterEqual(len(on.wakes), 12)
        self.assertEqual({ch for _, ch in on.wakes}, {18, 13})
        for (t, ch), (hit, fan) in zip(on.wakes, on.impacts):
            self.assertEqual(ch, fan)
            self.assertAlmostEqual(t - hit, b.SPLASH_T, delta=2.5 / 95)
        life = b.RUN_T + 5.0 * b.WAKE_T
        rims = {ch: {led.i for led in FAN_OUTER[ch]} for ch in (18, 13)}
        off = run(40, 95, WAKE=False).frames
        shown, before = set(), False
        for (t, a), (_, f) in zip(on.frames, off):
            hit = moved(a, f)
            if hit:
                live = [(s, ch) for s, ch in on.wakes if 0.0 <= t - s <= life + 1e-9]
                self.assertTrue(live, t)
                self.assertLessEqual(hit, set().union(*(rims[ch] for _, ch in live)), t)
                shown.update(live)
                if not before:
                    self.assertLessEqual(step(a, f), 12, t)             # it comes from nothing
            before = bool(hit)
        self.assertEqual(shown, set(on.wakes))

    def test_it_trails_the_rivulets_and_never_runs_ahead(self):
        """A rim LED is wet only once the rivulet has passed it: the top of
        the rim first, the bottom last."""
        s, frame = scene(), Frame()
        s.wakes.append([18, (40.0, 60.0, 220.0), 0.0, 1.0])
        first = {}
        for k in range(1, int(Beads2.RUN_T * 95) + 30):
            frame.buf[:] = [(0.0, 0.0, 0.0)] * STRAND_LEN
            s._wakes(frame, 1 / 95)
            for led, d in s.wake_leds[18]:
                if max(frame.buf[led.i]) > 0.0:
                    first.setdefault(led.i, (k / 95, d))
        self.assertEqual(len(first), 24)
        order = sorted(first.values())
        self.assertEqual([d for _, d in order], sorted(d for _, d in order))
        for when, d in order:
            reach = Beads2.RUN_T * math.acos(1.0 - 2.0 * d) / math.pi
            self.assertTrue(reach <= when <= reach + 0.12, (when, d))
        self.assertEqual(len(s.wakes), 1)
        for _ in range(int(5.0 * Beads2.WAKE_T * 95) + 2):
            s._wakes(frame, 1 / 95)
        self.assertEqual(s.wakes, [])                                    # and then it is over

    def test_it_stays_a_film_not_a_second_bead(self):
        self.assertLessEqual(Beads2.WAKE_LEVEL, 0.6)
        self.assertLessEqual(Beads2.WAKE_T, 0.4)


class StainTests(unittest.TestCase):
    def test_it_blooms_in_the_disc_the_drop_lands_on_and_dissolves(self):
        b = Beads2
        on = run(40, 95)
        self.assertEqual(on.stains, on.impacts)                        # one for each splash, the same frame
        discs = {ch: {led.i for led in FAN_INNER[ch]} for ch in (18, 13)}
        off = run(40, 95, STAIN=False).frames
        shown, before, fullest = set(), False, 0
        for (t, a), (_, f) in zip(on.frames, off):
            hit = moved(a, f)
            if hit:
                live = [(s, ch) for s, ch in on.stains if 0.0 <= t - s <= b.STAIN_T + 1e-9]
                self.assertTrue(live, t)
                self.assertLessEqual(hit, set().union(*(discs[ch] for _, ch in live)), t)
                shown.update(live)
                if not before:
                    self.assertLessEqual(step(a, f), 12, t)
                fullest = max(fullest, step(a, f))
                for i in hit:
                    c = rgb(a, i)
                    self.assertFalse(max(c) >= 160 and min(c) >= 0.6 * max(c), (t, c))
            before = bool(hit)
        self.assertEqual(shown, set(on.stains))
        self.assertGreater(fullest, 40)                                 # it shows

    def test_it_mixes_along_the_fade(self):
        """Azure into the violet-pink disc goes through blue and violet, as
        saturated as the two ends, where a straight mix is a grey lavender."""
        s, frame = scene(), Frame()
        led = FAN_INNER[13][0]
        disc, drop = anims.palette(0.84), (30.0, 150.0, 250.0)
        s.stains.append([13, drop, 0.0])
        hues = []
        for k in range(int(Beads2.STAIN_T * 95) + 2):
            frame.buf[led.i] = disc
            s._stains(frame, 1 / 95)
            c = frame.buf[led.i]
            self.assertGreater(sat(c), 0.8, k)
            hues.append(hue(c))
        self.assertEqual(s.stains, [])
        self.assertTrue(all(0.55 <= h <= 0.93 for h in hues))
        self.assertLess(min(hues), 0.72)                                # well toward the drop
        self.assertAlmostEqual(hues[0], hue(disc), delta=0.02)          # from the disc's own colour
        self.assertAlmostEqual(hues[-1], hue(disc), delta=0.02)         # and back to it
        self.assertLess(sat(toward(disc, drop, 0.5)), 0.7)


class BeadGlossTests(unittest.TestCase):
    def test_the_gloss_grows_with_the_swell_into_the_snaps_glint(self):
        """Beads's quiver; a gloss that rises from nothing without a step, and
        ends on Beads's own glint, so the fall takes over what it always did."""
        s, col = scene(), (40.0, 60.0, 220.0)
        form, last = s.FORM_T, 0.0
        for k in range(1001):
            p = k / 1000
            quiver, bead = s._candy_form(p, p * form, col)
            self.assertEqual(quiver, anims.Beads._candy_form(s, p, p * form, col)[0])
            gloss = (bead[0] - col[0]) / (255.0 - col[0])
            self.assertGreaterEqual(gloss, last - 1e-9)
            self.assertLessEqual(gloss - last, 0.004)
            self.assertLessEqual(gloss, s.CANDY_GLINT + 1e-9)
            last = gloss
        self.assertEqual(s._candy_form(0.0, 0.0, col)[1], col)
        self.assertEqual(s._candy_form(1.0, form, col)[1], anims.Beads._candy_form(s, 1.0, form, col)[1])
        self.assertLess(Beads2.BEAD_GLOSS_LEVEL, Beads2.CANDY_GLINT)

    def test_it_changes_the_side_column_only_while_a_bead_swells(self):
        seen = set()
        for (t, a), (_, b) in zip(run(40, 95).frames, run(40, 95, BEAD_GLOSS=False).frames):
            seen |= fans(moved(a, b))
        self.assertTrue(seen)
        self.assertLessEqual(seen, {15, 18})                             # the fans a bead forms on


class SideColumnTests(unittest.TestCase):
    def test_it_never_pops_or_turns_white(self):
        """test_theme_beads's limits on the side column, with the stain, the
        wake, the gloss and the swell under them."""
        side = [led.i for ch in SIDE for led in FAN_LEDS[ch]]
        for fps, most in ((95, 64), (36, 96)):
            prev = None
            for t, f in run(40, fps).frames:
                for i in side:
                    c = rgb(f, i)
                    self.assertFalse(max(c) >= 160 and min(c) >= 0.7 * max(c), (fps, t, i, c))
                if prev is not None:
                    self.assertLessEqual(step(prev, f, side), most, (fps, t))
                prev = f

    def test_the_whole_case_steps_no_harder_than_beads(self):
        """Frame to frame, the 99th percentile and the worst of every LED:
        within a little of Beads's own at either rate."""
        for fps in (95, 36):
            got = {}
            for name, cls in (('beads2', Beads2), ('beads', anims.Beads)):
                frames = run(40, fps, cls).frames
                steps = sorted(abs(x - y) for (_, a), (_, b) in zip(frames, frames[1:])
                               for x, y in zip(a[::7], b[::7]))
                got[name] = steps[int(len(steps) * 0.99)], max(step(a, b) for (_, a), (_, b)
                                                               in zip(frames, frames[1:]))
            self.assertLessEqual(got['beads2'][0], got['beads'][0] + 4, fps)
            self.assertLessEqual(got['beads2'][1], got['beads'][1] + 8, fps)


class DeskCandyTests(unittest.TestCase):
    @staticmethod
    def guarded(c, ease=1.0, floor=0.6, lift=0.35):
        lights, held = [c], [0.0]
        candy_guard(lights, held, floor, lift, ease)
        return lights[0], held[0]

    def test_candy_and_gloss_are_left_alone(self):
        """The whitest gloss on these lights is a bead 0.35 toward white (the
        mouse's splash, the stand's crown): above the floor, so untouched."""
        teal, pink = anims.Beads.MOUSE_BEADS
        for c in (teal, pink, toward(pink, WHITE, 0.35), toward(teal, WHITE, 0.35),
                  (0.0, 0.0, 0.0), (120.0, 48.0, 200.0)):
            self.assertEqual(self.guarded(c, floor=Beads2.CANDY_SAT)[0], c)
        self.assertGreaterEqual(Beads2.CANDY_SAT, 0.55)

    def test_a_thin_mix_gets_its_colour_and_some_level_back(self):
        """Teal half soaked into pink: grey-lavender at 0.2 saturation. Its
        hue is kept, its saturation comes up to the floor, and it is a little
        brighter, never more than the lift."""
        teal, pink = anims.Beads.MOUSE_BEADS
        mud = toward(teal, pink, 0.5)
        self.assertLess(sat(mud), 0.3)
        c, held = self.guarded(mud)
        self.assertAlmostEqual(sat(c), 0.6, places=6)
        self.assertAlmostEqual(hue(c), hue(mud), places=6)
        self.assertTrue(0.55 <= hue(c) <= 0.75)                          # the fade's blue, between the two
        self.assertTrue(max(mud) < max(c) <= 1.35 * max(mud))
        self.assertAlmostEqual(held, (0.6 - sat(mud)) / 0.6)
        bright = tuple(x * 250.0 / max(mud) for x in mud)                # the same mix near full level
        self.assertAlmostEqual(max(self.guarded(bright)[0]), 255.0)      # is lifted to 255, no further

    def test_it_eases_in_so_a_landing_bead_is_left_almost_as_it_was(self):
        mud = toward(*anims.Beads.MOUSE_BEADS, 0.5)
        ease = 1.0 - math.exp(-(1 / 95) / Beads2.CANDY_EASE)
        c, _ = self.guarded(mud, ease=ease)
        self.assertLess(max(abs(a - b) for a, b in zip(c, mud)), 16)     # one frame in: hardly pushed
        lights, held = [mud], [0.0]
        for _ in range(95):
            lights[0] = mud
            candy_guard(lights, held, 0.6, 0.35, ease)
        self.assertAlmostEqual(sat(lights[0]), 0.6, places=3)            # a second in: all of it

    def test_next_to_grey_it_fades_out_with_no_jump(self):
        last = None
        for k in range(0, 601):
            s = k / 1000
            c, _ = self.guarded((200.0, 200.0 * (1.0 - s), 200.0 * (1.0 - s / 2)))
            got = sat(c)
            self.assertGreaterEqual(got, s - 1e-9)
            self.assertLessEqual(got, 0.6 + 1e-9)
            if last is not None:
                self.assertLess(abs(got - last), 0.005, s)
            last = got
        self.assertEqual(self.guarded((180.0, 180.0, 180.0))[0], (180.0, 180.0, 180.0))

    @staticmethod
    def desk(fps, seconds=44, **switches):
        """(t, mouse, stand, pad) as the devices get them."""
        s, frame = scene(**switches), Frame()
        for k in range(int(seconds * fps)):
            t = k / fps
            frame.clear()
            s.render(frame, t, 1 / fps)
            s.render_mouse(frame, t, 1 / fps)
            s.render_stand(frame, t, 1 / fps)
            s.render_pad(frame, t, 1 / fps)
            yield t, [pack_colors(light, 1.0) for light in (frame.mouse, frame.stand, frame.pad)]

    def test_every_bead_is_where_and_when_it_was_and_the_grey_is_cut(self):
        """A light differs from Beads's only while Beads's is thin or just
        was; the time the desk spends under 0.55 saturation falls by more
        than half, the mouse's back among it."""
        thin = {True: 0, False: 0}
        rear = {True: 0, False: 0}
        since = {}
        for (t, on), (_, off) in zip(self.desk(95), self.desk(95, DESK_CANDY=False)):
            for n, (a, b) in enumerate(zip(on, off)):
                for i in range(len(a) // 3):
                    ca, cb = rgb(a, i), rgb(b, i)
                    if max(cb) and sat(cb) < 0.6:
                        since[n, i] = t
                    if ca != cb:
                        self.assertLess(t - since.get((n, i), -9.0), 0.5, (t, n, i))
                    thin[True] += bool(max(ca)) and sat(ca) < 0.55
                    thin[False] += bool(max(cb)) and sat(cb) < 0.55
                    if n == 0 and i == REAR:
                        rear[True] += sat(ca) < 0.5
                        rear[False] += sat(cb) < 0.5
        self.assertGreater(thin[False], 95 * 5)                          # Beads: seconds of it
        self.assertLess(thin[True], 0.5 * thin[False])
        self.assertLess(rear[True], 0.6 * rear[False])

    def test_no_desk_light_steps_much_harder_for_it(self):
        for fps, more in ((95, 14), (36, 20)):
            worst = {True: [0, 0, 0], False: [0, 0, 0]}
            for guard in (True, False):
                prev = None
                for _, lights in self.desk(fps, 30, DESK_CANDY=guard):
                    if prev is not None:
                        for n, (a, b) in enumerate(zip(prev, lights)):
                            worst[guard][n] = max(worst[guard][n], step(a, b))
                    prev = lights
            for on, off in zip(worst[True], worst[False]):
                self.assertLessEqual(on, off + more, (fps, worst))


class LightTests(unittest.TestCase):
    def test_every_light_stays_in_range_with_everything_on(self):
        for fps in (95, 36):
            s, frame, dials = scene(), Frame(), Dials()
            for k in range(int(20 * fps)):
                t = k / fps
                if k % 400 == 0:
                    dials.press(k // 400 % 2)
                if 100 < k % 700 < 140:
                    dials.turn(1, -1)
                knobs = frame.dials = dials.step(1 / fps, (1.0, 0.5))
                frame.clear()
                s.render(frame, t, 1 / fps)
                self.assertEqual(len(frame.buf), STRAND_LEN)
                for c in frame.buf:
                    self.assertTrue(all(0.0 <= x < 1000.0 and math.isfinite(x) for x in c), (t, c))
                    self.assertGreater(max(c), 0.0, t)
                s.render_mouse(frame, t, 1 / fps)
                s.render_stand(frame, t, 1 / fps)
                s.render_pad(frame, t, 1 / fps)
                s.render_rings(frame, t, 1 / fps, knobs)
                s.render_deck(frame, t, 1 / fps)
                for lights in (frame.mouse, frame.stand, frame.pad, frame.rings,
                               [frame.deck_keys[key] for key in DECK_KEYS]):
                    for c in lights:
                        self.assertTrue(all(0.0 <= x <= 255.0 + 1e-9 for x in c), (t, c))
                        self.assertGreater(max(c), 0.0, t)

    def test_a_stall_then_a_frame_is_taken_in_its_stride(self):
        """40 s with no frame, then one: nothing here keeps a count of frames."""
        s, frame = scene(), Frame()
        for k in range(95 * 6):
            frame.clear()
            s.render(frame, k / 95, 1 / 95)
            s.render_mouse(frame, k / 95, 1 / 95)
        frame.clear()
        s.render(frame, 46.0, 40.0)
        s.render_mouse(frame, 46.0, 40.0)
        s.render_stand(frame, 46.0, 40.0)
        s.render_pad(frame, 46.0, 40.0)
        for c in frame.buf + frame.mouse + frame.stand + frame.pad:
            self.assertTrue(all(0.0 <= x < 1000.0 and math.isfinite(x) for x in c), c)
        self.assertEqual(s.wakes, [])
        self.assertEqual(s.stains, [])

    def test_the_fade_table_is_the_palette(self):
        for k in (0, 300, 777, len(FADE) - 1):
            for a, b in zip(FADE[k], anims.palette(k / FADE_N + FADE_LO)):
                self.assertEqual(a, b)
        self.assertEqual(FADE[0], anims.palette(0.0))                    # held at its two ends
        self.assertEqual(FADE[-1], anims.palette(1.0))


if __name__ == '__main__':
    unittest.main()

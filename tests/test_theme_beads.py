"""The beads theme's additions (anims.Beads): the side column on the
desk's drip clock, its candy bead, the splash spray, the drop running out along
the aurora, the exhaust gust, the candy deck keys and the mouse's and rings'
polish. Each is drawn on top of the standing look and switched by one class
attribute, so each test also checks that a part stays where it belongs."""
import colorsys
import math
import random
import types
import unittest
from unittest.mock import patch

from ledlab import anims
from ledlab.anims import DECK_KEYS, deck_rgb, toward
from ledlab.controls import Dials
from ledlab.engine import Frame, default_deck, pack_colors
from ledlab.linkmap import FAN_LEDS, FAN_OUTER, STRAND_LEN
from ledlab.nightsword import SCROLL

RANDOM = random.Random
WHITE = (255.0, 255.0, 255.0)
SWITCHES = ('DRIP_CLOCK', 'DRIP_CANDY', 'SPRAY', 'CRADLE_FLICKS', 'SURGE', 'GUST', 'CANDY_KEYS', 'POLISH')
LED_CH = {led.i: ch for ch, leds in FAN_LEDS.items() for led in leds}
_RUNS = {}


def beads(**switches):
    """A Beads with every private stream seeded the same each time (as the lab
    does) and the given switches set."""
    random.seed(1)
    seeds = iter(range(100))
    with patch.object(anims.random, 'Random', lambda: RANDOM(next(seeds))):
        scene = anims.Beads()
    for name, on in switches.items():
        setattr(scene, name, on)
    return scene


def run(seconds, fps, **switches):
    """The fans of a Beads run, kept for the tests that share it: frames
    [(t, the fans as the hub gets them at full level)], calls[method] = [(t,
    its arguments...)] for the moments' starts, gusts = when each set off,
    held = the fans holding a drop, each frame."""
    key = (seconds, fps, tuple(sorted(switches.items())))
    if key not in _RUNS:
        scene, clock = beads(**switches), [0.0]
        calls = {name: [] for name in ('_spray', '_flick', '_surge')}
        for name, log in calls.items():
            real = getattr(scene, name)

            def note(*args, real=real, log=log):
                log.append((clock[0],) + args)
                return real(*args)
            setattr(scene, name, note)
        frame, dt = Frame(), 1 / fps
        frames, gusts, held = [], [], []
        for k in range(int(seconds * fps)):
            t = clock[0] = k * dt
            frame.clear()
            was = scene.gust
            scene.render(frame, t, dt)
            if scene.gust is not None and scene.gust != was:
                gusts.append(scene.gust)
            frames.append((t, pack_colors(frame.buf, 1.0)))
            held.append([d['chain'][d['i']] for d in scene.drops])
        _RUNS[key] = types.SimpleNamespace(frames=frames, calls=calls, gusts=gusts, held=held)
    return _RUNS[key]


def moved(a, b):
    """The fan channels whose LEDs differ between two packed frames."""
    return {LED_CH[i // 3] for i in range(len(a)) if a[i] != b[i]}


def step(a, b, leds=None):
    """The largest one-frame change of any channel (of 255)."""
    idx = range(len(a) // 3) if leds is None else leds
    return max((abs(a[3 * i + j] - b[3 * i + j]) for i in idx for j in range(3)), default=0)


def hue(c):
    return colorsys.rgb_to_hsv(*(x / 255.0 for x in c))[0]


class SwitchTests(unittest.TestCase):
    def test_every_addition_has_its_switch_and_is_on(self):
        for name in SWITCHES:
            self.assertIs(getattr(anims.Beads, name), True, name)


class DripClockTests(unittest.TestCase):
    @staticmethod
    def impacts(fps):
        """(t, fan) of every splash of the side column's drop."""
        return [(t, ch) for t, ch, _ in run(60, fps).calls['_spray']]

    def test_every_drop_lands_on_the_desks_clock(self):
        """The splash on the bottom side fan lands as the mouse's bead starts to
        swell (a frame per hand-off late at most), and on the middle one a
        drop's journey earlier."""
        b = anims.Beads
        period = b.MOUSE_DRIP
        for fps in (95, 36):
            hits = self.impacts(fps)
            bottom = [t for t, ch in hits if ch == 13]
            self.assertGreaterEqual(len(bottom), 12, fps)
            for t in bottom:
                late = t - round(t / period) * period
                self.assertTrue(0.0 <= late < 5.0 / fps, (fps, t))
            between = b.SPLASH_T + b.RUN_T + b.FORM_T + b.FALL_T     # middle fan -> bottom
            for t in (t for t, ch in hits if ch == 18):
                late = t + between - round((t + between) / period) * period
                self.assertLess(abs(late), 5.0 / fps, (fps, t))

    def test_the_same_slots_drip_at_36_and_95(self):
        period = anims.Beads.MOUSE_DRIP
        slots = {fps: [round(t / period) for t, ch in self.impacts(fps) if ch == 13] for fps in (95, 36)}
        self.assertEqual(slots[95], slots[36])

    def test_it_rests_one_slot_in_five_and_never_two_running(self):
        scene = beads()
        period, rests = scene.MOUSE_DRIP, []
        for n in range(1, 3001):
            scene.drops = []
            scene._drip_clock(n * period - scene.DRIP_LEAD, 1 / 95)
            rests.append(scene.drip_rested)
        self.assertAlmostEqual(sum(rests) / len(rests), 0.2, delta=0.03)
        self.assertFalse(any(a and b for a, b in zip(rests, rests[1:])))
        self.assertTrue(any(rests[:40]))                                # no metronome

    def test_the_column_is_never_idle_for_long_and_never_doubles_up(self):
        """The column once could sit 30 s without a drop and then put two on
        one fan; a drop is always forming, falling or splashing but for one
        rested slot at a time, and no fan ever holds two."""
        b, r = anims.Beads, run(60, 95)
        idle = longest = 0.0
        for (t, _), on in zip(r.frames, r.held):
            if t > b.MOUSE_DRIP + b.DRIP_LEAD:                           # the first drop is in
                idle = 0.0 if on else idle + 1 / 95
                longest = max(longest, idle)
            self.assertEqual(len(on), len(set(on)), t)
            self.assertLessEqual(len(on), 2)
        bottom = [t for t, ch, _ in r.calls['_spray'] if ch == 13]
        self.assertTrue(any(y - x > 1.5 * b.MOUSE_DRIP for x, y in zip(bottom, bottom[1:])))  # a rest
        self.assertLess(longest, 2 * b.MOUSE_DRIP - 4.5)

    def test_a_stall_puts_it_back_on_the_clock_without_a_burst(self):
        scene, frame = beads(), Frame()
        scene.render(frame, 0.0, 1 / 95)
        scene.drip_rng = RANDOM(5)
        scene.DRIP_REST = 0.0
        frame.clear()
        scene.render(frame, 40.0, 1 / 95)                               # 40 s with no frame
        self.assertEqual(len(scene.drops), 1)
        lands = scene.next_drip + scene.DRIP_LEAD
        self.assertGreater(scene.next_drip, 40.0)
        self.assertAlmostEqual(lands / scene.MOUSE_DRIP, round(lands / scene.MOUSE_DRIP))

    def test_switched_off_it_spawns_at_random_as_before(self):
        scene, frame = beads(DRIP_CLOCK=False), Frame()
        for k in range(36 * 5):
            frame.clear()
            scene.render(frame, k / 36, 1 / 36)
        self.assertIsNone(scene.next_drip)


class CandyBeadTests(unittest.TestCase):
    def test_it_quivers_from_rest_to_rest_and_glints_as_it_lets_go(self):
        scene, col = anims.Beads, (40.0, 60.0, 220.0)
        form = scene.FORM_T
        widest = 0.0
        for k in range(1001):
            p = k / 1000
            quiver, bead = scene._candy_form(scene, p, p * form, col)
            widest = max(widest, abs(quiver))
            if p <= 0.75:
                self.assertEqual(quiver, 0.0)
            if p <= 0.86:
                self.assertEqual(bead, col)
            self.assertLessEqual(abs(quiver), scene.CANDY_QUIVER + 1e-12)
        self.assertGreater(widest, 0.5 * scene.CANDY_QUIVER)
        quiver, bead = scene._candy_form(scene, 1.0, form, col)
        self.assertAlmostEqual(quiver, 0.0)                                 # at rest at the snap
        self.assertEqual(bead, toward(col, WHITE, scene.CANDY_GLINT))
        self.assertLessEqual(scene.CANDY_GLINT, 0.3)

    def test_the_drop_stands_out_on_the_blue_and_pink_fans(self):
        """How far the side column moves from the static fade, splash to soak,
        on the middle and bottom fans: more with its own colour than melting
        into each fan's (91 -> 148 on fan 18, as measured)."""
        leds = [led.i for ch in (18, 13) for led in FAN_LEDS[ch]]
        static = pack_colors(anims.THEME_STATIC, 1.0)

        def apart(candy):
            return sum(step(f, static, leds) for _, f in run(30, 36, DRIP_CANDY=candy).frames)
        self.assertGreater(apart(True), 1.15 * apart(False))

    def test_the_side_column_never_pops_or_turns_white(self):
        side = [led.i for ch in (15, 18, 13) for led in FAN_LEDS[ch]]
        for fps, frames in ((95, run(40, 95).frames), (36, run(30, 36, DRIP_CANDY=True).frames)):
            prev = None
            for t, f in frames:
                for i in side:
                    c = f[3 * i:3 * i + 3]
                    self.assertFalse(max(c) >= 160 and min(c) >= 0.7 * max(c), (fps, t, i, tuple(c)))
                if prev is not None:
                    self.assertLessEqual(step(prev, f, side), 64 if fps == 95 else 96, (fps, t))
                prev = f


class SprayTests(unittest.TestCase):
    def test_its_droplets_stay_small_glossy_and_saturated(self):
        b = anims.Beads
        self.assertLessEqual(b.SPRAY_GLOSS, 0.25)
        self.assertLessEqual(b.SPRAY_GAIN, 2.0)
        self.assertGreaterEqual(b.SPRAY_WIDTH, 0.2)
        self.assertLessEqual(b.FLICK_GAIN, 2.0)

    def test_each_impact_flicks_droplets_both_ways_gone_within_their_life(self):
        """Three from each splash on the middle and bottom side fans, two from
        each of the cradle's impacts, both ways round; each spray changes only
        its own fan, and only until its last droplet is gone."""
        on = run(40, 95)
        for name, call, fans_hit, life in (('SPRAY', '_spray', {13, 18}, anims.Beads.SPRAY_LIFE),
                                           ('CRADLE_FLICKS', '_flick', {3, 5}, anims.Beads.FLICK_LIFE)):
            starts = [(t, ch) for t, ch, _ in on.calls[call]]
            self.assertGreaterEqual(len(starts), 5, name)
            self.assertLessEqual({ch for _, ch in starts}, fans_hit, name)
            off = run(40, 95, **{name: False}).frames
            shown = False
            for (t, a), (_, b) in zip(on.frames, off):
                hit = moved(a, b)
                if hit:
                    shown = True
                    self.assertTrue(any(0.0 <= t - s <= life + 1e-9 and hit <= {ch}
                                        for s, ch in starts), (name, t, hit))
            self.assertTrue(shown, name)
        scene = beads()
        scene._spray(18, (40.0, 60.0, 220.0))
        scene._flick(5, (160.0, 30.0, 210.0))
        sides = [math.copysign(1.0, sp[2]) for sp in scene.sprays]
        self.assertEqual(len(sides), 5)
        self.assertEqual(set(sides[:3]), {-1.0, 1.0})
        self.assertEqual(sorted(sides[3:]), [-1.0, 1.0])


class SurgeTests(unittest.TestCase):
    def test_only_a_pink_slots_drop_runs_out_along_the_aurora(self):
        period, life = anims.Beads.MOUSE_DRIP, anims.Beads.SURGE_LIFE
        on = run(40, 95)
        soaks = [t for t, *_ in on.calls['_surge']]
        pink = [t for t in soaks if int(t // period) % 2 == 1]
        self.assertTrue(pink)
        self.assertTrue(len(pink) < len(soaks))                         # the teal ones stay put
        seen = set()
        for (t, a), (_, b) in zip(on.frames, run(40, 95, SURGE=False).frames):
            hit = moved(a, b)
            if hit:
                self.assertLessEqual(hit, {2, 4, 6}, t)                 # the cold row only
                runs = [s for s in pink if 0.0 <= t - s <= life + 1e-9]
                self.assertTrue(runs, t)
                seen.add(runs[0])
        self.assertEqual(seen, set(pink))                              # each one shows

    def test_it_turns_along_the_fade_never_through_grey(self):
        scene = anims.Beads
        drop = (42.0, 31.0, 230.0)                  # the drop as it soaks in
        for k in range(21):
            c = anims.hue_lerp(drop, scene.MOUSE_BEADS[1], k / 20)
            self.assertLess(min(c), 0.45 * max(c), k)
            self.assertTrue(0.6 <= hue(c) <= 0.95, k)


class GustTests(unittest.TestCase):
    def test_now_and_then_on_the_rear_fan_only_and_over_in_its_time(self):
        starts = run(80, 36).gusts
        self.assertGreaterEqual(len(starts), 4)
        lo, hi = anims.Beads.GUST_GAP
        for a, b in zip(starts, starts[1:]):
            self.assertTrue(lo <= b - a <= hi, (a, b))
        on = run(40, 95)
        self.assertEqual(on.gusts, [s for s in starts if s < 40.0])    # the same at either rate
        for (t, a), (_, b) in zip(on.frames, run(40, 95, GUST=False).frames):
            hit = moved(a, b)
            if hit:
                self.assertEqual(hit, {1}, t)
                self.assertTrue(any(0.0 <= t - s < anims.Beads.GUST_T for s in on.gusts), t)

    def test_it_leaves_and_melts_back_into_the_crest_without_a_pop_or_white(self):
        rear = [led.i for led in FAN_LEDS[1]]
        on, off = run(40, 95).frames, run(40, 95, GUST=False).frames
        showing = [bool(moved(a, b)) for (_, a), (_, b) in zip(on, off)]
        self.assertTrue(any(showing))
        for k in range(1, len(on) - 1):
            (t, a), (_, b) = on[k], off[k]
            if showing[k]:
                self.assertLessEqual(step(on[k - 1][1], a, rear) - step(off[k - 1][1], b, rear), 64, t)
                if not (showing[k - 1] and showing[k + 1]):            # its first and last frames
                    self.assertLessEqual(step(a, b, rear), 12, t)      # come from weight 0
            for i in rear:
                c = a[3 * i:3 * i + 3]
                self.assertFalse(max(c) >= 160 and min(c) >= 0.6 * max(c), (t, tuple(c)))

    def test_the_bead_is_never_teal(self):
        self.assertGreater(hue(anims.Beads.GUST_BEAD), 0.8)           # pink, over the teal crest

    def test_candy_paint_mixes_along_the_fade(self):
        """Half a pink bead over the teal crest is blue-violet and saturated,
        where Painter.paint's add is near white."""
        crest = anims.palette(0.0)
        led = FAN_OUTER[1][0]
        for w in (0.25, 0.5, 0.75):
            frame = Frame()
            frame.buf[led.i] = tuple(c * 1.4 for c in crest)
            anims.Beads.Candy().paint(frame, led, w, anims.Beads.GUST_BEAD, gain=1.3)
            c = pack_colors([frame.buf[led.i]], 1.0)
            self.assertLess(min(c), 0.5 * max(c), w)
            self.assertTrue(0.4 <= hue(c) <= 0.95, w)                  # never round through orange
        frame = Frame()
        frame.buf[led.i] = (10.0, 20.0, 30.0)
        anims.Beads.Candy().paint(frame, led, 1.5, anims.Beads.GUST_BEAD, gain=1.0)
        for a, b in zip(frame.buf[led.i], anims.Beads.GUST_BEAD):
            self.assertAlmostEqual(a, b, places=6)                      # full cover: all bead


class DeckTests(unittest.TestCase):
    @staticmethod
    def run_deck(scene, seconds, fps):
        frame, dt = Frame(), 1 / fps
        for k in range(int(seconds * fps)):
            t = k * dt
            frame.clear()
            frame.deck_keys[:] = [(1.0, 2.0, 3.0)] * len(frame.deck_keys)
            scene.render_deck(frame, t, dt)
            yield t, frame

    def test_it_paints_the_free_keys_only_two_a_frame_and_60_a_second(self):
        for fps in (95, 36):
            prev, writes, most = None, 0, 0
            for t, frame in self.run_deck(beads(), 36, fps):
                for k in set(range(12)) - set(DECK_KEYS):
                    self.assertEqual(frame.deck_keys[k], (1.0, 2.0, 3.0))
                now = [deck_rgb(frame.deck_keys[k]) for k in DECK_KEYS]
                for c in now:
                    self.assertTrue(all(x == 0 or x >= 4 for x in c), c)      # the hue survives &~3
                    self.assertLessEqual(max(c), 255)
                if prev is not None:
                    changed = sum(a != b for a, b in zip(now, prev))
                    most, writes = max(most, changed), writes + changed
                prev = now
            self.assertLessEqual(most, 2, fps)
            self.assertLessEqual(writes / 36, 60.0, fps)
            self.assertGreater(writes / 36, 20.0, fps)                  # alive

    def test_a_new_column_each_drip_and_the_drip_comes_down_it(self):
        scene, period = beads(), anims.Beads.MOUSE_DRIP
        cols, form, fell = [], scene.FORM_T, scene.FORM_T + scene.FALL_T
        for t, frame in self.run_deck(scene, 40, 95):
            n, a = divmod(t, period)
            if scene.deck_n != (cols[-1][0] if cols else None):
                cols.append((scene.deck_n, scene.deck_col))
            bead = scene.MOUSE_BEADS[int(n) % 2]
            top, low = scene.deck_col, scene.deck_col + 6

            def near(k):
                return max(abs(x - y) for x, y in zip(frame.deck_keys[k], bead))
            if 0.95 < a < form:                                         # swollen: its key is the bead
                self.assertEqual(min((0, 1, 2), key=near), top, t)
            if fell + 0.02 < a < fell + scene.SPLASH_T:                 # landed on the key below it
                self.assertEqual(min((6, 7, 8), key=near), low, t)
        self.assertGreaterEqual(len(cols), 10)
        for (_, a), (_, b) in zip(cols, cols[1:]):
            self.assertNotEqual(a, b)

    def test_its_glint_stays_candy(self):
        for t, frame in self.run_deck(beads(), 20, 95):
            for k in DECK_KEYS:
                c = deck_rgb(frame.deck_keys[k])
                self.assertLess(min(c), 0.45 * max(c), (t, k, c))          # at most 0.35 toward white

    def test_it_never_draws_from_the_fans_stream_or_changes_another_light(self):
        scene = beads()                     # seeds the global stream itself
        state = random.getstate()
        list(self.run_deck(scene, 10, 36))
        self.assertEqual(random.getstate(), state)

        def lights(deck):
            scene, frame, dials, out = beads(), Frame(), Dials(), []
            for k in range(int(10 * 36)):
                t = k / 36
                frame.clear()
                scene.render(frame, t, 1 / 36)
                scene.render_mouse(frame, t, 1 / 36)
                scene.render_stand(frame, t, 1 / 36)
                scene.render_pad(frame, t, 1 / 36)
                scene.render_rings(frame, t, 1 / 36, dials.step(1 / 36, (1.0, 0.5)))
                if deck:
                    scene.render_deck(frame, t, 1 / 36)
                out.append((frame.buf[:], frame.mouse[:], frame.stand[:], frame.pad[:], frame.rings[:]))
            return out
        self.assertEqual(lights(True), lights(False))

    def test_switched_off_it_is_the_engines_wash(self):
        a, b = Frame(), Frame()
        beads(CANDY_KEYS=False).render_deck(a, 3.7, 1 / 95)
        default_deck(b, 3.7, 1 / 95)
        self.assertEqual(a.deck_keys, b.deck_keys)


class PolishTests(unittest.TestCase):
    def test_the_mouse_wheel_lets_go_without_a_step(self):
        """The wheel once stepped 45/255 in one frame as each bead let go
        (its quiver was not still at the snap, and it filled to 0.9, then 1)."""
        for polish, most in ((True, 25), (False, 40)):
            scene, frame, prev, worst = beads(POLISH=polish), Frame(), None, 0
            for k in range(int(20 * 95)):
                t = k / 95
                frame.clear()
                scene.render_mouse(frame, t, 1 / 95)
                now = pack_colors(frame.mouse, 1.0)
                if prev is not None:
                    worst = max(worst, step(prev, now, [SCROLL]))
                prev = now
            (self.assertLessEqual if polish else self.assertGreater)(worst, most, polish)

    def test_a_glowing_ring_turns_from_teal_to_pink_without_a_flip(self):
        """A knob turned just before a new drip, and one pressed: the light
        under the finger, its trail and the splash keep going across the drip's
        start (they once flipped colour in one frame, up to 197/255)."""
        for polish in (True, False):
            scene, frame, dials, prev, worst = beads(POLISH=polish), Frame(), Dials(), None, 0
            for k in range(int(7.6 * 95)):
                t = k / 95
                if 6.6 <= t < 7.1 and k % 4 == 0:
                    dials.turn(0, 1)
                if k == int(6.9 * 95):
                    dials.press(1)
                knobs = dials.step(1 / 95, (1.0, 0.5))
                frame.clear()
                scene.render_rings(frame, t, 1 / 95, knobs)
                now = pack_colors(frame.rings, 1.0)
                if prev is not None and 7.15 < t:           # the new drip's first 0.45 s (the
                    worst = max(worst, step(prev, now))     # splash's glint comes at 7.83 s)
                prev = now
            if polish:
                self.assertLessEqual(worst, 30)
                self.assertEqual(scene.ring_bead[1], scene._ring_bead(int(6.9 * 95) / 95))
            else:
                self.assertGreater(worst, 100)


class LightTests(unittest.TestCase):
    def test_every_light_stays_in_range_with_everything_on(self):
        scene, frame, dials = beads(), Frame(), Dials()
        for k in range(int(20 * 95)):
            t = k / 95
            if k % 400 == 0:
                dials.press(k // 400 % 2)
            frame.clear()
            scene.render(frame, t, 1 / 95)
            self.assertEqual(len(frame.buf), STRAND_LEN)
            for c in frame.buf:
                self.assertTrue(all(0.0 <= x < 1000.0 and math.isfinite(x) for x in c), (t, c))
            scene.render_mouse(frame, t, 1 / 95)
            scene.render_rings(frame, t, 1 / 95, dials.step(1 / 95, (1.0, 0.5)))
            scene.render_deck(frame, t, 1 / 95)
            for lights in (frame.mouse, frame.rings, [frame.deck_keys[k] for k in DECK_KEYS]):
                for c in lights:
                    self.assertTrue(all(0.0 <= x <= 255.0 for x in c), (t, c))
                    self.assertGreater(max(c), 0.0, t)


if __name__ == '__main__':
    unittest.main()
